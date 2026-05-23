from __future__ import annotations

import json
import re
import string
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_CARD_PATH = PROJECT_ROOT / "schema" / "model_card.json"
LIMITS_PATH = PROJECT_ROOT / "schema" / "execute_limits.json"


def _load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _normalise_question(question: str) -> str:
    compact = question.strip().lower()
    compact = compact.translate(str.maketrans({ch: " " for ch in string.punctuation if ch != "%"}))
    compact = re.sub(r"\s+", " ", compact)
    return compact.strip()


def _extract_tables() -> dict[str, list[str]]:
    model_card = _load_json(MODEL_CARD_PATH, {"tables": {}})
    raw_tables = model_card.get("tables", {})
    tables: dict[str, list[str]] = {}

    if isinstance(raw_tables, dict):
        for table_name, payload in raw_tables.items():
            columns = payload.get("columns", []) if isinstance(payload, dict) else payload
            tables[str(table_name)] = [
                str(col["name"] if isinstance(col, dict) and "name" in col else col)
                for col in columns
                if isinstance(col, (str, dict))
            ]

    if isinstance(raw_tables, list):
        for payload in raw_tables:
            if not isinstance(payload, dict) or "name" not in payload:
                continue
            columns = payload.get("columns", [])
            tables[str(payload["name"])] = [
                str(col["name"] if isinstance(col, dict) and "name" in col else col)
                for col in columns
                if isinstance(col, (str, dict))
            ]

    return tables


def _column_ref(table: str, column: str) -> str:
    return f"'{table}'[{column}]"


def _find_column(preferred_tables: list[str], preferred_columns: list[str], fallback: str) -> str:
    tables = _extract_tables()
    table_lookup = {table.lower(): table for table in tables}

    for preferred_table in preferred_tables:
        actual_table = table_lookup.get(preferred_table.lower())
        if not actual_table:
            continue

        column_lookup = {column.lower(): column for column in tables[actual_table]}
        for preferred_column in preferred_columns:
            actual_column = column_lookup.get(preferred_column.lower())
            if actual_column:
                return _column_ref(actual_table, actual_column)

    for table, columns in tables.items():
        column_lookup = {column.lower(): column for column in columns}
        for preferred_column in preferred_columns:
            actual_column = column_lookup.get(preferred_column.lower())
            if actual_column:
                return _column_ref(table, actual_column)

    return fallback


def _top_n(question: str) -> int:
    limits = _load_json(LIMITS_PATH, {"default_top_n": 20, "max_top_n": 100})
    default_top_n = int(limits.get("default_top_n", 20))
    max_top_n = int(limits.get("max_top_n", 100))

    match = re.search(r"\b(?:top|bottom)\s+(\d+)\b", question)
    if not match:
        return default_top_n

    return max(1, min(int(match.group(1)), max_top_n))


def _year(question: str, default: int = 2023) -> int:
    match = re.search(r"\b(20\d{2})\b", question)
    return int(match.group(1)) if match else default


def _columns() -> dict[str, str]:
    return {
        "category": _find_column(["Product"], ["Category"], "'Product'[Category]"),
        "product": _find_column(["Product"], ["ProductName", "Product Name", "Name", "Product"], "'Product'[ProductName]"),
        "store": _find_column(["Store"], ["StoreName", "Store Name", "Name", "Store"], "'Store'[StoreName]"),
        "region": _find_column(["Store", "Customer"], ["Region", "Country", "State", "City", "StoreName"], "'Store'[StoreName]"),
        "customer": _find_column(["Customer"], ["CustomerName", "Customer Name", "Name", "CustomerKey"], "'Customer'[CustomerKey]"),
        "year": _find_column(["Date"], ["Year", "CalendarYear"], "'Date'[Year]"),
        "quarter": _find_column(["Date"], ["Quarter", "CalendarQuarter", "QuarterName"], "'Date'[Quarter]"),
        "month_number": _find_column(["Date"], ["MonthNumber", "Month Number", "MonthNo", "Month"], "'Date'[Month]"),
        "month_name": _find_column(["Date"], ["MonthName", "Month Name", "Month"], "'Date'[MonthName]"),
    }


