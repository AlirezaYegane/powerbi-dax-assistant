from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase6_quality_gate_passes_without_requiring_dashboard_screenshots() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/run_phase6_quality_gate.py", "--skip-pytest"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert '"phase": "6.4"' in result.stdout
    assert '"status": "passed"' in result.stdout
    assert "Real Power BI dashboard screenshots are intentionally not required here" in result.stdout
