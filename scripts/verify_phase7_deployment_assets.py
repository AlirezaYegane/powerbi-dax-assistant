from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]


REQUIRED_FILES = [
    ".dockerignore",
    "deployment/Dockerfile.backend",
    "deployment/Dockerfile.ui",
    "deployment/docker-compose.yml",
    "deployment/azure_app_service_notes.md",
]


def read(path: str) -> str:
    return (PROJECT_ROOT / path).read_text(encoding="utf-8")


def check_file_exists(path: str) -> dict[str, Any]:
    full_path = PROJECT_ROOT / path
    return {
        "name": f"exists:{path}",
        "passed": full_path.exists(),
        "details": str(full_path),
    }


def check_contains(path: str, patterns: list[str]) -> dict[str, Any]:
    text = read(path)
    missing = [pattern for pattern in patterns if pattern not in text]

    return {
        "name": f"contains:{path}",
        "passed": not missing,
        "details": {"missing": missing},
    }


def check_no_secret_values() -> dict[str, Any]:
    files = [
        "deployment/Dockerfile.backend",
        "deployment/Dockerfile.ui",
        "deployment/docker-compose.yml",
        "deployment/azure_app_service_notes.md",
    ]

    risky_patterns = [
        r"client_secret\s*=\s*['\"][^'\"]+['\"]",
        r"POWERBI_CLIENT_SECRET\s*:\s*['\"][^$][^'\"]+['\"]",
    ]

    findings: list[str] = []
    for path in files:
        text = read(path)
        for pattern in risky_patterns:
            if re.search(pattern, text, flags=re.IGNORECASE):
                findings.append(f"{path}:{pattern}")

    return {
        "name": "no_hardcoded_secrets",
        "passed": not findings,
        "details": findings,
    }


def main() -> int:
    checks: list[dict[str, Any]] = []

    for file_path in REQUIRED_FILES:
        checks.append(check_file_exists(file_path))

    checks.extend(
        [
            check_contains(
                "deployment/Dockerfile.backend",
                [
                    "FROM python:3.11-slim",
                    "uvicorn",
                    "app.main:app",
                    "EXPOSE 8001",
                ],
            ),
            check_contains(
                "deployment/Dockerfile.ui",
                [
                    "FROM python:3.11-slim",
                    "streamlit",
                    "ui/streamlit_app.py",
                    "EXPOSE 8501",
                ],
            ),
            check_contains(
                "deployment/docker-compose.yml",
                [
                    "backend:",
                    "ui:",
                    "8001:8001",
                    "8501:8501",
                    "DAX_ASSISTANT_API_URL: http://backend:8001",
                ],
            ),
            check_contains(
                ".dockerignore",
                [
                    ".env",
                    ".venv/",
                    "powerbi/*.pbix",
                ],
            ),
            check_no_secret_values(),
        ]
    )

    failed = [check for check in checks if not check["passed"]]

    report = {
        "phase": "7.1",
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
