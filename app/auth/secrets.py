"""Secret provider with Azure Key Vault support and a safe .env fallback.

Resolution order for a logical secret name (e.g. ``powerbi-client-secret``):

1. If ``KEY_VAULT_NAME`` or ``AZURE_KEY_VAULT_URL`` is set AND the Azure SDK
   packages are installed, attempt to read the secret from Key Vault via
   DefaultAzureCredential.
2. If Key Vault is not configured or lookup fails, fall back to environment
   variables. The provider knows two mapping conventions:
   - logical ``foo-bar`` -> env ``FOO_BAR`` (default convention)
   - explicit env var name supplied by the caller via ``env_var``.
3. If neither produces a value, return ``None``. Callers decide whether the
   missing secret is fatal.

Secrets are never logged. The provider stores nothing on disk.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Optional

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


def _load_env() -> None:
    if load_dotenv is not None:
        try:
            load_dotenv()
        except Exception:  # pragma: no cover - environment specific
            pass


def _normalize_env_name(logical_name: str) -> str:
    return logical_name.replace("-", "_").upper()


def is_key_vault_configured() -> bool:
    _load_env()
    return bool(os.getenv("KEY_VAULT_NAME") or os.getenv("AZURE_KEY_VAULT_URL"))


def resolve_key_vault_url() -> Optional[str]:
    _load_env()
    explicit = os.getenv("AZURE_KEY_VAULT_URL")
    if explicit:
        return explicit
    name = os.getenv("KEY_VAULT_NAME")
    if not name:
        return None
    return f"https://{name}.vault.azure.net/"


@dataclass(frozen=True)
class SecretLookup:
    """Result of a secret lookup, including which source produced the value.

    The ``value`` is intentionally never included in ``__repr__``.
    """

    logical_name: str
    source: str
    found: bool

    def __post_init__(self) -> None:  # pragma: no cover - trivial
        pass


class SecretProvider:
    """Lazy Key Vault + env-var secret resolver.

    Designed to be injectable. Callers can pass a custom ``client`` (any object
    with ``get_secret(name).value``) to make this trivially mockable in tests.
    """

    def __init__(
        self,
        *,
        vault_url: Optional[str] = None,
        client: Any | None = None,
    ) -> None:
        _load_env()
        self._vault_url = vault_url or resolve_key_vault_url()
        self._client = client
        self._client_initialized = client is not None

    def _ensure_client(self) -> Any | None:
        if self._client_initialized:
            return self._client

        self._client_initialized = True

        if not self._vault_url:
            self._client = None
            return None

        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
        except ImportError:
            # Azure SDK not installed; .env fallback remains available.
            self._client = None
            return None

        try:
            credential = DefaultAzureCredential()
            self._client = SecretClient(vault_url=self._vault_url, credential=credential)
        except Exception:  # pragma: no cover - defensive
            self._client = None

        return self._client

    def _from_key_vault(self, logical_name: str) -> Optional[str]:
        client = self._ensure_client()
        if client is None:
            return None
        try:
            secret = client.get_secret(logical_name)
        except Exception:
            return None
        value = getattr(secret, "value", None)
        return value if isinstance(value, str) and value else None

    def _from_env(self, logical_name: str, env_var: Optional[str]) -> Optional[str]:
        if env_var:
            value = os.getenv(env_var)
            if value:
                return value
        normalized = _normalize_env_name(logical_name)
        value = os.getenv(normalized)
        return value if value else None

    def get(
        self,
        logical_name: str,
        *,
        env_var: Optional[str] = None,
        default: Optional[str] = None,
    ) -> Optional[str]:
        """Return the secret value or ``default`` (and don't log the value)."""
        if self._vault_url:
            value = self._from_key_vault(logical_name)
            if value:
                return value

        value = self._from_env(logical_name, env_var)
        if value:
            return value

        return default

    def lookup(self, logical_name: str, *, env_var: Optional[str] = None) -> SecretLookup:
        """Diagnostic version of get() — returns source info, never the value."""
        if self._vault_url and self._from_key_vault(logical_name):
            return SecretLookup(
                logical_name=logical_name,
                source="key_vault",
                found=True,
            )
        if self._from_env(logical_name, env_var):
            return SecretLookup(
                logical_name=logical_name,
                source="env",
                found=True,
            )
        return SecretLookup(
            logical_name=logical_name,
            source="key_vault" if self._vault_url else "env",
            found=False,
        )


_default_provider: SecretProvider | None = None


def get_default_provider() -> SecretProvider:
    global _default_provider
    if _default_provider is None:
        _default_provider = SecretProvider()
    return _default_provider


def get_secret(
    logical_name: str,
    *,
    env_var: Optional[str] = None,
    default: Optional[str] = None,
) -> Optional[str]:
    """Convenience wrapper around the process-wide default provider."""
    return get_default_provider().get(logical_name, env_var=env_var, default=default)


def reset_default_provider() -> None:
    """Test helper to clear the cached provider so env changes take effect."""
    global _default_provider
    _default_provider = None
