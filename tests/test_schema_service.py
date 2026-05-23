from __future__ import annotations

from app.services.schema_service import (
    build_allow_list,
    get_measure_names,
    load_model_card,
    reference_exists,
    summarize_schema,
)


def test_model_card_loads() -> None:
    card = load_model_card()
    summary = summarize_schema(card)

    assert summary["table_count"] >= 3
    assert summary["column_count"] > 0
    assert summary["measure_count"] >= 2


def test_phase1_core_schema_contract_exists() -> None:
    card = load_model_card()

    assert "Sales" in card["tables"]
    assert "Product" in card["tables"]
    assert "Date" in card["tables"]

    product_columns = {column["name"] for column in card["tables"]["Product"]["columns"]}
    assert "Category" in product_columns

    measures = set(get_measure_names(card))
    assert "Total Sales" in measures
    assert "Gross Margin %" in measures


def test_allow_list_contains_dax_references() -> None:
    card = load_model_card()
    allow_list = build_allow_list(card)

    assert "Sales" in allow_list["tables"]
    assert "'Product'[Category]" in allow_list["columns"]
    assert "[Total Sales]" in allow_list["measures"]
    assert "[Gross Margin %]" in allow_list["measures"]


def test_reference_exists_helper() -> None:
    card = load_model_card()

    assert reference_exists(card, "Sales")
    assert reference_exists(card, "'Product'[Category]")
    assert reference_exists(card, "[Total Sales]")
    assert not reference_exists(card, "'Product'[FakeColumn]")
    assert not reference_exists(card, "[Fake Measure]")
