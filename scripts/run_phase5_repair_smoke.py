from __future__ import annotations

import json
from typing import Any

from app.services import ask_pipeline
from app.services.executor import PowerBIExecutor


def fake_generate_dax_for_question(question: str) -> dict[str, Any]:
    return {
        "question": question,
        "dax": 'EVALUATE ROW("Sales", [Totl Sales])',
        "intent": "repair_demo_total_sales",
        "confidence": 0.5,
        "matched_terms": ["sales"],
        "warnings": ["Intentional typo for repair smoke test."],
    }


def fake_validate_generated_dax(dax: str) -> dict[str, Any]:
    if "[Totl Sales]" in dax:
        return {
            "status": "failed",
            "passed": False,
            "normalized_dax": dax,
            "query_shape": "single_row",
            "errors": [
                {
                    "code": "UNKNOWN_MEASURE",
                    "message": "Unknown measure [Totl Sales].",
                    "severity": "error",
                }
            ],
            "warnings": [],
            "repair_context": {
                "can_attempt_repair": True,
                "max_repair_attempts": 2,
                "query_shape": "single_row",
                "error_codes": ["UNKNOWN_MEASURE"],
                "warning_codes": [],
                "suggested_replacements": [
                    {
                        "from": "[Totl Sales]",
                        "to": "[Total Sales]",
                    }
                ],
                "hints": ["Use the closest known measure from the schema."],
            },
        }

    return {
        "status": "passed",
        "passed": True,
        "normalized_dax": dax,
        "query_shape": "single_row",
        "errors": [],
        "warnings": [],
        "repair_context": {
            "can_attempt_repair": False,
            "max_repair_attempts": 2,
            "query_shape": "single_row",
            "error_codes": [],
            "warning_codes": [],
            "suggested_replacements": [],
            "hints": [],
        },
    }


def main() -> None:
    original_generate = ask_pipeline.generate_dax_for_question
    original_validate = ask_pipeline.validate_generated_dax

    ask_pipeline.generate_dax_for_question = fake_generate_dax_for_question
    ask_pipeline.validate_generated_dax = fake_validate_generated_dax

    try:
        response = ask_pipeline.answer_question(
            "Total sales with intentional typo",
            executor=PowerBIExecutor(),
        )
        print(json.dumps(response, indent=2, ensure_ascii=False))
    finally:
        ask_pipeline.generate_dax_for_question = original_generate
        ask_pipeline.validate_generated_dax = original_validate


if __name__ == "__main__":
    main()
