from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_validate_dax_endpoint_passes_valid_query() -> None:
    response = client.post(
        "/validate-dax",
        json={"dax": 'EVALUATE ROW("Total Sales", [Total Sales])'},
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "passed"
    assert body["passed"] is True
    assert "[Total Sales]" in body["references"]["measures"]


def test_validate_dax_endpoint_rejects_fake_column() -> None:
    response = client.post(
        "/validate-dax",
        json={
            "dax": """
            EVALUATE
            SUMMARIZECOLUMNS(
                'Product'[Categry],
                "Total Sales", [Total Sales]
            )
            """
        },
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "failed"
    assert body["passed"] is False

    error_codes = {error["code"] for error in body["errors"]}
    assert "UNKNOWN_COLUMN" in error_codes
