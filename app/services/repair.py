from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any


REPAIR_MODE_NONE = "none"
REPAIR_MODE_SUGGESTION = "suggestion_repair"
REPAIR_MODE_LLM = "llm_repair"
REPAIR_MODE_FAILED = "failed"


@dataclass(frozen=True)
class RepairAttempt:
    attempt: int
    dax_before: str
    dax_after: str
    applied: bool
    reason: str
    mode: str = REPAIR_MODE_SUGGESTION

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt": self.attempt,
            "dax_before": self.dax_before,
            "dax_after": self.dax_after,
            "applied": self.applied,
            "reason": self.reason,
            "mode": self.mode,
        }


def _extract_suggested_replacements(validation: dict[str, Any]) -> list[dict[str, str]]:
    replacements: list[dict[str, str]] = []

    repair_context = validation.get("repair_context") or {}
    for item in repair_context.get("suggested_replacements") or []:
        if not isinstance(item, dict):
            continue

        old = item.get("from") or item.get("old") or item.get("invalid") or item.get("source")
        new = item.get("to") or item.get("new") or item.get("replacement") or item.get("target")

        if isinstance(old, str) and isinstance(new, str) and old and new:
            replacements.append({"old": old, "new": new})

    for error in validation.get("errors") or []:
        if not isinstance(error, dict):
            continue

        suggestion = error.get("suggestion")
        reference = (
            error.get("reference")
            or error.get("invalid_reference")
            or error.get("value")
            or error.get("token")
        )

        if isinstance(suggestion, str) and isinstance(reference, str):
            replacements.append({"old": reference, "new": suggestion})

        if isinstance(suggestion, dict):
            old = (
                suggestion.get("from")
                or suggestion.get("old")
                or suggestion.get("invalid")
                or reference
            )
            new = (
                suggestion.get("to")
                or suggestion.get("new")
                or suggestion.get("replacement")
                or suggestion.get("target")
            )
            if isinstance(old, str) and isinstance(new, str) and old and new:
                replacements.append({"old": old, "new": new})

    deduped: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for replacement in replacements:
        key = (replacement["old"], replacement["new"])
        if key not in seen:
            seen.add(key)
            deduped.append(replacement)

    return deduped


def _apply_literal_replacement(dax: str, old: str, new: str) -> str:
    if old in dax:
        return dax.replace(old, new)

    # Handles measure names that may be returned with or without brackets.
    if old.startswith("[") and old.endswith("]"):
        bare_old = old[1:-1]
        if bare_old in dax:
            return dax.replace(bare_old, new)

    if new.startswith("[") and new.endswith("]"):
        bare_new = new[1:-1]
        bracketed_old = f"[{old}]"
        if bracketed_old in dax:
            return dax.replace(bracketed_old, new)
        if old in dax:
            return dax.replace(old, new)

    return dax


def _repair_missing_evaluate(dax: str) -> str:
    stripped = dax.strip()
    if not stripped:
        return dax

    if stripped.upper().startswith("EVALUATE"):
        return dax

    if stripped.upper().startswith("ROW(") or stripped.upper().startswith("SUMMARIZECOLUMNS("):
        return "EVALUATE\n" + stripped

    return dax


def _remove_markdown_fences(dax: str) -> str:
    text = dax.strip()

    if text.startswith("```"):
        text = re.sub(r"^```(?:dax|DAX)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    return text.strip()


def _llm_repair_enabled() -> bool:
    flag = (os.getenv("USE_LLM_REPAIR") or os.getenv("USE_LLM_GENERATOR") or "").strip().lower()
    if flag in {"0", "false", "no", "off"}:
        return False
    try:
        from app.services.llm_interface import is_llm_enabled

        return is_llm_enabled()
    except ImportError:  # pragma: no cover
        return False


def _try_llm_repair(
    *,
    question: str,
    dax: str,
    validation: dict[str, Any],
    attempt: int,
) -> RepairAttempt | None:
    try:
        from app.services.llm_interface import (
            LlmCallError,
            LlmNotConfiguredError,
            repair_dax_via_llm,
        )
    except ImportError:  # pragma: no cover
        return None

    try:
        repaired_dax = repair_dax_via_llm(
            question=question,
            bad_dax=dax,
            validation=validation,
        )
    except (LlmCallError, LlmNotConfiguredError):
        return None
    except Exception:  # pragma: no cover - defensive
        return None

    if not repaired_dax or repaired_dax.strip() == dax.strip():
        return RepairAttempt(
            attempt=attempt,
            dax_before=dax,
            dax_after=dax,
            applied=False,
            reason="LLM repair produced no change.",
            mode=REPAIR_MODE_LLM,
        )

    return RepairAttempt(
        attempt=attempt,
        dax_before=dax,
        dax_after=repaired_dax,
        applied=True,
        reason="Applied LLM-based repair from validator errors.",
        mode=REPAIR_MODE_LLM,
    )


def _suggestion_repair(
    *,
    question: str,
    dax: str,
    validation: dict[str, Any],
    attempt: int,
) -> RepairAttempt:
    repaired = _remove_markdown_fences(dax)
    repaired = _repair_missing_evaluate(repaired)

    applied_replacements: list[str] = []

    for replacement in _extract_suggested_replacements(validation):
        before = repaired
        repaired = _apply_literal_replacement(
            repaired,
            replacement["old"],
            replacement["new"],
        )

        if repaired != before:
            applied_replacements.append(
                f"{replacement['old']} -> {replacement['new']}"
            )

    if repaired != dax:
        reason = "Applied deterministic suggestion repair"
        if applied_replacements:
            reason += ": " + "; ".join(applied_replacements)
        return RepairAttempt(
            attempt=attempt,
            dax_before=dax,
            dax_after=repaired,
            applied=True,
            reason=reason,
            mode=REPAIR_MODE_SUGGESTION,
        )

    return RepairAttempt(
        attempt=attempt,
        dax_before=dax,
        dax_after=dax,
        applied=False,
        reason="No deterministic repair could be applied.",
        mode=REPAIR_MODE_SUGGESTION,
    )


def repair_dax(
    question: str,
    dax: str,
    validation: dict[str, Any],
    attempt: int,
) -> RepairAttempt:
    """Repair a failed DAX query.

    Strategy:
      1. If an LLM is configured (and not explicitly disabled), ask it to
         produce a corrected query. This is the strongest signal because it
         can rewrite the whole query, not just patch tokens.
      2. Otherwise (or if the LLM call fails or doesn't change anything),
         fall back to the deterministic suggestion repair which applies the
         validator's literal `old -> new` replacements.
    """
    if _llm_repair_enabled():
        llm_attempt = _try_llm_repair(
            question=question,
            dax=dax,
            validation=validation,
            attempt=attempt,
        )
        if llm_attempt is not None and llm_attempt.applied:
            return llm_attempt

    return _suggestion_repair(
        question=question,
        dax=dax,
        validation=validation,
        attempt=attempt,
    )
