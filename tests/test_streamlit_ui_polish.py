from __future__ import annotations

from pathlib import Path

from ui.streamlit_app import (
    EXAMPLE_QUESTIONS,
    QUESTION_GROUPS,
    discover_powerbi_screenshots,
    format_number,
)


def test_question_groups_are_not_empty() -> None:
    assert QUESTION_GROUPS

    grouped_questions = [
        question
        for questions in QUESTION_GROUPS.values()
        for question in questions
    ]

    assert grouped_questions
    assert set(grouped_questions).issubset(set(EXAMPLE_QUESTIONS))


def test_question_groups_have_unique_questions() -> None:
    grouped_questions = [
        question
        for questions in QUESTION_GROUPS.values()
        for question in questions
    ]

    assert len(grouped_questions) == len(set(grouped_questions))


def test_format_number_for_large_values() -> None:
    assert format_number(57101664.83) == "57.10M"
    assert format_number(1200) == "1,200"
    assert format_number("abc") == "abc"


def test_discover_powerbi_screenshots(tmp_path: Path) -> None:
    screenshot_dir = tmp_path / "powerbi" / "screenshots"
    screenshot_dir.mkdir(parents=True)
    screenshot = screenshot_dir / "page1.png"
    screenshot.write_bytes(b"fake")

    found = discover_powerbi_screenshots(tmp_path)

    assert found == [screenshot]
