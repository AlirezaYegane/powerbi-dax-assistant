from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_prompt_context_endpoint_returns_prompt_parts() -> None:
    response = client.post(
        "/generate-dax/prompt-context",
        json={"question": "Total sales by product category"},
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["question"] == "Total sales by product category"
    assert "system_prompt" in payload
    assert "user_prompt" in payload
    assert "SEMANTIC MODEL SCHEMA" in payload["user_prompt"]
    assert "BUSINESS GLOSSARY" in payload["user_prompt"]
    assert "FEW-SHOT EXAMPLES" in payload["user_prompt"]
    assert payload["few_shot_examples"]


def test_prompt_context_endpoint_accepts_candidate_dax() -> None:
    candidate = "EVALUATE\nROW(\"Total Sales\", [Total Sales])"

    response = client.post(
        "/generate-dax/prompt-context",
        json={
            "question": "Check this query",
            "candidate_dax": candidate,
        },
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["candidate_dax"] == candidate
    assert "CANDIDATE DAX TO IMPROVE OR VALIDATE" in payload["user_prompt"]
