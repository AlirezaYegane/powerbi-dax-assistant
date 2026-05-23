from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_demo_examples_endpoint_returns_cached_examples() -> None:
    response = client.get("/demo/examples")

    assert response.status_code == 200

    payload = response.json()

    assert payload["status"] == "ok"
    assert payload["mode"] == "demo"
    assert payload["mode_label"] == "Demo Mode — cached result, not live API"
    assert payload["count"] >= 3
    assert payload["examples"][0]["dax"].strip().upper().startswith("EVALUATE")


def test_demo_ask_endpoint_returns_cached_answer_without_logging() -> None:
    examples_response = client.get("/demo/examples?limit=1")
    question = examples_response.json()["examples"][0]["question"]

    response = client.post(
        "/demo/ask?log=false",
        json={"question": question},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["question"] == question
    assert payload["mode"] == "demo"
    assert payload["mode_label"] == "Demo Mode — cached result, not live API"
    assert payload["dax"].strip().upper().startswith("EVALUATE")
    assert payload["validation"]["status"] == "passed"
    assert payload["confidence"] == 1.0


def test_demo_ask_endpoint_rejects_unknown_question() -> None:
    response = client.post(
        "/demo/ask?log=false",
        json={"question": "This cached question does not exist"},
    )

    assert response.status_code == 404

    detail = response.json()["detail"]

    assert detail["mode_label"] == "Demo Mode — cached result, not live API"
    assert detail["available_examples"]


def test_recent_audit_endpoint_is_available() -> None:
    response = client.get("/audit/recent?limit=5")

    assert response.status_code == 200

    payload = response.json()

    assert payload["status"] == "ok"
    assert "events" in payload
