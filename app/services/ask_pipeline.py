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


def compute_confidence(validation: dict[str, Any], result: dict[str, Any]) -> float:
    if not validation_passed(validation):
        return 0.0

    warnings = validation.get("warnings") or []
    rows = result.get("rows") or []

    confidence = 0.90

    if warnings:
        confidence -= 0.05

    if not rows:
        confidence -= 0.10

    return round(max(0.0, min(confidence, 0.95)), 2)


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

    if not validation_passed(validation):
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "question": question,
            "dax": dax,
            "generation": generation_dict,
            "validation": validation,
            "repair_attempts": repair_attempts,
            "result": {
                "columns": [],
                "rows": [],
                "raw_row_count": 0,
                "elapsed_ms": 0,
            },
            "explanation": "The generated DAX did not pass validation, so it was not executed.",
            "confidence": 0.0,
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

    return {
        "question": question,
        "dax": dax,
        "generation": generation_dict,
        "validation": validation,
        "repair_attempts": repair_attempts,
        "result": execution_result,
        "explanation": explanation,
        "confidence": compute_confidence(validation, execution_result),
        "elapsed_ms": elapsed_ms,
        "repaired": any(attempt.get("applied") for attempt in repair_attempts),
    }
