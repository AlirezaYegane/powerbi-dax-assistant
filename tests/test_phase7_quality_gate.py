from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase7_quality_gate_passes_without_live_docker_or_pytest() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_phase7_quality_gate.py",
            "--skip-pytest",
        ],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert '"phase": "7.4"' in result.stdout
    assert '"status": "passed"' in result.stdout
    assert "phase7_deployment_assets" in result.stdout
    assert "phase7_azure_config" in result.stdout
    assert "phase7_docker_config_smoke" in result.stdout
