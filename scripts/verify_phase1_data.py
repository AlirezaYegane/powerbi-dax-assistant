from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


PROCESSED_DIR = Path("data/processed")


def assert_no_missing_file(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")


def main() -> None:
    required_files = {
        "Sales": PROCESSED_DIR / "Sales.csv",
        "Date": PROCESSED_DIR / "Date.csv",
        "Product": PROCESSED_DIR / "Product.csv",
        "Customer": PROCESSED_DIR / "Customer.csv",
        "Store": PROCESSED_DIR / "Store.csv",
    }

    for path in required_files.values():
        assert_no_missing_file(path)

    sales = pd.read_csv(required_files["Sales"])
    date = pd.read_csv(required_files["Date"])
    product = pd.read_csv(required_files["Product"])
    customer = pd.read_csv(required_files["Customer"])
    store = pd.read_csv(required_files["Store"])

    checks: dict[str, object] = {}

    checks["sales_rows"] = len(sales)
    checks["date_rows"] = len(date)
    checks["product_rows"] = len(product)
    checks["customer_rows"] = len(customer)
    checks["store_rows"] = len(store)

    assert len(sales) == 100_000, f"Expected 100,000 sales rows, got {len(sales)}"
    assert sales["SalesKey"].is_unique, "SalesKey must be unique"
    assert sales["OrderID"].is_unique, "OrderID must be unique"

    assert date["DateKey"].is_unique, "Date.DateKey must be unique"
    assert product["ProductKey"].is_unique, "Product.ProductKey must be unique"
    assert customer["CustomerKey"].is_unique, "Customer.CustomerKey must be unique"
    assert store["StoreKey"].is_unique, "Store.StoreKey must be unique"

    assert set(sales["DateKey"]).issubset(set(date["DateKey"])), "Sales.DateKey has missing Date keys"
    assert set(sales["ProductKey"]).issubset(set(product["ProductKey"])), "Sales.ProductKey has missing Product keys"
    assert set(sales["CustomerKey"]).issubset(set(customer["CustomerKey"])), "Sales.CustomerKey has missing Customer keys"
    assert set(sales["StoreKey"]).issubset(set(store["StoreKey"])), "Sales.StoreKey has missing Store keys"

    money_columns = ["SalesAmount", "CostAmount", "GrossMargin"]
    for col in money_columns:
        assert sales[col].notna().all(), f"{col} has null values"

    assert (sales["SalesAmount"] >= 0).all(), "SalesAmount cannot be negative"
    assert (sales["CostAmount"] >= 0).all(), "CostAmount cannot be negative"

    checks["total_sales"] = round(float(sales["SalesAmount"].sum()), 2)
    checks["total_cost"] = round(float(sales["CostAmount"].sum()), 2)
    checks["gross_margin"] = round(float(sales["GrossMargin"].sum()), 2)
    checks["min_order_date"] = str(sales["OrderDate"].min())
    checks["max_order_date"] = str(sales["OrderDate"].max())
    checks["categories"] = sorted(product["Category"].unique().tolist())
    checks["regions"] = sorted(store["Region"].unique().tolist())
    checks["status"] = "passed"

    out_path = PROCESSED_DIR / "phase1_data_quality_report.json"
    out_path.write_text(json.dumps(checks, indent=2), encoding="utf-8")

    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
