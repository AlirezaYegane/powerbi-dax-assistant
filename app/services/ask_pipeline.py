from __future__ import annotations

import importlib
import time
from dataclasses import asdict, is_dataclass
from typing import Any, Callable

from app.services.executor import PowerBIExecutor
from app.services.explainer import explain_result
from app.services.repair import repair_dax


class AskPipelineError(RuntimeError):
    """Raised when the ask pipeline cannot complete."""


def _to_plain_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}

    if isinstance(value, dict):
        return value

    if is_dataclass(value):
        return asdict(value)

    if hasattr(value, "model_dump"):
        return value.model_dump()

    if hasattr(value, "dict"):
        return value.dict()

    if hasattr(value, "__dict__"):
        return dict(value.__dict__)

    return {"value": value}


def _extract_dax(generation_result: Any) -> str:
    if isinstance(generation_result, str):
        return generation_result.strip()

    data = _to_plain_dict(generation_result)

    for key in ("dax", "query", "generated_dax", "dax_query", "normalized_dax"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    raise AskPipelineError(f"Could not extract DAX from generator result: {data}")


def _call_with_question(func: Callable[..., Any], question: str) -> Any:
    try:
        return func(question)
    except TypeError:
        return func(question=question)


def generate_dax_for_question(question: str) -> Any:
    generator = importlib.import_module("app.services.generator")

    function_names = [
        "generate_dax",
        "generate_dax_query",
        "generate_query",
        "generate",
        "generate_dax_from_question",
        "generate_for_question",
    ]

    for name in function_names:
        func = getattr(generator, name, None)
        if callable(func):
            return _call_with_question(func, question)

    class_names = [
        "DaxGenerator",
        "DAXGenerator",
        "DeterministicDaxGenerator",
        "Generator",
    ]

    method_names = [
        "generate_dax",
        "generate_dax_query",
        "generate_query",
        "generate",
    ]

    for class_name in class_names:
        cls = getattr(generator, class_name, None)
        if cls is None:
            continue

        instance = cls()

        for method_name in method_names:
            method = getattr(instance, method_name, None)
            if callable(method):
                return _call_with_question(method, question)

    available = sorted(
        name for name in dir(generator)
        if not name.startswith("_")
    )
    raise AskPipelineError(
        "No supported generator function/class was found. "
        f"Available public names: {available}"
    )


def _call_validator_func(func: Callable[..., Any], dax: str) -> Any:
    try:
        return func(dax)
    except TypeError:
        try:
            return func(dax=dax)
        except TypeError:
            return func(query=dax)


def validate_generated_dax(dax: str) -> dict[str, Any]:
    validator = importlib.import_module("app.services.validator")

    function_names = [
        "validate_dax",
        "validate_dax_query",
        "validate_query",
        "validate",
    ]

    for name in function_names:
        func = getattr(validator, name, None)
        if callable(func):
            return _to_plain_dict(_call_validator_func(func, dax))

    class_names = [
        "DaxValidator",
        "DAXValidator",
        "Validator",
    ]

    method_names = [
        "validate_dax",
        "validate_dax_query",
        "validate_query",
        "validate",
    ]

    for class_name in class_names:
        cls = getattr(validator, class_name, None)
        if cls is None:
            continue

        instance = cls()

        for method_name in method_names:
            method = getattr(instance, method_name, None)
            if callable(method):
                return _to_plain_dict(_call_validator_func(method, dax))

    available = sorted(
        name for name in dir(validator)
        if not name.startswith("_")
    )
    raise AskPipelineError(
        "No supported validator function/class was found. "
        f"Available public names: {available}"
    )


def validation_passed(validation: dict[str, Any]) -> bool:
    if validation.get("passed") is True:
        return True

    status = str(validation.get("status", "")).lower()
    if status == "passed":
        return True

    return False


def compute_confidence_detail(
    validation: dict[str, Any],
    result: dict[str, Any],
    *,
    generation_mode: str = "deterministic_fallback",
    repair_mode: str = "none",
    supported: bool = True,
    demo_mode: bool = False,
) -> dict[str, Any]:
    """Honest, explainable confidence score.

    Returns a dict with ``score`` and ``reason`` so the UI can show *why* a
    number is high or low. The score is deliberately not a calibrated
    probability — it is a transparent heuristic.

    Baselines:
      - unsupported question or failed validation -> 0.0
      - LLM-generated and clean -> 0.85
      - deterministic intent match and clean -> 0.78
      - other / unknown mode -> 0.55

    Adjustments (additive, applied after baseline):
      - LLM repair fired         -> -0.05
      - suggestion repair fired  -> -0.12 (literal token-patching is fragile)
      - validator warnings       -> -0.05
      - zero rows in result      -> -0.10
      - demo mode (cached)       -> -0.20 (this is not a live answer)

    The score is rounded to two decimals and clamped to [0.0, 0.95].
    """
    if not supported:
        return {
            "score": 0.0,
            "reason": "Question outside supported scope; no DAX was executed.",
            "components": {"baseline": 0.0, "adjustments": []},
        }
    if not validation_passed(validation):
        return {
            "score": 0.0,
            "reason": "Generated DAX failed validation; nothing was executed.",
            "components": {"baseline": 0.0, "adjustments": []},
        }

    if generation_mode == "llm":
        baseline = 0.85
        base_reason = "LLM produced DAX that passed validation"
    elif generation_mode == "deterministic_fallback":
        baseline = 0.78
        base_reason = "Deterministic intent rule matched and passed validation"
    else:
        baseline = 0.55
        base_reason = f"Generation mode {generation_mode!r} matched and passed validation"

    confidence = baseline
    adjustments: list[dict[str, Any]] = []

    if repair_mode == "llm_repair":
        confidence -= 0.05
        adjustments.append({"reason": "LLM repair was required", "delta": -0.05})
    elif repair_mode == "suggestion_repair":
        confidence -= 0.12
        adjustments.append({"reason": "Suggestion-based repair was required", "delta": -0.12})

    warnings = validation.get("warnings") or []
    if warnings:
        confidence -= 0.05
        adjustments.append({"reason": "Validator returned warnings", "delta": -0.05})

    rows = result.get("rows") or []
    if not rows:
        confidence -= 0.10
        adjustments.append({"reason": "Query returned zero rows", "delta": -0.10})

    if demo_mode:
        confidence -= 0.20
        adjustments.append({"reason": "Result served from demo cache, not live API", "delta": -0.20})

    score = round(max(0.0, min(confidence, 0.95)), 2)
    parts = [base_reason] + [a["reason"] for a in adjustments]
    reason = "; ".join(parts) + f". Final score: {score:.2f}."

    return {
        "score": score,
        "reason": reason,
        "components": {"baseline": baseline, "adjustments": adjustments},
    }


def compute_confidence(
    validation: dict[str, Any],
    result: dict[str, Any],
    *,
    generation_mode: str = "deterministic_fallback",
    repair_mode: str = "none",
    supported: bool = True,
    demo_mode: bool = False,
) -> float:
    """Back-compat wrapper. Returns only the numeric score."""
    return compute_confidence_detail(
        validation,
        result,
        generation_mode=generation_mode,
        repair_mode=repair_mode,
        supported=supported,
        demo_mode=demo_mode,
    )["score"]


def answer_question(
    question: str,
    executor: PowerBIExecutor | None = None,
) -> dict[str, Any]:
    question = question.strip()
    if not question:
        raise AskPipelineError("Question is empty.")

    started = time.perf_counter()

    generation = generate_dax_for_question(question)
    generation_dict = _to_plain_dict(generation)

    generation_mode = generation_dict.get("generation_mode") or "deterministic_fallback"
    supported = generation_dict.get("supported", True)

    if not supported or generation_mode == "unsupported":
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "question": question,
            "dax": "",
            "generation": generation_dict,
            "generation_mode": generation_mode,
            "supported": False,
            "validation": {
                "status": "skipped",
                "passed": False,
                "errors": [],
                "warnings": [],
                "references": {},
                "repair_context": {},
            },
            "repair_attempts": [],
            "repair_mode": "none",
            "result": {
                "columns": [],
                "rows": [],
                "raw_row_count": 0,
                "elapsed_ms": 0,
            },
            "explanation": (
                "This question is outside the currently supported scope. "
                "Try one of the example questions, or rephrase using known fields and measures."
            ),
            "confidence": 0.0,
            "confidence_reason": "Question outside supported scope; no DAX was executed.",
            "elapsed_ms": elapsed_ms,
            "repaired": False,
        }

    dax = _extract_dax(generation)

    validation = validate_generated_dax(dax)

    repair_attempts: list[dict[str, Any]] = []
    max_repair_attempts = int(
        (validation.get("repair_context") or {}).get("max_repair_attempts", 2)
    )

    while not validation_passed(validation) and len(repair_attempts) < max_repair_attempts:
        attempt = repair_dax(
            question=question,
            dax=dax,
            validation=validation,
            attempt=len(repair_attempts) + 1,
        )
        repair_attempts.append(attempt.to_dict())

        if not attempt.applied or attempt.dax_after == dax:
            break

        dax = attempt.dax_after
        validation = validate_generated_dax(dax)

    def _final_repair_mode(attempts: list[dict[str, Any]]) -> str:
        for attempt in reversed(attempts):
            if attempt.get("applied"):
                return str(attempt.get("mode") or "suggestion_repair")
        return "none" if not attempts else "failed"

    if not validation_passed(validation):
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "question": question,
            "dax": dax,
            "generation": generation_dict,
            "generation_mode": generation_mode,
            "supported": True,
            "validation": validation,
            "repair_attempts": repair_attempts,
            "repair_mode": _final_repair_mode(repair_attempts),
            "result": {
                "columns": [],
                "rows": [],
                "raw_row_count": 0,
                "elapsed_ms": 0,
            },
            "explanation": "The generated DAX did not pass validation, so it was not executed.",
            "confidence": 0.0,
            "confidence_reason": "Generated DAX failed validation; nothing was executed.",
            "elapsed_ms": elapsed_ms,
            "repaired": any(attempt.get("applied") for attempt in repair_attempts),
        }

    active_executor = executor or PowerBIExecutor()
    execution_result = active_executor.execute_dax(dax).to_dict()

    explanation = explain_result(
        question=question,
        dax=dax,
        result=execution_result,
    )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    repair_mode = _final_repair_mode(repair_attempts)
    confidence_detail = compute_confidence_detail(
        validation,
        execution_result,
        generation_mode=generation_mode,
        repair_mode=repair_mode,
        supported=True,
    )

    return {
        "question": question,
        "dax": dax,
        "generation": generation_dict,
        "generation_mode": generation_mode,
        "supported": True,
        "validation": validation,
        "repair_attempts": repair_attempts,
        "repair_mode": repair_mode,
        "result": execution_result,
        "explanation": explanation,
        "confidence": confidence_detail["score"],
        "confidence_reason": confidence_detail["reason"],
        "confidence_breakdown": confidence_detail["components"],
        "elapsed_ms": elapsed_ms,
        "repaired": any(attempt.get("applied") for attempt in repair_attempts),
    }
