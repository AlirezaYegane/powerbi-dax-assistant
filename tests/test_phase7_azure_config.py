from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase7_azure_config_verify_script_passes() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/verify_phase7_azure_config.py"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert '"phase": "7.3"' in result.stdout
    assert '"status": "passed"' in result.stdout
    assert "backend_uses_key_vault_references" in result.stdout
    assert "no_raw_secret_values" in result.stdout
