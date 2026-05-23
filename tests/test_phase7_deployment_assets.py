from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase7_deployment_assets_verify_script_passes() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/verify_phase7_deployment_assets.py"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert '"phase": "7.1"' in result.stdout
    assert '"status": "passed"' in result.stdout
    assert "no_hardcoded_secrets" in result.stdout
