from __future__ import annotations

from typing import Any


DIMENSION_NUMERIC_COLUMNS = {
    "year",
    "monthnumber",
    "month number",
    "quarter",
    "quarternumber",
    "day",
    "daynumber",
}


METRIC_HINTS = (
    "sales",
    "margin",
    "quantity",
    "cost",
    "count",
    "value",
    "amount",
    "%",
    "profit",
    "revenue",
)


def _format_value(value: Any) -> str:
    if isinstance(value, float):
        if abs(value) >= 1000:
            return f"{value:,.2f}"
        return f"{value:.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _is_dimension_numeric_column(column_name: str) -> bool:
    normalized = column_name.replace("_", " ").replace("-", " ").lower()
    compact = normalized.replace(" ", "")
    return normalized in DIMENSION_NUMERIC_COLUMNS or compact in DIMENSION_NUMERIC_COLUMNS


def _preferred_numeric_column(row: dict[str, Any]) -> str | None:
    numeric_columns = [key for key, value in row.items() if _is_number(value)]

    if not numeric_columns:
        return None

    preferred = [
        key
        for key in numeric_columns
        if any(hint in key.lower() for hint in METRIC_HINTS)
        and not _is_dimension_numeric_column(key)
    ]
    if preferred:
        return preferred[0]

    non_dimension = [
        key for key in numeric_columns if not _is_dimension_numeric_column(key)
    ]
    if non_dimension:
        return non_dimension[-1]

    return numeric_columns[-1]


def _preferred_text_column(row: dict[str, Any], exclude: str | None = None) -> str | None:
    text_columns = [
        key
        for key, value in row.items()
        if key != exclude and isinstance(value, str)
    ]

    if not text_columns:
        return None

    for preferred_name in ("MonthName", "Category", "ProductName", "CustomerName", "StoreName", "Region"):
        if preferred_name in text_columns:
            return preferred_name

    return text_columns[0]


def explain_result(question: str, dax: str, result: dict[str, Any]) -> str:
    rows = result.get("rows", [])
    columns = result.get("columns", [])

    if not rows:
        return "The query executed successfully, but it returned no rows."

    first_row = rows[0]

    if len(rows) == 1 and len(first_row) == 1:
        key, value = next(iter(first_row.items()))
        return f"The result for {key} is {_format_value(value)}."

    numeric_col = _preferred_numeric_column(first_row)
    text_col = _preferred_text_column(first_row, exclude=numeric_col)

    if numeric_col and text_col:
        label = first_row.get(text_col)
        value = first_row.get(numeric_col)
        return (
            f"{label} has the highest {numeric_col} in the returned result, "
            f"with a value of {_format_value(value)}."
        )

    if columns:
        return (
            f"The query executed successfully and returned {len(rows)} row(s) "
            f"across {len(columns)} column(s)."
        )

    return "The query executed successfully."
