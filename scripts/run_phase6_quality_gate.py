from __future__ import annotations

import argparse
import importlib
import json
import py_compile
import subprocess
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def check_path(path: str) -> dict[str, Any]:
    full_path = PROJECT_ROOT / path
    return {
        "name": f"path:{path}",
        "passed": full_path.exists(),
        "details": str(full_path),
    }


def check_py_compile(path: str) -> dict[str, Any]:
    full_path = PROJECT_ROOT / path
    try:
        py_compile.compile(str(full_path), doraise=True)
        return {"name": f"compile:{path}", "passed": True, "details": "compiled"}
    except Exception as exc:
        return {"name": f"compile:{path}", "passed": False, "details": str(exc)}


def check_streamlit_helpers() -> dict[str, Any]:
    try:
        module = importlib.import_module("ui.streamlit_app")

        required_attrs = [
            "EXAMPLE_QUESTIONS",
            "QUESTION_GROUPS",
            "result_to_dataframe",
            "validation_badge",
            "discover_powerbi_screenshots",
        ]

        missing = [name for name in required_attrs if not hasattr(module, name)]

        if missing:
            return {
                "name": "streamlit_helpers",
                "passed": False,
                "details": {"missing": missing},
            }

        grouped_questions = [
            question
            for questions in module.QUESTION_GROUPS.values()
            for question in questions
        ]

        return {
            "name": "streamlit_helpers",
            "passed": len(grouped_questions) >= 10,
            "details": {
                "example_question_count": len(module.EXAMPLE_QUESTIONS),
                "grouped_question_count": len(grouped_questions),
                "groups": list(module.QUESTION_GROUPS.keys()),
            },
        }
    except Exception as exc:
        return {"name": "streamlit_helpers", "passed": False, "details": str(exc)}


def check_report_assets_base() -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "scripts/verify_phase6_report_assets.py"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    passed = result.returncode == 0
    details: Any = result.stdout

    try:
        details = json.loads(result.stdout)
    except json.JSONDecodeError:
        pass

    return {
        "name": "report_assets_base",
        "passed": passed,
        "details": details,
        "stderr": result.stderr,
    }


def check_pytest() -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    return {
        "name": "pytest",
        "passed": result.returncode == 0,
        "details": result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "",
        "stderr": result.stderr,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--skip-pytest",
        action="store_true",
        help="Skip running pytest inside the quality gate.",
    )
    args = parser.parse_args()

    checks: list[dict[str, Any]] = [
        check_path("ui/streamlit_app.py"),
        check_path("ui/__init__.py"),
        check_path("docs/powerbi_report_integration.md"),
        check_path("powerbi/screenshots/.gitkeep"),
        check_path("scripts/verify_phase6_report_assets.py"),
        check_py_compile("ui/streamlit_app.py"),
        check_py_compile("scripts/verify_phase6_report_assets.py"),
        check_streamlit_helpers(),
        check_report_assets_base(),
    ]

    if not args.skip_pytest:
        checks.append(check_pytest())

    passed_count = sum(1 for check in checks if check["passed"])
    failed = [check for check in checks if not check["passed"]]

    report = {
        "phase": "6.4",
        "status": "passed" if not failed else "failed",
        "passed_count": passed_count,
        "total_checks": len(checks),
        "failed_checks": failed,
        "checks": checks,
        "note": (
            "Real Power BI dashboard screenshots are intentionally not required here. "
            "They are deferred to final dashboard/report polish."
        ),
    }

    print(json.dumps(report, indent=2))

    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
