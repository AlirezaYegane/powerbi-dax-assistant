from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "artifacts" / "phase7_quality_gate"


def run_command(name: str, command: list[str], timeout: int = 900) -> dict[str, Any]:
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    return {
        "name": name,
        "command": command,
        "passed": result.returncode == 0,
        "returncode": result.returncode,
        "stdout_tail": result.stdout[-3000:],
        "stderr_tail": result.stderr[-3000:],
    }


def write_reports(report: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    json_path = OUT_DIR / "report.json"
    md_path = OUT_DIR / "report.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# Phase 7 Deployment Quality Gate",
        "",
        f"- Status: **{report['status']}**",
        f"- Passed checks: **{report['passed_count']} / {report['total_checks']}**",
        "",
        "## Checks",
        "",
    ]

    for check in report["checks"]:
        status = "✅" if check["passed"] else "❌"
        lines.append(f"- {status} `{check['name']}`")

    if report["failed_checks"]:
        lines.extend(["", "## Failed checks", ""])
        for check in report["failed_checks"]:
            lines.append(f"### {check['name']}")
            lines.append("")
            lines.append("```text")
            lines.append(str(check.get("stderr_tail") or check.get("stdout_tail") or ""))
            lines.append("```")

    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- This gate validates deployment readiness, not a final live Azure deployment.",
            "- Live Power BI `/ask` in Azure still requires real App Service settings and Key Vault secrets.",
            "- Dashboard screenshots/report embed are deferred to final polish.",
        ]
    )

    md_path.write_text("\n".join(lines), encoding="utf-8")

    report["report_json"] = str(json_path)
    report["report_md"] = str(md_path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--skip-pytest",
        action="store_true",
        help="Skip pytest inside the quality gate.",
    )
    parser.add_argument(
        "--include-docker-live",
        action="store_true",
        help="Run live Docker build/up/down smoke test.",
    )
    args = parser.parse_args()

    checks: list[dict[str, Any]] = [
        run_command(
            "phase7_deployment_assets",
            [sys.executable, "scripts/verify_phase7_deployment_assets.py"],
        ),
        run_command(
            "phase7_azure_config",
            [sys.executable, "scripts/verify_phase7_azure_config.py"],
        ),
        run_command(
            "phase7_docker_config_smoke",
            [sys.executable, "scripts/run_phase7_docker_smoke.py", "--skip-live"],
        ),
    ]

    if args.include_docker_live:
        checks.append(
            run_command(
                "phase7_docker_live_smoke",
                [sys.executable, "scripts/run_phase7_docker_smoke.py", "--build"],
                timeout=1200,
            )
        )

    if not args.skip_pytest:
        checks.append(
            run_command(
                "pytest",
                [sys.executable, "-m", "pytest", "-q"],
            )
        )

    failed = [check for check in checks if not check["passed"]]

    report: dict[str, Any] = {
        "phase": "7.4",
        "status": "passed" if not failed else "failed",
        "passed_count": len(checks) - len(failed),
        "total_checks": len(checks),
        "failed_checks": failed,
        "checks": checks,
        "docker_live_included": args.include_docker_live,
    }

    write_reports(report)
    print(json.dumps(report, indent=2))

    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
