from __future__ import annotations

from typing import Any

from app.services import ask_pipeline


class DummyExecutionResult:
    def to_dict(self) -> dict[str, Any]:
        return {
            "columns": ["Category", "Total Sales"],
            "rows": [
                {
                    "Category": "Computers",
                    "Total Sales": 57101664.83,
                }
            ],
            "raw_row_count": 1,
            "elapsed_ms": 12,
        }


class DummyExecutor:
    def execute_dax(self, dax: str) -> DummyExecutionResult:
        assert dax.startswith("EVALUATE")
        return DummyExecutionResult()


def test_answer_question_runs_generate_validate_execute(monkeypatch) -> None:
    monkeypatch.setattr(
        ask_pipeline,
        "generate_dax_for_question",
        lambda question: {
            "dax": 'EVALUATE ROW("Total Sales", [Total Sales])',
            "intent": "total_sales",
        },
    )
    monkeypatch.setattr(
        ask_pipeline,
        "validate_generated_dax",
        lambda dax: {
            "status": "passed",
            "passed": True,
            "errors": [],
            "warnings": [],
        },
    )

    response = ask_pipeline.answer_question(
        "Total sales",
        executor=DummyExecutor(),  # type: ignore[arg-type]
    )

    assert response["question"] == "Total sales"
    assert response["validation"]["passed"] is True
    assert response["result"]["rows"][0]["Category"] == "Computers"
    assert response["confidence"] > 0
    assert response["repaired"] is False


def test_answer_question_does_not_execute_invalid_dax(monkeypatch) -> None:
    monkeypatch.setattr(
        ask_pipeline,
        "generate_dax_for_question",
        lambda question: {
            "dax": 'EVALUATE ROW("Fake", [Fake Sales])',
            "intent": "bad",
        },
    )
    monkeypatch.setattr(
        ask_pipeline,
        "validate_generated_dax",
        lambda dax: {
            "status": "failed",
            "passed": False,
            "errors": [{"code": "UNKNOWN_MEASURE"}],
            "warnings": [],
        },
    )

    response = ask_pipeline.answer_question("Fake question")

    assert response["validation"]["passed"] is False
    assert response["result"]["rows"] == []
    assert response["confidence"] == 0.0
    assert "not pass validation" in response["explanation"]
