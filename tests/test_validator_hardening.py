from __future__ import annotations

from app.services.validator import validate_dax


def test_topn_summarizecolumns_query_passes_without_unbounded_warning() -> None:
    result = validate_dax(
        """
        EVALUATE
        TOPN(
            5,
            SUMMARIZECOLUMNS(
                'Product'[Category],
                "Total Sales", [Total Sales]
            ),
            [Total Sales],
            DESC
        )
        """
    )

    assert result.status == "passed"
    assert result.query_shape == "topn"
    assert "'Product'[Category]" in result.references["columns"]
    assert "[Total Sales]" in result.references["measures"]

    warning_codes = {warning.code for warning in result.warnings}
    assert "POTENTIALLY_UNBOUNDED_GROUPING" not in warning_codes


def test_order_by_with_valid_measure_passes() -> None:
    result = validate_dax(
        """
        EVALUATE
        SUMMARIZECOLUMNS(
            'Product'[Category],
            "Total Sales", [Total Sales]
        )
        ORDER BY [Total Sales] DESC
        """
    )

    assert result.status == "passed"
    assert result.query_shape == "summarizecolumns"
    assert "[Total Sales]" in result.references["measures"]


def test_order_by_with_fake_measure_is_rejected() -> None:
    result = validate_dax(
        """
        EVALUATE
        SUMMARIZECOLUMNS(
            'Product'[Category],
            "Total Sales", [Total Sales]
        )
        ORDER BY [Fake Sales] DESC
        """
    )

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "UNKNOWN_MEASURE" in error_codes


def test_direct_fake_table_export_is_rejected_as_unknown_table() -> None:
    result = validate_dax("EVALUATE FakeSales")

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "UNKNOWN_TABLE" in error_codes


def test_topn_above_configured_limit_is_rejected() -> None:
    result = validate_dax(
        """
        EVALUATE
        TOPN(
            999,
            SUMMARIZECOLUMNS(
                'Product'[Category],
                "Total Sales", [Total Sales]
            ),
            [Total Sales],
            DESC
        )
        """
    )

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "TOPN_LIMIT_EXCEEDED" in error_codes


def test_filter_with_fake_table_is_rejected() -> None:
    result = validate_dax(
        """
        EVALUATE
        FILTER(FakeSales, [Total Sales] > 0)
        """
    )

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "UNKNOWN_TABLE" in error_codes


def test_repair_context_contains_suggestions_for_fake_column() -> None:
    result = validate_dax(
        """
        EVALUATE
        SUMMARIZECOLUMNS(
            'Product'[Categry],
            "Total Sales", [Total Sales]
        )
        """
    )

    assert result.status == "failed"
    assert result.repair_context["can_attempt_repair"] is True
    assert result.repair_context["max_repair_attempts"] == 2
    assert "UNKNOWN_COLUMN" in result.repair_context["error_codes"]

    suggestions = result.repair_context["suggested_replacements"]
    assert any(item["suggestion"] == "'Product'[Category]" for item in suggestions)
