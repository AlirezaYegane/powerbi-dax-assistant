from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services import ask_pipeline


def test_ask_api_returns_pipeline_response(monkeypatch) -> None:
    monkeypatch.setattr(
        ask_pipeline,
        "answer_question",
        lambda question: {
            "question": question,
            "dax": 'EVALUATE ROW("Total Sales", [Total Sales])',
            "validation": {"status": "passed", "passed": True},
            "result": {
                "columns": ["Total Sales"],
                "rows": [{"Total Sales": 318411954.12}],
                "raw_row_count": 1,
                "elapsed_ms": 10,
            },
            "explanation": "The result for Total Sales is 318,411,954.12.",
            "confidence": 0.9,
            "elapsed_ms": 20,
            "repaired": False,
        },
    )

    client = TestClient(app)
    response = client.post("/ask", json={"question": "Total sales"})

    assert response.status_code == 200
    body = response.json()

    assert body["question"] == "Total sales"
    assert body["validation"]["passed"] is True
    assert body["result"]["rows"][0]["Total Sales"] == 318411954.12
