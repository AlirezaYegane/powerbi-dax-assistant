from __future__ import annotations

import json

from app.services.executor import PowerBIExecutor


def main() -> None:
    executor = PowerBIExecutor()

    queries = {
        "total_sales": 'EVALUATE ROW("Total Sales", [Total Sales])',
        "sales_by_category": """
EVALUATE
SUMMARIZECOLUMNS(
    'Product'[Category],
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""".strip(),
    }

    for name, dax in queries.items():
        print("=" * 80)
        print(f"PHASE 5.1 EXECUTOR SMOKE: {name}")
        print("=" * 80)
        print(dax)
        print()

        result = executor.execute_dax(dax)
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
