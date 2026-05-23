from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase7_docker_smoke_script_compiles() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "py_compile", "scripts/run_phase7_docker_smoke.py"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0


def test_phase7_docker_smoke_skip_live_reports_phase() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/run_phase7_docker_smoke.py", "--skip-live"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert '"phase": "7.2"' in result.stdout
    assert '"docker_available"' in result.stdout
    assert '"compose_config"' in result.stdout
