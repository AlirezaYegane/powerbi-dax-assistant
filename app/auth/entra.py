from __future__ import annotations

import os
from dataclasses import dataclass

import requests

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


POWER_BI_SCOPE = "https://analysis.windows.net/powerbi/api/.default"


class EntraConfigError(RuntimeError):
    """Raised when Entra ID configuration is missing."""


class EntraTokenError(RuntimeError):
    """Raised when token acquisition fails."""


def _load_env() -> None:
    if load_dotenv is not None:
        load_dotenv()


def _first_env(*names: str) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return None


def _resolve_with_key_vault(secret_name: str, *env_names: str) -> str | None:
    """Try Key Vault first (if configured), then fall back to env vars."""
    try:
        from app.auth.secrets import get_default_provider, is_key_vault_configured
    except ImportError:  # pragma: no cover - defensive
        return _first_env(*env_names)

    if is_key_vault_configured():
        provider = get_default_provider()
        for env_name in env_names:
            value = provider.get(secret_name, env_var=env_name)
            if value:
                return value
        kv_only = provider.get(secret_name)
        if kv_only:
            return kv_only

    return _first_env(*env_names)


@dataclass(frozen=True)
class EntraClientCredentials:
    tenant_id: str
    client_id: str
    client_secret: str

    @classmethod
    def from_env(cls) -> "EntraClientCredentials":
        _load_env()

        tenant_id = _resolve_with_key_vault(
            "powerbi-tenant-id",
            "POWERBI_TENANT_ID",
            "PBI_TENANT_ID",
            "AZURE_TENANT_ID",
            "TENANT_ID",
        )
        client_id = _resolve_with_key_vault(
            "powerbi-client-id",
            "POWERBI_CLIENT_ID",
            "PBI_CLIENT_ID",
            "AZURE_CLIENT_ID",
            "CLIENT_ID",
        )
        client_secret = _resolve_with_key_vault(
            "powerbi-client-secret",
            "POWERBI_CLIENT_SECRET",
            "PBI_CLIENT_SECRET",
            "AZURE_CLIENT_SECRET",
            "CLIENT_SECRET",
        )

        missing: list[str] = []
        if not tenant_id:
            missing.append("POWERBI_TENANT_ID / PBI_TENANT_ID / AZURE_TENANT_ID / TENANT_ID")
        if not client_id:
            missing.append("POWERBI_CLIENT_ID / PBI_CLIENT_ID / AZURE_CLIENT_ID / CLIENT_ID")
        if not client_secret:
            missing.append("POWERBI_CLIENT_SECRET / PBI_CLIENT_SECRET / AZURE_CLIENT_SECRET / CLIENT_SECRET")

        if missing:
            raise EntraConfigError(
                "Missing Entra ID environment variables: " + ", ".join(missing)
            )

        return cls(
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret,
        )


def get_powerbi_access_token(
    credentials: EntraClientCredentials | None = None,
    timeout_seconds: int = 30,
) -> str:
    creds = credentials or EntraClientCredentials.from_env()

    token_url = (
        f"https://login.microsoftonline.com/{creds.tenant_id}/oauth2/v2.0/token"
    )

    response = requests.post(
        token_url,
        data={
            "grant_type": "client_credentials",
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "scope": POWER_BI_SCOPE,
        },
        timeout=timeout_seconds,
    )

    if response.status_code != 200:
        raise EntraTokenError(
            f"Failed to acquire Power BI access token. "
            f"HTTP {response.status_code}: {response.text[:1000]}"
        )

    payload = response.json()
    access_token = payload.get("access_token")

    if not access_token:
        raise EntraTokenError("Token response did not include access_token.")

    return str(access_token)
