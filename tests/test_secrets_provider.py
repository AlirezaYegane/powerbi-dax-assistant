from __future__ import annotations

import os
from typing import Any
from unittest.mock import patch

from app.auth import secrets as secrets_mod


class _FakeSecret:
    def __init__(self, value: str) -> None:
        self.value = value


class _FakeClient:
    def __init__(self, store: dict[str, str], should_fail_for: set[str] | None = None) -> None:
        self._store = store
        self._fail = should_fail_for or set()

    def get_secret(self, name: str) -> Any:
        if name in self._fail:
            raise RuntimeError("kv unreachable")
        if name not in self._store:
            raise KeyError(name)
        return _FakeSecret(self._store[name])


def test_secret_provider_returns_env_when_key_vault_not_configured(monkeypatch) -> None:
    monkeypatch.delenv("KEY_VAULT_NAME", raising=False)
    monkeypatch.delenv("AZURE_KEY_VAULT_URL", raising=False)
    monkeypatch.setenv("POWERBI_CLIENT_ID", "env-client-id")

    secrets_mod.reset_default_provider()
    provider = secrets_mod.SecretProvider()

    assert provider.get("powerbi-client-id") == "env-client-id"
    lookup = provider.lookup("powerbi-client-id")
    assert lookup.found is True
    assert lookup.source == "env"


def test_secret_provider_prefers_key_vault_when_configured(monkeypatch) -> None:
    monkeypatch.setenv("AZURE_KEY_VAULT_URL", "https://demo-vault.vault.azure.net/")
    monkeypatch.setenv("POWERBI_CLIENT_ID", "env-client-id")

    fake_client = _FakeClient({"powerbi-client-id": "vault-client-id"})
    provider = secrets_mod.SecretProvider(client=fake_client)

    assert provider.get("powerbi-client-id") == "vault-client-id"
    lookup = provider.lookup("powerbi-client-id")
    assert lookup.found is True
    assert lookup.source == "key_vault"


def test_secret_provider_falls_back_to_env_when_key_vault_lookup_fails(monkeypatch) -> None:
    monkeypatch.setenv("AZURE_KEY_VAULT_URL", "https://demo-vault.vault.azure.net/")
    monkeypatch.setenv("POWERBI_CLIENT_SECRET", "env-secret")

    fake_client = _FakeClient(store={}, should_fail_for={"powerbi-client-secret"})
    provider = secrets_mod.SecretProvider(client=fake_client)

    # Key Vault throws, then env fallback wins.
    assert provider.get("powerbi-client-secret", env_var="POWERBI_CLIENT_SECRET") == "env-secret"


def test_secret_provider_returns_default_when_neither_source_has_value(monkeypatch) -> None:
    monkeypatch.delenv("KEY_VAULT_NAME", raising=False)
    monkeypatch.delenv("AZURE_KEY_VAULT_URL", raising=False)
    monkeypatch.delenv("DOES_NOT_EXIST", raising=False)

    provider = secrets_mod.SecretProvider()
    assert provider.get("does-not-exist", default="sentinel") == "sentinel"


def test_resolve_key_vault_url_from_name(monkeypatch) -> None:
    monkeypatch.delenv("AZURE_KEY_VAULT_URL", raising=False)
    monkeypatch.setenv("KEY_VAULT_NAME", "demo-vault")
    assert secrets_mod.resolve_key_vault_url() == "https://demo-vault.vault.azure.net/"


def test_secret_value_is_not_in_lookup_repr() -> None:
    lookup = secrets_mod.SecretLookup(
        logical_name="powerbi-client-secret",
        source="env",
        found=True,
    )
    rendered = repr(lookup)
    assert "powerbi-client-secret" in rendered
    # Defensive: no secret-looking placeholder leaked.
    assert "value=" not in rendered
