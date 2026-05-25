from __future__ import annotations

from ui.streamlit_app import validation_badge_markup


def test_validation_badge_markup_uses_validation_badge_without_recursion() -> None:
    markup = validation_badge_markup({"status": "passed", "passed": True})

    # The new design system labels the badge "Validation · Passed" with the
    # premium "dax-badge-*" CSS classes. We assert the user-visible status
    # word and the success colour class.
    assert "Passed" in markup
    assert "dax-badge-success" in markup


def test_validation_badge_markup_marks_failures_with_error_class() -> None:
    markup = validation_badge_markup({"status": "failed", "passed": False})
    assert "Rejected" in markup
    assert "dax-badge-error" in markup
