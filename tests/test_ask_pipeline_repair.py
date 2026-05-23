from __future__ import annotations

from typing import Any

from app.services import ask_pipeline


class DummyExecutionResult:
    def to_dict(self) -> dict[str, Any]:
        return {
            "columns": ["Total Sales"],
            "rows": [{"Total Sales": 318411954.12}],
            "raw_row_count": 1,
            "elapsed_ms": 10,
        }


class DummyExecutor:
    def execute_dax(self, dax: str) -> DummyExecutionResult:
        assert "[Total Sales]" in dax
        assert "[Totl Sales]" not in dax
        return DummyExecutionResult()


def test_answer_question_repairs_then_executes(monkeypatch) -> None:
    monkeypatch.setattr(
        ask_pipeline,
        "generate_dax_for_question",
        lambda question: {
            "dax": 'EVALUATE ROW("Sales", [Totl Sales])',
            "intent": "total_sales",
        },
    )

    def fake_validate(dax: str) -> dict[str, Any]:
        if "[Totl Sales]" in dax:
            return {
                "status": "failed",
                "passed": False,
                "errors": [{"code": "UNKNOWN_MEASURE"}],
                "warnings": [],
                "repair_context": {
                    "max_repair_attempts": 2,
                    "suggested_replacements": [
                        {
                            "from": "[Totl Sales]",
                            "to": "[Total Sales]",
                        }
                    ],
                },
            }

        return {
            "status": "passed",
            "passed": True,
            "errors": [],
            "warnings": [],
            "repair_context": {
                "max_repair_attempts": 2,
            },
        }

    monkeypatch.setattr(ask_pipeline, "validate_generated_dax", fake_validate)

    response = ask_pipeline.answer_question(
        "Total sales",
        executor=DummyExecutor(),  # type: ignore[arg-type]
    )

    assert response["validation"]["passed"] is True
    assert response["repaired"] is True
    assert response["repair_attempts"][0]["applied"] is True
    assert response["result"]["rows"][0]["Total Sales"] == 318411954.12
