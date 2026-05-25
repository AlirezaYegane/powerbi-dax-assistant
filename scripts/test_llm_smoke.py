#!/usr/bin/env python
"""Smoke test: call generate_dax() directly and display LLM diagnostic fields.

Usage
-----
    python scripts/test_llm_smoke.py
    python scripts/test_llm_smoke.py "Show me revenue by category"
    python scripts/test_llm_smoke.py --mock   # uses a mock provider to verify the path

The script prints a JSON object showing generation_mode, llm_attempted,
llm_error_type, llm_error_message_safe, and fallback_reason so you can
confirm the LLM path is working (or see exactly why it isn't).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.generator import generate_dax  # noqa: E402


DEFAULT_QUESTION = "Show me revenue by category"


def _run_real(question: str) -> dict:
    return generate_dax(question)


def _run_mocked(question: str) -> dict:
    fake_dax = (
        "EVALUATE\n"
        "SUMMARIZECOLUMNS(\n"
        "    'Product'[Category],\n"
        '    "Total Sales", [Total Sales]\n'
        ")\n"
        "ORDER BY [Total Sales] DESC"
    )

    with patch("app.services.llm_interface.is_llm_enabled", return_value=True), \
         patch("app.services.llm_interface.generate_dax_via_llm", return_value=fake_dax):
        return generate_dax(question)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", default=DEFAULT_QUESTION)
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use a mocked LLM provider instead of the real one",
    )
    args = parser.parse_args()

    if args.mock:
        print(">>> Running with MOCKED LLM provider")
        result = _run_mocked(args.question)
    else:
        print(">>> Running with REAL environment configuration")
        result = _run_real(args.question)

    # Pick only the diagnostic fields for clear output
    summary = {
        "question": result.get("question"),
        "generation_mode": result.get("generation_mode"),
        "intent": result.get("intent"),
        "llm_attempted": result.get("llm_attempted"),
        "llm_error_type": result.get("llm_error_type"),
        "llm_error_message_safe": result.get("llm_error_message_safe"),
        "fallback_reason": result.get("fallback_reason"),
        "supported": result.get("supported"),
        "confidence": result.get("confidence"),
        "dax_preview": (result.get("dax") or "")[:200],
        "warnings": result.get("warnings"),
    }

    print(json.dumps(summary, indent=2, ensure_ascii=False))

    if result.get("generation_mode") == "llm":
        print("\n[OK] LLM path is ACTIVE -- generation_mode=llm")
    elif result.get("llm_attempted"):
        print(f"\n[WARN] LLM was attempted but FAILED -- fallback_reason: {result.get('fallback_reason')}")
    else:
        print(f"\n[FAIL] LLM was NOT attempted -- fallback_reason: {result.get('fallback_reason')}")


if __name__ == "__main__":
    main()
