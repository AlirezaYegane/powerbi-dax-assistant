from __future__ import annotations

from scripts.run_phase5_quality_gate import _extract_questions, run_quality_gate


def test_extract_questions_from_list_of_strings() -> None:
    assert _extract_questions(["A", "B"]) == ["A", "B"]


def test_extract_questions_from_dict_items() -> None:
    payload = {
        "questions": [
            {"question": "Total sales"},
            {"text": "Sales by category"},
        ]
    }

    assert _extract_questions(payload) == ["Total sales", "Sales by category"]


def test_run_quality_gate_with_monkeypatched_answer(monkeypatch) -> None:
    from scripts import run_phase5_quality_gate as gate

    def fake_answer_question(question: str) -> dict:
        return {
            "question": question,
            "dax": 'EVALUATE ROW("Total Sales", [Total Sales])',
            "validation": {"status": "passed", "passed": True, "query_shape": "single_row"},
            "result": {
                "columns": ["Total Sales"],
                "rows": [{"Total Sales": 1}],
                "raw_row_count": 1,
            },
            "confidence": 0.9,
            "elapsed_ms": 10,
            "repaired": False,
            "explanation": "ok",
        }

    monkeypatch.setattr(gate, "answer_question", fake_answer_question)

    report = run_quality_gate(["Total sales"], acceptance_threshold=0.8)

    assert report["gate_passed"] is True
    assert report["passed_count"] == 1
    assert report["execution_passed_count"] == 1
