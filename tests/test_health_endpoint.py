from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_returns_structured_dependency_report(monkeypatch) -> None:
    monkeypatch.delenv("HEALTH_CHECK_TOKEN", raising=False)
    monkeypatch.delenv("USE_LLM_GENERATOR", raising=False)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)

    response = client.get("/health")
    assert response.status_code == 200

    body = response.json()
    for key in ("status", "alive", "schema_loaded", "generator", "powerbi", "key_vault", "demo_mode", "token_check"):
        assert key in body, f"missing {key} in /health response"

    assert body["alive"] is True
    assert isinstance(body["generator"], dict)
    assert "mode" in body["generator"]
    assert isinstance(body["powerbi"], dict)
    assert "all_present" in body["powerbi"]
    assert isinstance(body["key_vault"], dict)
    assert "mode" in body["key_vault"]
    assert isinstance(body["demo_mode"], dict)
    assert "available" in body["demo_mode"]


def test_health_does_not_leak_secret_values(monkeypatch) -> None:
    monkeypatch.setenv("POWERBI_CLIENT_SECRET", "super-secret-value-xyz")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-shouldnotappear")

    response = client.get("/health")
    body_text = response.text
    assert "super-secret-value-xyz" not in body_text
    assert "sk-shouldnotappear" not in body_text


def test_health_token_check_skipped_when_disabled(monkeypatch) -> None:
    monkeypatch.delenv("HEALTH_CHECK_TOKEN", raising=False)
    response = client.get("/health")
    body = response.json()
    assert body["token_check"]["checked"] is False


def test_health_token_check_acquired_when_enabled_with_mocked_token(monkeypatch) -> None:
    monkeypatch.setenv("HEALTH_CHECK_TOKEN", "true")
    # Populate the env vars the health check looks at so it actually attempts
    # the token call. None of these are real secrets.
    monkeypatch.setenv("POWERBI_TENANT_ID", "11111111-1111-1111-1111-111111111111")
    monkeypatch.setenv("POWERBI_CLIENT_ID", "22222222-2222-2222-2222-222222222222")
    monkeypatch.setenv("POWERBI_CLIENT_SECRET", "fake-secret-not-real")
    monkeypatch.setenv("POWERBI_GROUP_ID", "33333333-3333-3333-3333-333333333333")
    monkeypatch.setenv("POWERBI_DATASET_ID", "44444444-4444-4444-4444-444444444444")

    # Patch the entra module's token function so no live Power BI call happens.
    with patch(
        "app.auth.entra.get_powerbi_access_token",
        return_value="mock-bearer-token",
    ):
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()

    assert body["token_check"]["checked"] is True
    assert body["token_check"]["acquired"] is True
    # The mock token value itself must not be reflected in the response body.
    assert "mock-bearer-token" not in response.text


def test_health_token_check_reports_failure_safely_when_acquisition_throws(monkeypatch) -> None:
    monkeypatch.setenv("HEALTH_CHECK_TOKEN", "true")
    monkeypatch.setenv("POWERBI_TENANT_ID", "11111111-1111-1111-1111-111111111111")
    monkeypatch.setenv("POWERBI_CLIENT_ID", "22222222-2222-2222-2222-222222222222")
    monkeypatch.setenv("POWERBI_CLIENT_SECRET", "fake-secret-not-real")
    monkeypatch.setenv("POWERBI_GROUP_ID", "33333333-3333-3333-3333-333333333333")
    monkeypatch.setenv("POWERBI_DATASET_ID", "44444444-4444-4444-4444-444444444444")

    with patch(
        "app.auth.entra.get_powerbi_access_token",
        side_effect=RuntimeError("HTTP 401 invalid_client"),
    ):
        response = client.get("/health")

    body = response.json()
    assert body["token_check"]["checked"] is True
    assert body["token_check"]["acquired"] is False
    assert "error" in body["token_check"]
    # The secret value must not be exposed even on failure.
    assert "fake-secret-not-real" not in response.text
