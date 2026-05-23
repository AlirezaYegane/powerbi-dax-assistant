from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCREENSHOT_DIRS = [
    PROJECT_ROOT / "powerbi" / "screenshots",
    PROJECT_ROOT / "docs" / "images",
]
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def discover_screenshots() -> list[str]:
    screenshots: list[str] = []

    for directory in SCREENSHOT_DIRS:
        if not directory.exists():
            continue

        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                screenshots.append(str(path.relative_to(PROJECT_ROOT)))

    return screenshots


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--require-report-asset",
        action="store_true",
        help="Fail if neither POWERBI_REPORT_URL nor screenshots are available.",
    )
    args = parser.parse_args()

    report_url = os.getenv("POWERBI_REPORT_URL", "").strip()
    screenshots = discover_screenshots()

    docs_path = PROJECT_ROOT / "docs" / "powerbi_report_integration.md"
    screenshots_dir = PROJECT_ROOT / "powerbi" / "screenshots"
    ui_path = PROJECT_ROOT / "ui" / "streamlit_app.py"

    checks = {
        "ui_exists": ui_path.exists(),
        "docs_exists": docs_path.exists(),
        "screenshots_dir_exists": screenshots_dir.exists(),
        "powerbi_report_url_configured": bool(report_url),
        "screenshot_count": len(screenshots),
        "screenshots": screenshots,
    }

    checks["has_any_report_asset"] = checks["powerbi_report_url_configured"] or checks["screenshot_count"] > 0

    if args.require_report_asset and not checks["has_any_report_asset"]:
        checks["status"] = "failed"
        checks["message"] = (
            "No report asset found. Set POWERBI_REPORT_URL or add at least one screenshot "
            "to powerbi/screenshots or docs/images."
        )
        print(json.dumps(checks, indent=2))
        return 1

    required_base_checks = [
        checks["ui_exists"],
        checks["docs_exists"],
        checks["screenshots_dir_exists"],
    ]

    checks["status"] = "passed" if all(required_base_checks) else "failed"

    print(json.dumps(checks, indent=2))
    return 0 if checks["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
