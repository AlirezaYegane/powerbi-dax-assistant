from pathlib import Path

import pandas as pd


PROCESSED_DIR = Path("data/processed")


def test_phase1_processed_files_exist() -> None:
    expected = [
        "Sales.csv",
        "Date.csv",
        "Product.csv",
        "Customer.csv",
        "Store.csv",
    ]

    for filename in expected:
        assert (PROCESSED_DIR / filename).exists(), f"Missing {filename}"


def test_sales_fact_has_expected_row_count_and_keys() -> None:
    sales = pd.read_csv(PROCESSED_DIR / "Sales.csv")

    assert len(sales) == 100_000
    assert sales["SalesKey"].is_unique
    assert sales["OrderID"].is_unique


def test_star_schema_foreign_keys_are_valid() -> None:
    sales = pd.read_csv(PROCESSED_DIR / "Sales.csv")
    date = pd.read_csv(PROCESSED_DIR / "Date.csv")
    product = pd.read_csv(PROCESSED_DIR / "Product.csv")
    customer = pd.read_csv(PROCESSED_DIR / "Customer.csv")
    store = pd.read_csv(PROCESSED_DIR / "Store.csv")

    assert set(sales["DateKey"]).issubset(set(date["DateKey"]))
    assert set(sales["ProductKey"]).issubset(set(product["ProductKey"]))
    assert set(sales["CustomerKey"]).issubset(set(customer["CustomerKey"]))
    assert set(sales["StoreKey"]).issubset(set(store["StoreKey"]))


def test_sales_amounts_are_valid() -> None:
    sales = pd.read_csv(PROCESSED_DIR / "Sales.csv")

    assert sales["SalesAmount"].notna().all()
    assert sales["CostAmount"].notna().all()
    assert sales["GrossMargin"].notna().all()
    assert (sales["SalesAmount"] >= 0).all()
    assert (sales["CostAmount"] >= 0).all()
