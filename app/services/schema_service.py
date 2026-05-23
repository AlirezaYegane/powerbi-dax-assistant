from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_CARD_PATH = PROJECT_ROOT / "schema" / "model_card.json"


class SchemaServiceError(ValueError):
    """Raised when the schema/model card is missing or invalid."""


def load_model_card(path: Path | None = None) -> dict[str, Any]:
    model_card_path = path or DEFAULT_MODEL_CARD_PATH

    if not model_card_path.exists():
        raise SchemaServiceError(f"Model card not found: {model_card_path}")

    try:
        card = json.loads(model_card_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SchemaServiceError(f"Invalid JSON in model card: {exc}") from exc

    validate_model_card(card)
    return card


def validate_model_card(card: dict[str, Any]) -> None:
    required_top_level = {"version", "model_name", "source", "tables", "measures", "relationships"}
    missing = sorted(required_top_level - set(card))
    if missing:
        raise SchemaServiceError(f"Model card missing required keys: {missing}")

    if not isinstance(card["tables"], dict) or not card["tables"]:
        raise SchemaServiceError("Model card must contain a non-empty tables object")

    if not isinstance(card["measures"], list) or not card["measures"]:
        raise SchemaServiceError("Model card must contain a non-empty measures list")

    if not isinstance(card["relationships"], list):
        raise SchemaServiceError("Model card relationships must be a list")

    for table_name, table in card["tables"].items():
        if not isinstance(table_name, str) or not table_name:
            raise SchemaServiceError("Every table must have a valid name")

        columns = table.get("columns")
        if not isinstance(columns, list) or not columns:
            raise SchemaServiceError(f"Table {table_name} must contain a non-empty columns list")

        for column in columns:
            if "name" not in column:
                raise SchemaServiceError(f"Table {table_name} has a column without a name")


def get_table_names(card: dict[str, Any]) -> list[str]:
    return sorted(card["tables"].keys())


def get_measure_names(card: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for measure in card["measures"]:
        if isinstance(measure, str):
            names.append(measure)
        else:
            names.append(measure["name"])
    return sorted(names)


def get_column_references(card: dict[str, Any]) -> list[str]:
    refs: list[str] = []

    for table_name, table in card["tables"].items():
        for column in table["columns"]:
            refs.append(f"'{table_name}'[{column['name']}]")

    return sorted(refs)


def get_measure_references(card: dict[str, Any]) -> list[str]:
    return sorted(f"[{name}]" for name in get_measure_names(card))


def build_allow_list(card: dict[str, Any]) -> dict[str, list[str]]:
    return {
        "tables": get_table_names(card),
        "columns": get_column_references(card),
        "measures": get_measure_references(card),
    }


def summarize_schema(card: dict[str, Any]) -> dict[str, Any]:
    table_count = len(card["tables"])
    column_count = sum(len(table["columns"]) for table in card["tables"].values())
    measure_count = len(card["measures"])
    relationship_count = len(card["relationships"])

    return {
        "model_name": card["model_name"],
        "version": card["version"],
        "generated_at_utc": card.get("generated_at_utc"),
        "table_count": table_count,
        "column_count": column_count,
        "measure_count": measure_count,
        "relationship_count": relationship_count,
    }


def get_schema_response(path: Path | None = None) -> dict[str, Any]:
    card = load_model_card(path)

    return {
        "summary": summarize_schema(card),
        "tables": card["tables"],
        "measures": card["measures"],
        "relationships": card["relationships"],
        "allow_list": build_allow_list(card),
    }


def reference_exists(card: dict[str, Any], reference: str) -> bool:
    allow_list = build_allow_list(card)
    all_refs = set(allow_list["tables"]) | set(allow_list["columns"]) | set(allow_list["measures"])
    return reference in all_refs
