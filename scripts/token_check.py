import base64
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


def decode_jwt_payload(token: str) -> dict[str, Any]:
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload.encode("utf-8")))
    except Exception:
        return {}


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

    token = result["access_token"]
    claims = decode_jwt_payload(token)

    print("SUCCESS: Token acquired.")
    print(f"token_type: {result.get('token_type')}")
    print(f"expires_in: {result.get('expires_in')} seconds")
    print(f"aud: {claims.get('aud')}")
    print(f"appid: {claims.get('appid') or claims.get('azp')}")
    print("Token value is intentionally not printed.")

    return token


def probe_workspace(token: str) -> None:
    workspace_id = require_env("PBI_WORKSPACE_ID")
    dataset_id = require_env("PBI_DATASET_ID")

    url = f"{POWER_BI_API}/groups/{workspace_id}/datasets"
    headers = {"Authorization": f"Bearer {token}"}

    response = requests.get(url, headers=headers, timeout=30)

    print()
    print(f"GET {url}")
    print(f"HTTP {response.status_code}")

    if response.status_code != 200:
        print("ERROR: Power BI workspace/dataset probe failed.")
        print(response.text)
        sys.exit(1)

    datasets = response.json().get("value", [])
    print(f"SUCCESS: Workspace reachable. Datasets found: {len(datasets)}")

    found_target = False
    for dataset in datasets:
        name = dataset.get("name")
        did = dataset.get("id")
        print(f"- {name} | id={did}")
        if did == dataset_id:
            found_target = True

    if not found_target:
        print()
        print("WARNING: PBI_DATASET_ID was not found in this workspace dataset list.")
        print("Check if PBI_DATASET_ID is the Semantic model ID, not the Report ID.")
        sys.exit(1)

    print()
    print("SUCCESS: Phase 0 token check passed.")


def main() -> None:
    load_dotenv()
    token = acquire_token()
    probe_workspace(token)


if __name__ == "__main__":
    main()
