from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


PRODUCT_CATEGORIES = {
    "Computers": ["Laptops", "Desktops", "Monitors", "Accessories"],
    "Cameras": ["Digital Cameras", "Camcorders", "Lenses", "Camera Accessories"],
    "Audio": ["Headphones", "Speakers", "Microphones", "Home Audio"],
    "TV and Video": ["Televisions", "Projectors", "Streaming Devices", "Cables"],
    "Phones": ["Smartphones", "Phone Accessories", "Tablets", "Wearables"],
    "Home Appliances": ["Kitchen", "Laundry", "Vacuum", "Climate"],
}

REGIONS = {
    "Australia": {
        "NSW": ["Sydney", "Newcastle", "Wollongong"],
        "VIC": ["Melbourne", "Geelong"],
        "QLD": ["Brisbane", "Gold Coast"],
        "WA": ["Perth"],
        "SA": ["Adelaide"],
    },
    "New Zealand": {
        "Auckland": ["Auckland"],
        "Wellington": ["Wellington"],
        "Canterbury": ["Christchurch"],
    },
}


def build_date_dimension(start: str, end: str) -> pd.DataFrame:
    dates = pd.date_range(start=start, end=end, freq="D")
    df = pd.DataFrame({"Date": dates})
    df["DateKey"] = df["Date"].dt.strftime("%Y%m%d").astype(int)
    df["Year"] = df["Date"].dt.year
    df["Quarter"] = "Q" + df["Date"].dt.quarter.astype(str)
    df["MonthNumber"] = df["Date"].dt.month
    df["MonthName"] = df["Date"].dt.month_name()
    df["YearMonth"] = df["Date"].dt.strftime("%Y-%m")
    df["DayOfWeek"] = df["Date"].dt.day_name()
    df["IsWeekend"] = df["Date"].dt.dayofweek >= 5
    return df[
        [
            "DateKey",
            "Date",
            "Year",
            "Quarter",
            "MonthNumber",
            "MonthName",
            "YearMonth",
            "DayOfWeek",
            "IsWeekend",
        ]
    ]


def build_product_dimension(rng: np.random.Generator, n_products: int) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    brands = ["Contoso", "Fabrikam", "Northwind", "AdventureWorks", "Litware", "Proseware"]

    product_key = 1
    while product_key <= n_products:
        for category, subcategories in PRODUCT_CATEGORIES.items():
            for subcategory in subcategories:
                if product_key > n_products:
                    break

                base_price = float(rng.uniform(25, 2500))
                margin_factor = float(rng.uniform(0.55, 0.82))
                standard_cost = round(base_price * margin_factor, 2)
                unit_price = round(base_price, 2)

                rows.append(
                    {
                        "ProductKey": product_key,
                        "ProductName": f"{rng.choice(brands)} {subcategory} {product_key:04d}",
                        "Category": category,
                        "Subcategory": subcategory,
                        "Brand": rng.choice(brands),
                        "StandardCost": standard_cost,
                        "UnitPrice": unit_price,
                    }
                )
                product_key += 1

    return pd.DataFrame(rows)


def build_store_dimension(rng: np.random.Generator, n_stores: int) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    store_types = ["Online", "Retail", "Outlet", "Flagship"]

    locations: list[tuple[str, str, str]] = []
    for country, states in REGIONS.items():
        for state, cities in states.items():
            for city in cities:
                locations.append((country, state, city))

    for store_key in range(1, n_stores + 1):
        country, state, city = locations[int(rng.integers(0, len(locations)))]
        region = "ANZ"
        rows.append(
            {
                "StoreKey": store_key,
                "StoreName": f"{city} Store {store_key:03d}",
                "StoreType": rng.choice(store_types, p=[0.25, 0.50, 0.15, 0.10]),
                "Country": country,
                "State": state,
                "City": city,
                "Region": region,
            }
        )

    return pd.DataFrame(rows)


def build_customer_dimension(rng: np.random.Generator, n_customers: int) -> pd.DataFrame:
    first_names = [
        "Alex",
        "Jamie",
        "Taylor",
        "Jordan",
        "Morgan",
        "Casey",
        "Riley",
        "Avery",
        "Sam",
        "Chris",
        "Dana",
        "Robin",
    ]
    last_names = [
        "Smith",
        "Brown",
        "Wilson",
        "Taylor",
        "Martin",
        "Lee",
        "Walker",
        "Hall",
        "Young",
        "King",
        "Wright",
        "Scott",
    ]
    segments = ["Consumer", "Small Business", "Corporate", "Education"]
    age_groups = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]

    locations: list[tuple[str, str, str]] = []
    for country, states in REGIONS.items():
        for state, cities in states.items():
            for city in cities:
                locations.append((country, state, city))

    rows: list[dict[str, object]] = []
    for customer_key in range(1, n_customers + 1):
        country, state, city = locations[int(rng.integers(0, len(locations)))]
        rows.append(
            {
                "CustomerKey": customer_key,
                "CustomerName": f"{rng.choice(first_names)} {rng.choice(last_names)} {customer_key:05d}",
                "Gender": rng.choice(["Female", "Male", "Other"], p=[0.49, 0.49, 0.02]),
                "AgeGroup": rng.choice(age_groups, p=[0.10, 0.24, 0.23, 0.20, 0.15, 0.08]),
                "Segment": rng.choice(segments, p=[0.60, 0.18, 0.17, 0.05]),
                "Country": country,
                "State": state,
                "City": city,
            }
        )

    return pd.DataFrame(rows)


