from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_AUDIT_PATH = Path("artifacts/audit/requests.jsonl")

SENSITIVE_KEY_PARTS = (
    "secret",
    "token",
    "password",
    "api_key",
    "apikey",
    "authorization",
    "connection_string",
    "client_secret",
)


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)


def redact_sensitive_values(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if _is_sensitive_key(str(key)):
                redacted[str(key)] = "***REDACTED***"
            else:
                redacted[str(key)] = redact_sensitive_values(item)
        return redacted

    if isinstance(value, list):
        return [redact_sensitive_values(item) for item in value]

    return value


def build_audit_event(
    *,
    question: str,
    dax: str | None = None,
    validation_status: str | None = None,
    repaired: bool = False,
    elapsed_ms: int | None = None,
    result_shape: dict[str, int] | None = None,
    mode: str = "live",
    metadata: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    safe_metadata = redact_sensitive_values(metadata or {})

    return {
        "request_id": request_id or str(uuid.uuid4()),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "question": question,
        "dax": dax,
        "validation_status": validation_status,
        "repaired": repaired,
        "elapsed_ms": elapsed_ms,
        "result_shape": result_shape or {"rows": 0, "columns": 0},
        "metadata": safe_metadata,
    }


def append_audit_event(
    event: dict[str, Any],
    path: Path = DEFAULT_AUDIT_PATH,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)

    safe_event = redact_sensitive_values(event)

    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(safe_event, ensure_ascii=False, sort_keys=True))
        file.write("\n")

    return path


def read_recent_audit_events(
    *,
    limit: int = 20,
    path: Path = DEFAULT_AUDIT_PATH,
) -> list[dict[str, Any]]:
    if limit <= 0:
        return []

    if not path.exists():
        return []

    lines = path.read_text(encoding="utf-8").splitlines()
    recent_lines = lines[-limit:]

    events: list[dict[str, Any]] = []
    for line in recent_lines:
        if line.strip():
            events.append(json.loads(line))

    return events
