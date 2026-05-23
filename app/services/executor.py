from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Callable

import requests

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

from app.auth.entra import get_powerbi_access_token


class PowerBIExecutorConfigError(RuntimeError):
    """Raised when Power BI workspace/dataset configuration is missing."""


class PowerBIExecutionError(RuntimeError):
    """Raised when Power BI ExecuteQueries API fails."""


def _load_env() -> None:
    if load_dotenv is not None:
        load_dotenv()


def _first_env(*names: str) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return None


@dataclass(frozen=True)
class PowerBIExecutorConfig:
    group_id: str
    dataset_id: str
    timeout_seconds: int = 60

    @classmethod
    def from_env(cls) -> "PowerBIExecutorConfig":
        _load_env()

        group_id = _first_env("POWERBI_GROUP_ID", "POWERBI_WORKSPACE_ID", "PBI_GROUP_ID", "PBI_WORKSPACE_ID", "GROUP_ID", "WORKSPACE_ID")
        dataset_id = _first_env("POWERBI_DATASET_ID", "PBI_DATASET_ID", "DATASET_ID")

        missing: list[str] = []
        if not group_id:
            missing.append("POWERBI_GROUP_ID / POWERBI_WORKSPACE_ID / PBI_GROUP_ID / PBI_WORKSPACE_ID / GROUP_ID / WORKSPACE_ID")
        if not dataset_id:
            missing.append("POWERBI_DATASET_ID / PBI_DATASET_ID / DATASET_ID")

        if missing:
            raise PowerBIExecutorConfigError(
                "Missing Power BI environment variables: " + ", ".join(missing)
            )

        return cls(group_id=group_id, dataset_id=dataset_id)


@dataclass(frozen=True)
class DaxExecutionResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    raw_row_count: int
    elapsed_ms: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "columns": self.columns,
            "rows": self.rows,
            "raw_row_count": self.raw_row_count,
            "elapsed_ms": self.elapsed_ms,
        }


def clean_powerbi_column_name(name: str) -> str:
    cleaned = name.strip()

    if cleaned.startswith("[") and cleaned.endswith("]"):
        return cleaned[1:-1]

    if "[" in cleaned and cleaned.endswith("]"):
        return cleaned.split("[", 1)[1][:-1]

    if "." in cleaned:
        return cleaned.rsplit(".", 1)[-1]

    return cleaned


def parse_execute_queries_response(payload: dict[str, Any], elapsed_ms: int = 0) -> DaxExecutionResult:
    try:
        result = payload["results"][0]
        table = result["tables"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise PowerBIExecutionError(
            f"Unexpected ExecuteQueries response shape: {payload}"
        ) from exc

    raw_rows = table.get("rows", [])
    if not isinstance(raw_rows, list):
        raise PowerBIExecutionError("ExecuteQueries response rows must be a list.")

    cleaned_rows: list[dict[str, Any]] = []
    ordered_columns: list[str] = []

    for raw_row in raw_rows:
        if not isinstance(raw_row, dict):
            raise PowerBIExecutionError("Each ExecuteQueries row must be an object.")

        cleaned_row: dict[str, Any] = {}
        for key, value in raw_row.items():
            clean_key = clean_powerbi_column_name(str(key))
            cleaned_row[clean_key] = value
            if clean_key not in ordered_columns:
                ordered_columns.append(clean_key)

        cleaned_rows.append(cleaned_row)

    return DaxExecutionResult(
        columns=ordered_columns,
        rows=cleaned_rows,
        raw_row_count=len(cleaned_rows),
        elapsed_ms=elapsed_ms,
    )


class PowerBIExecutor:
    def __init__(
        self,
        config: PowerBIExecutorConfig | None = None,
        token_provider: Callable[[], str] = get_powerbi_access_token,
    ) -> None:
        self.config = config or PowerBIExecutorConfig.from_env()
        self.token_provider = token_provider

    @property
    def execute_url(self) -> str:
        return (
            "https://api.powerbi.com/v1.0/myorg/"
            f"groups/{self.config.group_id}/datasets/{self.config.dataset_id}/executeQueries"
        )

    def execute_dax(self, dax: str) -> DaxExecutionResult:
        if not dax.strip():
            raise PowerBIExecutionError("DAX query is empty.")

        access_token = self.token_provider()

        started = time.perf_counter()
        response = requests.post(
            self.execute_url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json={
                "queries": [
                    {
                        "query": dax,
                    }
                ],
                "serializerSettings": {
                    "includeNulls": True,
                },
            },
            timeout=self.config.timeout_seconds,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        if response.status_code != 200:
            raise PowerBIExecutionError(
                f"Power BI ExecuteQueries failed. "
                f"HTTP {response.status_code}: {response.text[:2000]}"
            )

        return parse_execute_queries_response(response.json(), elapsed_ms=elapsed_ms)


def execute_dax(dax: str) -> dict[str, Any]:
    return PowerBIExecutor().execute_dax(dax).to_dict()
