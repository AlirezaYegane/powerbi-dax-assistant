from __future__ import annotations

import os
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generate_dax_endpoint_returns_query() -> None:
    response = client.post(
        "/generate-dax",
        json={"question": "Total sales by product category"},
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["question"] == "Total sales by product category"
    assert payload["dax"].startswith("EVALUATE")
    assert payload["intent"] == "sales_by_category"
    assert payload["confidence"] >= 0.8


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generated_dax_passes_validator_endpoint() -> None:
    generated = client.post(
        "/generate-dax",
        json={"question": "Top 10 customers by sales"},
    )

    assert generated.status_code == 200
    dax = generated.json()["dax"]

    validated = client.post(
        "/validate-dax",
        json={"dax": dax},
    )

    assert validated.status_code == 200
    payload = validated.json()
    assert payload["passed"] is True
