from __future__ import annotations

from app.services.generator import generate_dax


DEMO_QUESTIONS = [
    "Total sales overall",
    "Total sales by product category",
    "Top 10 customers by sales",
    "Sales by region",
    "Monthly sales trend for 2023",
    "Year-over-year sales growth",
    "Gross margin % by category",
    "Average order value by region",
    "Number of distinct customers",
    "Top 5 products by quantity sold",
    "Sales YTD as of last month",
    "Which category has the highest margin %?",
    "Sales by store",
    "Quarterly sales for the last two years",
    "Compare this year vs last year total sales",
    "Bottom 10 products by sales",
    "Sales contribution % by category",
    "Average sales per customer",
    "Sales by category and region",
    "Highest sales month in 2023",
]


def test_generator_returns_single_evaluate_query_for_demo_questions() -> None:
    for question in DEMO_QUESTIONS:
        result = generate_dax(question)
        dax = result["dax"]

        assert result["question"] == question
        assert result["intent"]
        assert isinstance(result["confidence"], float)
        assert dax.startswith("EVALUATE")
        assert "```" not in dax
        assert "DEFINE MEASURE" not in dax.upper()
        assert dax.upper().count("EVALUATE") == 1


def test_generator_maps_revenue_to_total_sales() -> None:
    result = generate_dax("What is our revenue?")
    assert result["intent"] == "total_sales"
    assert "[Total Sales]" in result["dax"]


def test_generator_supports_top_n_customers() -> None:
    result = generate_dax("Top 10 customers by sales")
    dax = result["dax"]

    assert result["intent"] == "top_customers_by_sales"
    assert "TOPN(" in dax
    assert "10" in dax
    assert "[Total Sales]" in dax


def test_generator_supports_category_region_matrix() -> None:
    result = generate_dax("Sales by category and region")
    dax = result["dax"]

    assert result["intent"] == "sales_by_category_and_region"
    assert "'Product'[Category]" in dax
    assert "[Total Sales]" in dax


def test_generator_empty_question_uses_safe_fallback() -> None:
    result = generate_dax("   ")

    assert result["intent"] == "fallback_total_sales"
    assert result["confidence"] < 0.5
    assert result["dax"].startswith("EVALUATE")
