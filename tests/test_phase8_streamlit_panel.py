from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase8_demo_panel_exists_and_has_live_demo_modes() -> None:
    path = PROJECT_ROOT / "ui" / "phase8_demo_panel.py"

    assert path.exists()

    text = path.read_text(encoding="utf-8")

    assert "Demo Mode — cached result, not live API" in text
    assert "Live Mode" in text
    assert "/demo/examples" in text
    assert "/demo/ask" in text
    assert "/audit/recent" in text
    assert "/ask" in text