def _result(
    *,
    question: str,
    dax: str,
    intent: str,
    confidence: float,
    matched_terms: list[str],
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "question": question,
        "dax": dax.strip(),
        "intent": intent,
        "confidence": confidence,
        "matched_terms": matched_terms,
        "warnings": warnings or [],
    }


def generate_dax(question: str) -> dict[str, Any]:
    original_question = question.strip()
    q = _normalise_question(question)
    cols = _columns()
    n = _top_n(q)
    year = _year(q)

    if not q:
        return _result(
            question=original_question,
            intent="fallback_total_sales",
            confidence=0.2,
            matched_terms=[],
            warnings=["Empty question. Returned a safe default total sales query."],
            dax='EVALUATE\nROW("Total Sales", [Total Sales])',
        )

    if ("gross margin" in q or "margin" in q) and "category" in q:
        return _result(
            question=original_question,
            intent="gross_margin_percent_by_category",
            confidence=0.94,
            matched_terms=["gross margin", "category"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["category"]},
    "Gross Margin %", [Gross Margin %]
)
ORDER BY [Gross Margin %] DESC
""",
        )

    if ("average order value" in q or "aov" in q) and ("region" in q or "store" in q):
        group_col = cols["region"] if "region" in q else cols["store"]
        return _result(
            question=original_question,
            intent="average_order_value_by_region_or_store",
            confidence=0.92,
            matched_terms=["average order value", "region/store"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {group_col},
    "Avg Order Value", [Avg Order Value]
)
ORDER BY [Avg Order Value] DESC
""",
        )

    if "average sales per customer" in q or "sales per customer" in q:
        return _result(
            question=original_question,
            intent="average_sales_per_customer",
            confidence=0.88,
            matched_terms=["sales per customer"],
            dax="""
EVALUATE
ROW(
    "Average Sales per Customer", DIVIDE([Total Sales], [Customer Count])
)
""",
        )

    if "customer" in q and ("count" in q or "number" in q or "distinct" in q):
        return _result(
            question=original_question,
            intent="customer_count",
            confidence=0.95,
            matched_terms=["customer", "count"],
            dax='EVALUATE\nROW("Customer Count", [Customer Count])',
        )

    if "top" in q and "customer" in q:
        return _result(
            question=original_question,
            intent="top_customers_by_sales",
            confidence=0.94,
            matched_terms=["top", "customers", "sales"],
            dax=f"""
EVALUATE
TOPN(
    {n},
    SUMMARIZECOLUMNS(
        {cols["customer"]},
        "Total Sales", [Total Sales]
    ),
    [Total Sales], DESC
)
ORDER BY [Total Sales] DESC
""",
        )

    if "bottom" in q and "product" in q:
        return _result(
            question=original_question,
            intent="bottom_products_by_sales",
            confidence=0.94,
            matched_terms=["bottom", "products", "sales"],
            dax=f"""
EVALUATE
TOPN(
    {n},
    SUMMARIZECOLUMNS(
        {cols["product"]},
        "Total Sales", [Total Sales]
    ),
    [Total Sales], ASC
)
ORDER BY [Total Sales] ASC
""",
        )

    if "top" in q and "product" in q and "quantity" in q:
        return _result(
            question=original_question,
            intent="top_products_by_quantity",
            confidence=0.94,
            matched_terms=["top", "products", "quantity"],
            dax=f"""
EVALUATE
TOPN(
    {n},
    SUMMARIZECOLUMNS(
        {cols["product"]},
        "Total Quantity", [Total Quantity]
    ),
    [Total Quantity], DESC
)
ORDER BY [Total Quantity] DESC
""",
        )

    if "highest" in q and "month" in q:
        return _result(
            question=original_question,
            intent="highest_sales_month",
            confidence=0.9,
            matched_terms=["highest", "month", "sales"],
            dax=f"""
EVALUATE
TOPN(
    1,
    SUMMARIZECOLUMNS(
        {cols["year"]},
        {cols["month_number"]},
        {cols["month_name"]},
        "Total Sales", [Total Sales]
    ),
    [Total Sales], DESC
)
ORDER BY [Total Sales] DESC
""",
        )

    if "ytd" in q or "year to date" in q:
        return _result(
            question=original_question,
            intent="sales_ytd",
            confidence=0.9,
            matched_terms=["ytd"],
            dax='EVALUATE\nROW("Sales YTD", [Sales YTD])',
        )

    if ("monthly" in q or "month" in q) and ("trend" in q or "sales" in q):
        return _result(
            question=original_question,
            intent="monthly_sales_trend",
            confidence=0.9,
            matched_terms=["monthly", "sales"],
            dax=f"""
EVALUATE
FILTER(
    SUMMARIZECOLUMNS(
        {cols["year"]},
        {cols["month_number"]},
        {cols["month_name"]},
        "Total Sales", [Total Sales]
    ),
    {cols["year"]} = {year}
)
ORDER BY {cols["month_number"]}
""",
        )

    if "quarter" in q or "quarterly" in q:
        return _result(
            question=original_question,
            intent="quarterly_sales",
            confidence=0.9,
            matched_terms=["quarterly", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["year"]},
    {cols["quarter"]},
    "Total Sales", [Total Sales]
)
ORDER BY {cols["year"]}, {cols["quarter"]}
""",
        )

    if "year over year" in q or "yoy" in q:
        return _result(
            question=original_question,
            intent="sales_yoy_percent",
            confidence=0.93,
            matched_terms=["year over year"],
            dax='EVALUATE\nROW("Sales YoY %", [Sales YoY %])',
        )

    if "this year vs last year" in q or "vs last year" in q or "last year" in q:
        return _result(
            question=original_question,
            intent="compare_this_year_vs_last_year",
            confidence=0.88,
            matched_terms=["this year", "last year"],
            dax="""
