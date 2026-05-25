from __future__ import annotations

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


REQUIRED_FILES = [
    "README.md",
    "docs/demo_script.md",
    "docs/final_delivery_checklist.md",
    "docs/project_showcase_summary.md",
    "ui/phase8_demo_panel.py",
    "schema/demo_cache.json",
]


def _read(relative_path: str) -> str:
    return (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


def main() -> None:
    checks: dict[str, bool] = {}

    for file_path in REQUIRED_FILES:
        checks[f"{file_path}_exists"] = (PROJECT_ROOT / file_path).exists()

    readme = _read("README.md") if checks["README.md_exists"] else ""
    demo_script = _read("docs/demo_script.md") if checks["docs/demo_script.md_exists"] else ""
    checklist = (
        _read("docs/final_delivery_checklist.md")
        if checks["docs/final_delivery_checklist.md_exists"]
        else ""
    )
    showcase = (
        _read("docs/project_showcase_summary.md")
        if checks["docs/project_showcase_summary.md_exists"]
        else ""
    )

    checks["readme_mentions_final_demo"] = "Final Demo and Delivery Status" in readme
    checks["readme_mentions_live_mode"] = "Live Mode" in readme
    checks["readme_mentions_demo_mode"] = "Demo Mode" in readme
    checks["readme_mentions_test_count"] = (
        "100+ passing tests" in readme or "passing tests" in readme
    )

    checks["demo_script_mentions_5_minute_flow"] = "5-Minute Demo Flow" in demo_script
    checks["demo_script_mentions_10_minute_flow"] = "10-Minute Demo Flow" in demo_script
    checks["demo_script_mentions_demo_label"] = (
        "Demo Mode — cached result, not live API" in demo_script
    )
    checks["demo_script_mentions_executequeries"] = "Power BI ExecuteQueries" in demo_script
    checks["demo_script_mentions_validator"] = "DAX Validator" in demo_script

    checks["checklist_mentions_secret_redaction"] = (
        "Audit logs redact sensitive metadata" in checklist
    )
    checks["checklist_mentions_demo_honesty"] = (
        "Demo mode is honestly labelled as cached" in checklist
    )

    checks["showcase_mentions_interview_talking_points"] = (
        "Interview Talking Points" in showcase
    )
    checks["showcase_mentions_schema_grounded"] = "schema-grounded" in showcase.lower()

    demo_cache_path = PROJECT_ROOT / "schema" / "demo_cache.json"
    if demo_cache_path.exists():
        demo_cache = json.loads(demo_cache_path.read_text(encoding="utf-8"))
        checks["demo_cache_has_20_examples"] = demo_cache.get("example_count", 0) >= 20
        checks["demo_cache_has_honest_label"] = (
            demo_cache.get("mode_label") == "Demo Mode — cached result, not live API"
        )
    else:
        checks["demo_cache_has_20_examples"] = False
        checks["demo_cache_has_honest_label"] = False

    passed = all(checks.values())

    result = {
        "phase": "8.3",
        "status": "passed" if passed else "failed",
        "checks": checks,
    }

    print(json.dumps(result, indent=2))

    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
