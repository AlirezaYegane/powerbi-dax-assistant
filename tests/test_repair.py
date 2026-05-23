from __future__ import annotations

from app.services.repair import repair_dax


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
