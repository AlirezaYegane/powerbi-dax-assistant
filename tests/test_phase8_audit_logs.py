from __future__ import annotations

import json

from app.services.audit import (
    append_audit_event,
    build_audit_event,
    read_recent_audit_events,
    redact_sensitive_values,
)


def test_audit_event_redacts_sensitive_metadata() -> None:
    payload = {
        "client_secret": "super-secret",
        "nested": {
            "access_token": "token-value",
            "safe": "visible",
        },
    }

    redacted = redact_sensitive_values(payload)

    assert redacted["client_secret"] == "***REDACTED***"
    assert redacted["nested"]["access_token"] == "***REDACTED***"
    assert redacted["nested"]["safe"] == "visible"


def test_append_and_read_recent_audit_events(tmp_path) -> None:
    audit_path = tmp_path / "requests.jsonl"

    event = build_audit_event(
        question="Total sales overall",
        dax='EVALUATE ROW("Total Sales", [Total Sales])',
        validation_status="passed",
        repaired=False,
        elapsed_ms=1200,
        result_shape={"rows": 1, "columns": 1},
        metadata={"client_secret": "do-not-store"},
    )

    append_audit_event(event, path=audit_path)

    raw_line = audit_path.read_text(encoding="utf-8").strip()
    parsed = json.loads(raw_line)

    assert parsed["question"] == "Total sales overall"
    assert parsed["validation_status"] == "passed"
    assert parsed["metadata"]["client_secret"] == "***REDACTED***"

    recent = read_recent_audit_events(limit=1, path=audit_path)

    assert len(recent) == 1
    assert recent[0]["result_shape"] == {"rows": 1, "columns": 1}
