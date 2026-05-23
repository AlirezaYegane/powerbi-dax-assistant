from __future__ import annotations

from app.services.validator import validate_dax


def test_valid_row_query_passes() -> None:
    result = validate_dax('EVALUATE ROW("Total Sales", [Total Sales])')

    assert result.status == "passed"
    assert "[Total Sales]" in result.references["measures"]


def test_valid_summarizecolumns_query_passes() -> None:
    result = validate_dax(
        """
        EVALUATE
        SUMMARIZECOLUMNS(
            'Product'[Category],
            "Total Sales", [Total Sales]
        )
        """
    )

    assert result.status == "passed"
    assert "'Product'[Category]" in result.references["columns"]
    assert "[Total Sales]" in result.references["measures"]


def test_fake_column_is_rejected_with_suggestion() -> None:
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
    error_codes = {error.code for error in result.errors}
    assert "UNKNOWN_COLUMN" in error_codes
    assert any(error.suggestion == "'Product'[Category]" for error in result.errors)


def test_fake_measure_is_rejected() -> None:
    result = validate_dax('EVALUATE ROW("Revenue", [Revenue Total])')

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "UNKNOWN_MEASURE" in error_codes


def test_missing_evaluate_is_rejected() -> None:
    result = validate_dax('ROW("Total Sales", [Total Sales])')

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "MISSING_EVALUATE" in error_codes


def test_markdown_wrapped_dax_is_rejected() -> None:
    result = validate_dax(
        """
        ```dax
        EVALUATE ROW("Total Sales", [Total Sales])
        ```
        """
    )

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "MARKDOWN_NOT_ALLOWED" in error_codes


def test_multi_statement_dax_is_rejected() -> None:
    result = validate_dax('EVALUATE ROW("A", 1); EVALUATE ROW("B", 2)')

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "MULTI_STATEMENT_NOT_ALLOWED" in error_codes


def test_define_measure_is_rejected() -> None:
    result = validate_dax(
        """
        DEFINE MEASURE Sales[Test] = 1
        EVALUATE ROW("Test", [Test])
        """
    )

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "MISSING_EVALUATE" in error_codes or "BLOCKED_PATTERN" in error_codes


def test_direct_table_export_is_rejected() -> None:
    result = validate_dax("EVALUATE Sales")

    assert result.status == "failed"
    error_codes = {error.code for error in result.errors}
    assert "UNBOUNDED_TABLE_EXPORT" in error_codes


def test_trailing_semicolon_is_normalized() -> None:
    result = validate_dax('EVALUATE ROW("Total Sales", [Total Sales]);')

    assert result.status == "passed"
    assert not result.normalized_dax.endswith(";")
