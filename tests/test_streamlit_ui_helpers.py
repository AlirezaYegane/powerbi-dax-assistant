from __future__ import annotations

import pandas as pd

from ui.streamlit_app import result_to_dataframe, validation_badge


def test_result_to_dataframe_from_dict_rows() -> None:
    result = {
        "columns": ["Category", "Total Sales"],
        "rows": [
            {"Category": "Bikes", "Total Sales": 100.0},
            {"Category": "Accessories", "Total Sales": 50.0},
        ],
    }

    df = result_to_dataframe(result)

    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["Category", "Total Sales"]
    assert len(df) == 2


def test_result_to_dataframe_from_list_rows() -> None:
    result = {
        "columns": ["Category", "Total Sales"],
        "rows": [["Bikes", 100.0]],
    }

    df = result_to_dataframe(result)

    assert list(df.columns) == ["Category", "Total Sales"]
    assert df.iloc[0]["Category"] == "Bikes"


def test_validation_badge_passed() -> None:
    label, detail = validation_badge({"status": "passed", "passed": True})

    assert "Passed" in label
    assert "passed validation" in detail


def test_validation_badge_repaired() -> None:
    label, detail = validation_badge({"status": "passed", "repaired": True})

    assert "Repaired" in label
    assert "repaired" in detail.lower()


def test_validation_badge_rejected() -> None:
    label, detail = validation_badge({"status": "failed", "passed": False})

    assert "Rejected" in label
    assert "failed validation" in detail
