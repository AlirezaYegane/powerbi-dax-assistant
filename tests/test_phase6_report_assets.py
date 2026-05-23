from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase6_report_assets_verify_script_passes_base_checks() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/verify_phase6_report_assets.py"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert '"status": "passed"' in result.stdout
    assert '"screenshots_dir_exists": true' in result.stdout
