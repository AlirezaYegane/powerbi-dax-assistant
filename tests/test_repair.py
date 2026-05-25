from __future__ import annotations

from unittest.mock import patch

from app.services.repair import REPAIR_MODE_LLM, repair_dax


def test_repair_removes_markdown_fence_and_adds_evaluate() -> None:
    attempt = repair_dax(
        question="total sales",
        dax='```dax\nROW("Total Sales", [Total Sales])\n```',
        validation={
            "status": "failed",
            "errors": [{"code": "MISSING_EVALUATE"}],
            "repair_context": {"max_repair_attempts": 2},
        },
        attempt=1,
    )

    assert attempt.applied is True
    assert attempt.dax_after == 'EVALUATE\nROW("Total Sales", [Total Sales])'


def test_repair_applies_suggested_replacement_from_repair_context() -> None:
    attempt = repair_dax(
        question="sales",
        dax='EVALUATE ROW("Sales", [Totl Sales])',
        validation={
            "status": "failed",
            "errors": [{"code": "UNKNOWN_MEASURE"}],
            "repair_context": {
                "suggested_replacements": [
                    {
                        "from": "[Totl Sales]",
                        "to": "[Total Sales]",
                    }
                ]
            },
        },
        attempt=1,
    )

    assert attempt.applied is True
    assert "[Total Sales]" in attempt.dax_after
    assert "[Totl Sales]" not in attempt.dax_after


def test_repair_uses_llm_when_enabled_and_returns_corrected_query() -> None:
    repaired_dax = 'EVALUATE\nSUMMARIZECOLUMNS(\'Product\'[Category], "Total Sales", [Total Sales])'

    with patch("app.services.repair._llm_repair_enabled", return_value=True), patch(
        "app.services.llm_interface.repair_dax_via_llm", return_value=repaired_dax
    ):
        attempt = repair_dax(
            question="Sales by product category",
            dax='EVALUATE\nSUMMARIZECOLUMNS(\'Product\'[Categry], "Total Sales", [Total Sales])',
            validation={
                "status": "failed",
                "errors": [
                    {
                        "code": "UNKNOWN_COLUMN",
                        "message": "Unknown column reference: 'Product'[Categry]",
                        "suggestion": "'Product'[Category]",
                    }
                ],
                "references": {"tables": ["Product"], "columns": [], "measures": ["[Total Sales]"]},
                "repair_context": {"max_repair_attempts": 2},
            },
            attempt=1,
        )

    assert attempt.applied is True
    assert attempt.mode == REPAIR_MODE_LLM
    assert "'Product'[Category]" in attempt.dax_after
    assert "[Categry]" not in attempt.dax_after


def test_repair_falls_back_to_suggestion_when_llm_unavailable() -> None:
    with patch("app.services.repair._llm_repair_enabled", return_value=False):
        attempt = repair_dax(
            question="sales",
            dax='EVALUATE ROW("Sales", [Totl Sales])',
            validation={
                "status": "failed",
                "errors": [{"code": "UNKNOWN_MEASURE"}],
                "repair_context": {
                    "suggested_replacements": [
                        {"from": "[Totl Sales]", "to": "[Total Sales]"}
                    ]
                },
            },
            attempt=1,
        )

    assert attempt.applied is True
    assert attempt.mode == "suggestion_repair"
    assert "[Total Sales]" in attempt.dax_after


def test_repair_reports_noop_when_no_repair_available() -> None:
    attempt = repair_dax(
        question="bad",
        dax="BAD QUERY",
        validation={
            "status": "failed",
            "errors": [{"code": "UNKNOWN"}],
            "repair_context": {},
        },
        attempt=1,
    )

    assert attempt.applied is False
    assert attempt.dax_after == "BAD QUERY"
