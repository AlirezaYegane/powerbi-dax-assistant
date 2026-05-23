from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = PROJECT_ROOT / "deployment" / "docker-compose.yml"


def run_command(command: list[str], timeout: int = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def check_docker_available() -> dict[str, Any]:
    docker_path = shutil.which("docker")
    if docker_path is None:
        return {"name": "docker_available", "passed": False, "details": "docker command not found"}

    result = run_command(["docker", "info"], timeout=60)
    return {
        "name": "docker_available",
        "passed": result.returncode == 0,
        "details": (result.stdout + result.stderr)[-1000:],
    }


def check_compose_config() -> dict[str, Any]:
    result = run_command(["docker", "compose", "-f", str(COMPOSE_FILE), "config"], timeout=60)
    return {
        "name": "compose_config",
        "passed": result.returncode == 0,
        "details": (result.stdout + result.stderr)[-1500:],
    }


def build_services() -> dict[str, Any]:
    result = run_command(["docker", "compose", "-f", str(COMPOSE_FILE), "build"], timeout=900)
    return {
        "name": "compose_build",
        "passed": result.returncode == 0,
        "details": (result.stdout + result.stderr)[-2500:],
    }


def start_services() -> dict[str, Any]:
    result = run_command(["docker", "compose", "-f", str(COMPOSE_FILE), "up", "-d"], timeout=300)
    return {
        "name": "compose_up",
        "passed": result.returncode == 0,
        "details": (result.stdout + result.stderr)[-2000:],
    }


def wait_for_url(name: str, url: str, timeout_seconds: int = 90) -> dict[str, Any]:
    deadline = time.time() + timeout_seconds
    last_error = ""

    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                body = response.read().decode("utf-8", errors="replace")
                return {
                    "name": name,
                    "passed": response.status == 200,
                    "details": body[:1000],
                }
        except Exception as exc:
            last_error = str(exc)
            time.sleep(3)

    return {"name": name, "passed": False, "details": last_error}


def stop_services() -> dict[str, Any]:
    result = run_command(["docker", "compose", "-f", str(COMPOSE_FILE), "down"], timeout=180)
    return {
        "name": "compose_down",
        "passed": result.returncode == 0,
        "details": (result.stdout + result.stderr)[-1500:],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true", help="Build Docker images before smoke test.")
    parser.add_argument("--skip-live", action="store_true", help="Only validate Docker/Compose config.")
    args = parser.parse_args()

    checks: list[dict[str, Any]] = []

    checks.append(check_docker_available())
    checks.append(check_compose_config())

    if args.skip_live:
        failed = [check for check in checks if not check["passed"]]
        report = {
            "phase": "7.2",
            "status": "passed" if not failed else "failed",
            "checks": checks,
        }
        print(json.dumps(report, indent=2))
        return 0 if report["status"] == "passed" else 1

    try:
        if args.build:
            checks.append(build_services())

        if all(check["passed"] for check in checks):
            checks.append(start_services())
            checks.append(wait_for_url("backend_health", "http://127.0.0.1:8001/health"))
            checks.append(wait_for_url("ui_home", "http://127.0.0.1:8501"))

    finally:
        checks.append(stop_services())

    failed = [check for check in checks if not check["passed"]]
    report = {
        "phase": "7.2",
        "status": "passed" if not failed else "failed",
        "passed_count": len(checks) - len(failed),
        "total_checks": len(checks),
        "failed_checks": failed,
        "checks": checks,
        "note": "This Docker smoke test checks container startup, backend health, and Streamlit availability. Live Power BI /ask execution requires Power BI environment variables.",
    }

    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
