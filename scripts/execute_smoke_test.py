import json
import os
import sys
from typing import Any

import msal
import requests
from dotenv import load_dotenv


POWER_BI_SCOPE = ["https://analysis.windows.net/powerbi/api/.default"]
POWER_BI_API = "https://api.powerbi.com/v1.0/myorg"


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        print(f"ERROR: Missing environment variable: {name}")
        sys.exit(1)
    return value


def acquire_token() -> str:
    tenant_id = require_env("PBI_TENANT_ID")
    client_id = require_env("PBI_CLIENT_ID")
    client_secret = require_env("PBI_CLIENT_SECRET")

    authority = f"https://login.microsoftonline.com/{tenant_id}"

    app = msal.ConfidentialClientApplication(
        client_id=client_id,
        authority=authority,
        client_credential=client_secret,
    )

    result = app.acquire_token_for_client(scopes=POWER_BI_SCOPE)

    if "access_token" not in result:
        print("ERROR: Token acquisition failed.")
        print(json.dumps(result, indent=2))
        sys.exit(1)

    return result["access_token"]


def execute_dax(token: str, workspace_id: str, dataset_id: str, dax: str) -> dict[str, Any]:
    url = f"{POWER_BI_API}/groups/{workspace_id}/datasets/{dataset_id}/executeQueries"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    payload = {
        "queries": [
            {
                "query": dax,
            }
        ],
        "serializerSettings": {
            "includeNulls": True,
        },
    }

    response = requests.post(url, headers=headers, json=payload, timeout=60)

    print(f"POST {url}")
    print(f"HTTP {response.status_code}")

    try:
        body = response.json()
    except Exception:
        body = {"raw_text": response.text}

    if response.status_code != 200:
        print("ERROR: ExecuteQueries failed.")
        print(json.dumps(body, indent=2))
        sys.exit(1)

    return body


def extract_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    results = result.get("results", [])
    if not results:
        raise ValueError("No results returned.")

    first_result = results[0]
    if "error" in first_result:
        raise ValueError(f"Query returned error: {first_result['error']}")

    tables = first_result.get("tables", [])
    if not tables:
        raise ValueError("No tables returned.")

    first_table = tables[0]
    if "error" in first_table:
        raise ValueError(f"Table returned error: {first_table['error']}")

    return first_table.get("rows", [])


def main() -> None:
    load_dotenv()

    workspace_id = require_env("PBI_WORKSPACE_ID")
    dataset_id = require_env("PBI_DATASET_ID")
    token = acquire_token()

    dax = 'EVALUATE\nROW("Test", 1)'

    print("Running DAX smoke query:")
    print(dax)
    print()

    result = execute_dax(
        token=token,
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        dax=dax,
    )

    rows = extract_rows(result)

    print()
    print("Returned rows:")
    print(json.dumps(rows, indent=2))

    if not rows:
        print("ERROR: Smoke test failed. No rows returned.")
        sys.exit(1)

    first_row = rows[0]
    returned_value = first_row.get("[Test]", first_row.get("Test"))

    if returned_value != 1:
        print("ERROR: Smoke test failed. Expected Test=1.")
        print(f"Returned row: {first_row}")
        sys.exit(1)

    print()
    print("SUCCESS: Phase 0 execute smoke test passed.")


if __name__ == "__main__":
    main()
