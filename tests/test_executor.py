from __future__ import annotations

from app.services.executor import (
    PowerBIExecutionError,
    clean_powerbi_column_name,
    parse_execute_queries_response,
)


def test_clean_powerbi_column_name_for_measure() -> None:
    assert clean_powerbi_column_name("[Total Sales]") == "Total Sales"


def test_clean_powerbi_column_name_for_table_column() -> None:
    assert clean_powerbi_column_name("Product[Category]") == "Category"


def test_parse_execute_queries_response_cleans_columns() -> None:
    payload = {
        "results": [
            {
                "tables": [
                    {
                        "rows": [
                            {
                                "Product[Category]": "Bikes",
                                "[Total Sales]": 123.45,
                            }
                        ]
                    }
                ]
            }
        ]
    }

    result = parse_execute_queries_response(payload, elapsed_ms=42)

    assert result.columns == ["Category", "Total Sales"]
    assert result.rows == [{"Category": "Bikes", "Total Sales": 123.45}]
    assert result.raw_row_count == 1
    assert result.elapsed_ms == 42


def test_parse_execute_queries_response_rejects_bad_shape() -> None:
    try:
        parse_execute_queries_response({"bad": "shape"})
    except PowerBIExecutionError as exc:
        assert "Unexpected ExecuteQueries response shape" in str(exc)
    else:
        raise AssertionError("Expected PowerBIExecutionError")