def build_sales_fact(
    rng: np.random.Generator,
    dates: pd.DataFrame,
    products: pd.DataFrame,
    customers: pd.DataFrame,
    stores: pd.DataFrame,
    n_rows: int,
) -> pd.DataFrame:
    date_sample = dates.sample(n=n_rows, replace=True, random_state=42).reset_index(drop=True)
    product_keys = rng.choice(products["ProductKey"].to_numpy(), size=n_rows, replace=True)
    customer_keys = rng.choice(customers["CustomerKey"].to_numpy(), size=n_rows, replace=True)
    store_keys = rng.choice(stores["StoreKey"].to_numpy(), size=n_rows, replace=True)

    product_lookup = products.set_index("ProductKey")[["UnitPrice", "StandardCost"]]
    selected_products = product_lookup.loc[product_keys].reset_index(drop=True)

    quantity = rng.choice([1, 2, 3, 4, 5, 6, 8, 10], size=n_rows, p=[0.36, 0.25, 0.15, 0.09, 0.06, 0.04, 0.03, 0.02])
    discount_pct = rng.choice([0.00, 0.05, 0.10, 0.15, 0.20], size=n_rows, p=[0.55, 0.20, 0.14, 0.08, 0.03])

    unit_price = selected_products["UnitPrice"].to_numpy()
    unit_cost = selected_products["StandardCost"].to_numpy()

    sales_amount = np.round(quantity * unit_price * (1 - discount_pct), 2)
    cost_amount = np.round(quantity * unit_cost, 2)
    gross_margin = np.round(sales_amount - cost_amount, 2)

    df = pd.DataFrame(
        {
            "SalesKey": np.arange(1, n_rows + 1),
            "OrderID": [f"SO-{i:07d}" for i in range(1, n_rows + 1)],
            "DateKey": date_sample["DateKey"],
            "OrderDate": date_sample["Date"].dt.strftime("%Y-%m-%d"),
            "ProductKey": product_keys,
            "CustomerKey": customer_keys,
            "StoreKey": store_keys,
            "Quantity": quantity,
            "UnitPrice": np.round(unit_price, 2),
            "UnitCost": np.round(unit_cost, 2),
            "DiscountPct": discount_pct,
            "SalesAmount": sales_amount,
            "CostAmount": cost_amount,
            "GrossMargin": gross_margin,
        }
    )

    return df.sort_values(["OrderDate", "SalesKey"]).reset_index(drop=True)


def write_outputs(out_dir: Path, row_count: int, seed: int) -> dict[str, object]:
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    dates = build_date_dimension("2021-01-01", "2024-12-31")
    products = build_product_dimension(rng, n_products=420)
    customers = build_customer_dimension(rng, n_customers=18000)
    stores = build_store_dimension(rng, n_stores=75)
    sales = build_sales_fact(rng, dates, products, customers, stores, n_rows=row_count)

    files = {
        "Date": out_dir / "Date.csv",
        "Product": out_dir / "Product.csv",
        "Customer": out_dir / "Customer.csv",
        "Store": out_dir / "Store.csv",
        "Sales": out_dir / "Sales.csv",
    }

    dates.to_csv(files["Date"], index=False)
    products.to_csv(files["Product"], index=False)
    customers.to_csv(files["Customer"], index=False)
    stores.to_csv(files["Store"], index=False)
    sales.to_csv(files["Sales"], index=False)

    summary = {
        "status": "complete",
        "seed": seed,
        "tables": {
            "Date": len(dates),
            "Product": len(products),
            "Customer": len(customers),
            "Store": len(stores),
            "Sales": len(sales),
        },
        "date_range": {
            "min": str(sales["OrderDate"].min()),
            "max": str(sales["OrderDate"].max()),
        },
        "total_sales": round(float(sales["SalesAmount"].sum()), 2),
        "total_cost": round(float(sales["CostAmount"].sum()), 2),
        "gross_margin": round(float(sales["GrossMargin"].sum()), 2),
        "files": {name: str(path) for name, path in files.items()},
    }

    (out_dir / "phase1_dataset_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Phase 1 Contoso-style sales dataset.")
    parser.add_argument("--out-dir", default="data/processed")
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    summary = write_outputs(Path(args.out_dir), args.rows, args.seed)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
