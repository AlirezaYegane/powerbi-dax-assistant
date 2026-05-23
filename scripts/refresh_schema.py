from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MEASURES_FILE = PROJECT_ROOT / "powerbi" / "measures.dax"
SCHEMA_DIR = PROJECT_ROOT / "schema"
MODEL_CARD_PATH = SCHEMA_DIR / "model_card.json"


TABLE_NAME_OVERRIDES = {
    "sales": "Sales",
    "fact_sales": "Sales",
    "date": "Date",
    "dim_date": "Date",
    "product": "Product",
    "dim_product": "Product",
    "customer": "Customer",
    "dim_customer": "Customer",
    "store": "Store",
    "dim_store": "Store",
    "geography": "Geography",
    "dim_geography": "Geography",
}


CORE_MEASURES = [
    "Total Sales",
    "Total Quantity",
    "Total Cost",
    "Gross Margin",
    "Gross Margin %",
    "Sales LY",
    "Sales YoY %",
    "Sales YTD",
    "Avg Order Value",
    "Customer Count",
]


def canonical_table_name(path: Path) -> str:
    key = path.stem.lower().replace("-", "_").replace(" ", "_")
    if key in TABLE_NAME_OVERRIDES:
        return TABLE_NAME_OVERRIDES[key]

    parts = re.split(r"[_\s\-]+", path.stem)
    return "".join(part[:1].upper() + part[1:] for part in parts if part)


def sample_csv_rows(path: Path, max_rows: int = 100) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        rows: list[dict[str, str]] = []
        for idx, row in enumerate(reader):
            if idx >= max_rows:
                break
            rows.append({k: (v or "") for k, v in row.items()})
    return fields, rows


def looks_int(value: str) -> bool:
    try:
        int(value)
        return True
    except ValueError:
        return False


def looks_float(value: str) -> bool:
    try:
        float(value)
        return True
    except ValueError:
        return False


def looks_date(value: str) -> bool:
    value = value.strip()
    if not value:
        return False

    formats = ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d")
    return any(_try_parse_date(value, fmt) for fmt in formats)


def _try_parse_date(value: str, fmt: str) -> bool:
    try:
        datetime.strptime(value[:10], fmt)
        return True
    except ValueError:
        return False


def infer_data_type(values: list[str]) -> str:
    non_empty = [v.strip() for v in values if v and v.strip()]
    if not non_empty:
        return "text"

    if all(looks_int(v) for v in non_empty):
        return "integer"

    if all(looks_float(v) for v in non_empty):
        return "decimal"

    if all(looks_date(v) for v in non_empty):
        return "date"

    return "text"


def infer_semantic_type(column_name: str, data_type: str) -> str:
    name = column_name.lower()

    if name.endswith("key") or name.endswith("id") or name in {"key", "id"}:
        return "key"

    if "date" in name:
        return "date"

    if any(token in name for token in ["sales", "amount", "cost", "price", "revenue", "margin"]):
        return "currency_or_amount"

    if any(token in name for token in ["quantity", "count", "number"]):
        return "quantity_or_count"

    if data_type in {"integer", "decimal"}:
        return "numeric"

    return "attribute"