EVALUATE
ROW(
    "Total Sales", [Total Sales],
    "Sales LY", [Sales LY],
    "Sales YoY %", [Sales YoY %]
)
""",
        )


    if "contribution" in q and "category" in q:
        return _result(
            question=original_question,
            intent="sales_contribution_by_category",
            confidence=0.86,
            matched_terms=["contribution", "category"],
            dax=f"""
EVALUATE
ADDCOLUMNS(
    SUMMARIZECOLUMNS(
        {cols["category"]},
        "Total Sales", [Total Sales]
    ),
    "Sales Contribution %", DIVIDE([Total Sales], CALCULATE([Total Sales], ALL({cols["category"]})))
)
ORDER BY [Total Sales] DESC
""",
        )

    if "category" in q and "region" in q:
        return _result(
            question=original_question,
            intent="sales_by_category_and_region",
            confidence=0.9,
            matched_terms=["category", "region"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["category"]},
    {cols["region"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "category" in q:
        return _result(
            question=original_question,
            intent="sales_by_category",
            confidence=0.95,
            matched_terms=["category", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["category"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "region" in q:
        return _result(
            question=original_question,
            intent="sales_by_region",
            confidence=0.9,
            matched_terms=["region", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["region"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "store" in q:
        return _result(
            question=original_question,
            intent="sales_by_store",
            confidence=0.9,
            matched_terms=["store", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["store"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "gross margin" in q or "profit" in q:
        return _result(
            question=original_question,
            intent="gross_margin",
            confidence=0.85,
            matched_terms=["gross margin/profit"],
            dax='EVALUATE\nROW("Gross Margin", [Gross Margin])',
        )

    if "quantity" in q:
        return _result(
            question=original_question,
            intent="total_quantity",
            confidence=0.85,
            matched_terms=["quantity"],
            dax='EVALUATE\nROW("Total Quantity", [Total Quantity])',
        )

    if "sales" in q or "revenue" in q:
        return _result(
            question=original_question,
            intent="total_sales",
            confidence=0.9,
            matched_terms=["sales/revenue"],
            dax='EVALUATE\nROW("Total Sales", [Total Sales])',
        )

    return _result(
        question=original_question,
        intent="fallback_total_sales",
        confidence=0.35,
        matched_terms=[],
        warnings=["No precise deterministic intent matched. Returned a safe default total sales query."],
        dax='EVALUATE\nROW("Total Sales", [Total Sales])',
    )

