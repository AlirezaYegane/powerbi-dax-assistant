from __future__ import annotations

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_business_glossary_exists_and_maps_core_terms() -> None:
    path = PROJECT_ROOT / "schema" / "business_glossary.json"

    assert path.exists()

    glossary = json.loads(path.read_text(encoding="utf-8"))
    terms = glossary["terms"]

    assert terms["sales"]["maps_to"] == "[Total Sales]"
    assert terms["revenue"]["maps_to"] == "[Total Sales]"
    assert terms["profit"]["maps_to"] == "[Gross Margin]"
    assert terms["margin"]["maps_to"] == "[Gross Margin %]"
    assert terms["customers"]["maps_to"] == "[Customer Count]"


def test_execute_limits_exist_and_are_safe() -> None:
    path = PROJECT_ROOT / "schema" / "execute_limits.json"

    assert path.exists()

    limits = json.loads(path.read_text(encoding="utf-8"))

    assert limits["require_evaluate"] is True
    assert limits["allow_multiple_statements"] is False
    assert limits["allow_measure_definitions"] is False
    assert limits["max_repair_attempts"] == 2
    assert limits["max_rows"] <= 500

    blocked = set(limits["blocked_patterns"])
    assert "DEFINE MEASURE" in blocked
    assert "DROP " in blocked
