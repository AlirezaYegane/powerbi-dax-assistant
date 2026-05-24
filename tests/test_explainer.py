from __future__ import annotations

from app.services.explainer import explain_result


def test_explainer_prefers_total_sales_over_year_for_month_result() -> None:
    result = {
        "columns": ["Year", "MonthNumber", "MonthName", "Total Sales"],
        "rows": [
            {
                "Year": 2021,
                "MonthNumber": 8,
                "MonthName": "August",
                "Total Sales": 7056001.7,
            }
        ],
    }

    explanation = explain_result(
        question="Highest sales month in 2023",
        dax="EVALUATE TOPN(...)",
        result=result,
    )

    assert explanation == (
        "August has the highest Total Sales in the returned result, "
        "with a value of 7,056,001.70."
    )


def test_explainer_keeps_category_margin_explanation() -> None:
    result = {
        "columns": ["Category", "Gross Margin %"],
        "rows": [
            {
                "Category": "Phones",
                "Gross Margin %": 0.2992202886076586,
            }
        ],
    }

    explanation = explain_result(
        question="Which category has the highest margin %?",
        dax="EVALUATE SUMMARIZECOLUMNS(...)",
        result=result,
    )

    assert explanation == (
        "Phones has the highest Gross Margin % in the returned result, "
        "with a value of 0.30."
    )