def build_tables() -> dict[str, Any]:
    if not PROCESSED_DIR.exists():
        raise FileNotFoundError(f"Processed data folder not found: {PROCESSED_DIR}")

    csv_files = sorted(PROCESSED_DIR.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in: {PROCESSED_DIR}")

    tables: dict[str, Any] = {}

    for csv_path in csv_files:
        table_name = canonical_table_name(csv_path)
        fields, rows = sample_csv_rows(csv_path)

        columns = []
        for field in fields:
            values = [row.get(field, "") for row in rows]
            data_type = infer_data_type(values)
            columns.append(
                {
                    "name": field,
                    "data_type": data_type,
                    "semantic_type": infer_semantic_type(field, data_type),
                }
            )

        tables[table_name] = {
            "source_file": str(csv_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "row_sample_size": len(rows),
            "columns": columns,
        }

    return tables


def parse_measures() -> list[dict[str, str]]:
    if not MEASURES_FILE.exists():
        return [{"name": name, "expression": ""} for name in CORE_MEASURES]

    text = MEASURES_FILE.read_text(encoding="utf-8-sig")
    measures: list[dict[str, str]] = []

    current_name: str | None = None
    current_expr: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("--"):
            continue

        match = re.match(r"^([A-Za-z0-9 _%/\-]+)\s*=\s*(.+)$", line)
        if match:
            if current_name:
                measures.append(
                    {
                        "name": current_name.strip(),
                        "expression": "\n".join(current_expr).strip(),
                    }
                )

            current_name = match.group(1).strip()
            current_expr = [match.group(2).strip()]
        elif current_name:
            current_expr.append(raw_line.rstrip())

    if current_name:
        measures.append(
            {
                "name": current_name.strip(),
                "expression": "\n".join(current_expr).strip(),
            }
        )

    seen = {m["name"] for m in measures}
    for name in CORE_MEASURES:
        if name not in seen:
            measures.append({"name": name, "expression": ""})

    return measures


def column_names(tables: dict[str, Any], table: str) -> set[str]:
    if table not in tables:
        return set()
    return {col["name"] for col in tables[table]["columns"]}


def infer_relationships(tables: dict[str, Any]) -> list[dict[str, str]]:
    relationships: list[dict[str, str]] = []

    def add_if_exists(
        from_table: str,
        from_column: str,
        to_table: str,
        to_column: str,
        cardinality: str = "many-to-one",
    ) -> None:
        if from_column in column_names(tables, from_table) and to_column in column_names(tables, to_table):
            relationships.append(
                {
                    "from_table": from_table,
                    "from_column": from_column,
                    "to_table": to_table,
                    "to_column": to_column,
                    "cardinality": cardinality,
                }
            )

    add_if_exists("Sales", "ProductKey", "Product", "ProductKey")
    add_if_exists("Sales", "CustomerKey", "Customer", "CustomerKey")
    add_if_exists("Sales", "StoreKey", "Store", "StoreKey")
    add_if_exists("Sales", "DateKey", "Date", "DateKey")
    add_if_exists("Sales", "OrderDate", "Date", "Date")

    return relationships


def build_model_card() -> dict[str, Any]:
    tables = build_tables()
    measures = parse_measures()
    relationships = infer_relationships(tables)

    return {
        "version": 1,
        "model_name": "Power BI DAX Assistant Sales Model",
        "generated_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "source": {
            "processed_data_dir": str(PROCESSED_DIR.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "measures_file": str(MEASURES_FILE.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "note": "Generated from local Phase 1 assets. Keep this aligned with the published Power BI semantic model.",
        },
        "tables": tables,
        "measures": measures,
        "relationships": relationships,
    }


def validate_model_card(card: dict[str, Any]) -> None:
    if not card.get("tables"):
        raise ValueError("model_card has no tables")

    if not card.get("measures"):
        raise ValueError("model_card has no measures")

    required_tables = {"Sales", "Product", "Date"}
    missing_tables = sorted(required_tables - set(card["tables"]))
    if missing_tables:
        raise ValueError(f"Missing expected core tables: {missing_tables}")

    measure_names = {m["name"] for m in card["measures"]}
    required_measures = {"Total Sales", "Gross Margin %"}
    missing_measures = sorted(required_measures - measure_names)
    if missing_measures:
        raise ValueError(f"Missing expected core measures: {missing_measures}")

    product_columns = column_names(card["tables"], "Product")
    if "Category" not in product_columns:
        raise ValueError("Missing expected Product[Category] column")


def main() -> None:
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    card = build_model_card()
    validate_model_card(card)

    MODEL_CARD_PATH.write_text(
        json.dumps(card, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(json.dumps(
        {
            "status": "ok",
            "model_card": str(MODEL_CARD_PATH.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "tables": sorted(card["tables"]),
            "measures": len(card["measures"]),
            "relationships": len(card["relationships"]),
        },
        indent=2,
    ))


if __name__ == "__main__":
    main()
