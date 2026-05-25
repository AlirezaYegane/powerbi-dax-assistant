from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase8_demo_script_exists_and_mentions_core_demo_items() -> None:
    path = PROJECT_ROOT / "docs" / "demo_script.md"

    assert path.exists()

    text = path.read_text(encoding="utf-8")

    assert "5-Minute Demo Flow" in text
    assert "10-Minute Demo Flow" in text
    assert "Demo Mode — cached result, not live API" in text
    assert "Power BI ExecuteQueries" in text
    assert "DAX Validator" in text


def test_phase8_final_delivery_checklist_exists_and_tracks_quality() -> None:
    path = PROJECT_ROOT / "docs" / "final_delivery_checklist.md"

    assert path.exists()

    text = path.read_text(encoding="utf-8")

    assert "Final Delivery Checklist" in text
    assert "100+ tests passing" in text
    assert "Audit logs redact sensitive metadata" in text
    assert "Demo mode is honestly labelled as cached" in text


def test_phase8_project_showcase_summary_exists_and_is_interview_ready() -> None:
    path = PROJECT_ROOT / "docs" / "project_showcase_summary.md"

    assert path.exists()

    text = path.read_text(encoding="utf-8")

    assert "Project Showcase Summary" in text
    assert "schema-grounded" in text.lower()
    assert "Interview Talking Points" in text
    assert "Power BI ExecuteQueries" in text


def test_readme_has_phase8_final_demo_section() -> None:
    path = PROJECT_ROOT / "README.md"

    assert path.exists()

    text = path.read_text(encoding="utf-8")

    assert "<!-- PHASE8_FINAL_DEMO_START -->" in text
    assert "<!-- PHASE8_FINAL_DEMO_END -->" in text
    assert "Final Demo and Delivery Status" in text
    assert "docs/demo_script.md" in text
    assert "100+ passing tests" in text
