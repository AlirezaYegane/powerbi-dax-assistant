from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "deployment/azure_app_settings.backend.example.json",
    "deployment/azure_app_settings.ui.example.json",
    "deployment/key_vault_secret_contract.json",
    "docs/azure_setup.md",
]


REQUIRED_BACKEND_SETTINGS = {
    "POWERBI_TENANT_ID",
    "POWERBI_CLIENT_ID",
    "POWERBI_CLIENT_SECRET",
    "POWERBI_GROUP_ID",
    "POWERBI_DATASET_ID",
    "POWERBI_AUTHORITY_URL",
    "POWERBI_SCOPE",
    "WEBSITES_PORT",
}


REQUIRED_UI_SETTINGS = {
    "DAX_ASSISTANT_API_URL",
    "POWERBI_REPORT_URL",
    "WEBSITES_PORT",
}


REQUIRED_SECRET_NAMES = {
    "powerbi-tenant-id",
    "powerbi-client-id",
    "powerbi-client-secret",
    "powerbi-group-id",
    "powerbi-dataset-id",
}


def load_json(path: str) -> dict[str, Any]:
    return json.loads((PROJECT_ROOT / path).read_text(encoding="utf-8"))


def check_file_exists(path: str) -> dict[str, Any]:
    full_path = PROJECT_ROOT / path
    return {
        "name": f"exists:{path}",
        "passed": full_path.exists(),
        "details": str(full_path),
    }


def check_backend_settings() -> dict[str, Any]:
    data = load_json("deployment/azure_app_settings.backend.example.json")
    settings = set(data.get("settings", {}).keys())
    missing = sorted(REQUIRED_BACKEND_SETTINGS - settings)

    return {
        "name": "backend_app_settings_contract",
        "passed": not missing,
        "details": {"missing": missing},
    }


def check_ui_settings() -> dict[str, Any]:
    data = load_json("deployment/azure_app_settings.ui.example.json")
    settings = set(data.get("settings", {}).keys())
    missing = sorted(REQUIRED_UI_SETTINGS - settings)

    return {
        "name": "ui_app_settings_contract",
        "passed": not missing,
        "details": {"missing": missing},
    }


def check_key_vault_contract() -> dict[str, Any]:
    data = load_json("deployment/key_vault_secret_contract.json")
    secrets = data.get("secrets", [])
    names = {secret.get("name") for secret in secrets}
    missing = sorted(REQUIRED_SECRET_NAMES - names)

    return {
        "name": "key_vault_secret_contract",
        "passed": not missing,
        "details": {"missing": missing, "secret_count": len(secrets)},
    }


def check_key_vault_references() -> dict[str, Any]:
    data = load_json("deployment/azure_app_settings.backend.example.json")
    settings = data.get("settings", {})

    secret_settings = [
        "POWERBI_TENANT_ID",
        "POWERBI_CLIENT_ID",
        "POWERBI_CLIENT_SECRET",
        "POWERBI_GROUP_ID",
        "POWERBI_DATASET_ID",
    ]

    invalid = [
        key
        for key in secret_settings
        if not str(settings.get(key, "")).startswith("@Microsoft.KeyVault(")
    ]

    return {
        "name": "backend_uses_key_vault_references",
        "passed": not invalid,
        "details": {"invalid": invalid},
    }


def check_no_raw_secret_values() -> dict[str, Any]:
    files = [
        "deployment/azure_app_settings.backend.example.json",
        "deployment/azure_app_settings.ui.example.json",
        "deployment/key_vault_secret_contract.json",
        "docs/azure_setup.md",
    ]

    risky_patterns = [
        r"client_secret\s*[:=]\s*['\"][A-Za-z0-9_\-\.]{12,}['\"]",
        r"POWERBI_CLIENT_SECRET['\"]?\s*[:=]\s*['\"](?!@Microsoft\.KeyVault)[^'\"]{8,}['\"]",
    ]

    findings: list[str] = []

    for file_path in files:
        text = (PROJECT_ROOT / file_path).read_text(encoding="utf-8")
        for pattern in risky_patterns:
            if re.search(pattern, text, flags=re.IGNORECASE):
                findings.append(f"{file_path}:{pattern}")

    return {
        "name": "no_raw_secret_values",
        "passed": not findings,
        "details": findings,
    }


def check_docs_mentions_required_topics() -> dict[str, Any]:
    text = (PROJECT_ROOT / "docs" / "azure_setup.md").read_text(encoding="utf-8")

    required_terms = [
        "Azure Key Vault",
        "WEBSITES_PORT",
        "DAX_ASSISTANT_API_URL",
        "Power BI REST API",
        "managed identity",
    ]

    missing = [term for term in required_terms if term not in text]

    return {
        "name": "azure_docs_required_topics",
        "passed": not missing,
        "details": {"missing": missing},
    }


def main() -> int:
    checks: list[dict[str, Any]] = []

    for file_path in REQUIRED_FILES:
        checks.append(check_file_exists(file_path))

    checks.extend(
        [
            check_backend_settings(),
            check_ui_settings(),
            check_key_vault_contract(),
            check_key_vault_references(),
            check_no_raw_secret_values(),
            check_docs_mentions_required_topics(),
        ]
    )

    failed = [check for check in checks if not check["passed"]]

    report = {
        "phase": "7.3",
        "status": "passed" if not failed else "failed",
        "passed_count": len(checks) - len(failed),
        "total_checks": len(checks),
        "failed_checks": failed,
        "checks": checks,
    }

    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
