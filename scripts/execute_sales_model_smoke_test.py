from __future__ import annotations

import json
import os
from typing import Any

import msal
import requests
from dotenv import load_dotenv


def get_env(*names: str) -> str:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    raise RuntimeError(f"Missing required environment variable. Tried: {', '.join(names)}")


def get_access_token() -> str:
    tenant_id = get_env("PBI_TENANT_ID", "POWERBI_TENANT_ID", "AZURE_TENANT_ID", "TENANT_ID")
    client_id = get_env("PBI_CLIENT_ID", "POWERBI_CLIENT_ID", "AZURE_CLIENT_ID", "CLIENT_ID")
    client_secret = get_env("PBI_CLIENT_SECRET", "POWERBI_CLIENT_SECRET", "AZURE_CLIENT_SECRET", "CLIENT_SECRET")

    authority = f"https://login.microsoftonline.com/{tenant_id}"
    scope = ["https://analysis.windows.net/powerbi/api/.default"]

    app = msal.ConfidentialClientApplication(
        client_id=client_id,
        client_credential=client_secret,
        authority=authority,
    )

    result = app.acquire_token_for_client(scopes=scope)

    if "access_token" not in result:
        raise RuntimeError(
            "Failed to acquire access token:\n"
            + json.dumps(result, indent=2)
        )

    return result["access_token"]


def execute_dax(query: str) -> dict[str, Any]:
    workspace_id = get_env("PBI_WORKSPACE_ID", "POWERBI_WORKSPACE_ID", "POWERBI_GROUP_ID", "GROUP_ID")
    dataset_id = get_env("PBI_DATASET_ID", "POWERBI_DATASET_ID", "DATASET_ID")

    url = (
        "https://api.powerbi.com/v1.0/myorg/groups/"
        f"{workspace_id}/datasets/{dataset_id}/executeQueries"
    )

    token = get_access_token()

    payload = {
        "queries": [
            {
                "query": query,
            }
        ],
        "serializerSettings": {
            "includeNulls": True,
        },
    }

    print("Running DAX query:")
    print(query)
    print()
    print(f"POST {url}")

    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )

    print(f"HTTP {response.status_code}")
    print()

    try:
        body = response.json()
    except ValueError:
        body = {"raw_text": response.text}

    if response.status_code != 200:
        print(json.dumps(body, indent=2))
        raise SystemExit("FAILED: Power BI ExecuteQueries returned a non-200 response.")

    return body


def print_rows(result: dict[str, Any]) -> None:
    tables = result["results"][0]["tables"]
    rows = tables[0].get("rows", [])
    print("Returned rows:")
    print(json.dumps(rows, indent=2, ensure_ascii=False))


def main() -> None:
    load_dotenv()

    total_sales_query = """
EVALUATE
ROW("Total Sales", [Total Sales])
""".strip()

    category_query = """
EVALUATE
SUMMARIZECOLUMNS(
    'Product'[Category],
    "Total Sales", [Total Sales],
    "Gross Margin %", [Gross Margin %]
)
""".strip()

    print("=" * 80)
    print("PHASE 1 SMOKE TEST 1: Total Sales")
    print("=" * 80)
    result_1 = execute_dax(total_sales_query)
    print_rows(result_1)

    print()
    print("=" * 80)
    print("PHASE 1 SMOKE TEST 2: Sales by Product Category")
    print("=" * 80)
    result_2 = execute_dax(category_query)
    print_rows(result_2)

    print()
    print("SUCCESS: Phase 1 sales semantic model smoke test passed.")


if __name__ == "__main__":
    main()
