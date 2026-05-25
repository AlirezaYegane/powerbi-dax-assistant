from __future__ import annotations

from unittest.mock import patch

from app.services.generator import generate_dax


EXPECTED_INTENTS = {
    "Total sales overall": "total_sales",
    "Total sales by product category": "sales_by_category",
    "Top 10 customers by sales": "top_customers_by_sales",
    "Sales by region": "sales_by_region",
    "Monthly sales trend for 2023": "monthly_sales_trend",
    "Year-over-year sales growth": "sales_yoy_percent",
    "Gross margin % by category": "gross_margin_percent_by_category",
    "Average order value by region": "average_order_value_by_region_or_store",
    "Number of distinct customers": "customer_count",
    "Top 5 products by quantity sold": "top_products_by_quantity",
    "Sales YTD as of last month": "sales_ytd",
    "Which category has the highest margin %?": "gross_margin_percent_by_category",
    "Sales by store": "sales_by_store",
    "Quarterly sales for the last two years": "quarterly_sales",
    "Compare this year vs last year total sales": "compare_this_year_vs_last_year",
    "Bottom 10 products by sales": "bottom_products_by_sales",
    "Sales contribution % by category": "sales_contribution_by_category",
    "Average sales per customer": "average_sales_per_customer",
    "Sales by category and region": "sales_by_category_and_region",
    "Highest sales month in 2023": "highest_sales_month",
}


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_demo_questions_map_to_expected_intents() -> None:
    for question, expected_intent in EXPECTED_INTENTS.items():
        result = generate_dax(question)

        assert result["intent"] == expected_intent, (
            f"{question!r} mapped to {result['intent']!r}, "
            f"expected {expected_intent!r}"
        )
