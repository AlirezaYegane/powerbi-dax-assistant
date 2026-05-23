from __future__ import annotations

from typing import Any


def _format_value(value: Any) -> str:
    if isinstance(value, float):
        if abs(value) >= 1000:
            return f"{value:,.2f}"
        return f"{value:.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def _first_numeric_column(row: dict[str, Any]) -> str | None:
    for key, value in row.items():
        if isinstance(value, int | float):
            return key
    return None


def _first_text_column(row: dict[str, Any], exclude: str | None = None) -> str | None:
    for key, value in row.items():
        if key != exclude and isinstance(value, str):
            return key
    return None


def explain_result(question: str, dax: str, result: dict[str, Any]) -> str:
    rows = result.get("rows", [])
    columns = result.get("columns", [])

    if not rows:
        return "The query executed successfully, but it returned no rows."

    first_row = rows[0]

    if len(rows) == 1 and len(first_row) == 1:
        key, value = next(iter(first_row.items()))
        return f"The result for {key} is {_format_value(value)}."

    numeric_col = _first_numeric_column(first_row)
    text_col = _first_text_column(first_row, exclude=numeric_col)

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
