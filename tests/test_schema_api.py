from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["schema_loaded"] is True


def test_schema_endpoint() -> None:
    response = client.get("/schema")

    assert response.status_code == 200
    body = response.json()

    assert "summary" in body
    assert "tables" in body
    assert "measures" in body
    assert "relationships" in body
    assert "allow_list" in body
    assert "Sales" in body["allow_list"]["tables"]
    assert "[Total Sales]" in body["allow_list"]["measures"]


def test_schema_allow_list_endpoint() -> None:
    response = client.get("/schema/allow-list")

    assert response.status_code == 200
    body = response.json()

    assert "tables" in body
    assert "columns" in body
    assert "measures" in body
