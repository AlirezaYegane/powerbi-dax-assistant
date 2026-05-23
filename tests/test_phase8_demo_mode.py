from __future__ import annotations

import json

from app.services.demo_mode import (
    find_demo_example,
    list_demo_examples,
    load_demo_cache,
    normalize_question,
)


def test_demo_cache_exists_and_has_examples() -> None:
    cache = load_demo_cache()

    assert cache["version"] == 1
    assert cache["mode_label"] == "Demo Mode — cached result, not live API"
    assert cache["example_count"] >= 3
    assert len(cache["examples"]) >= 3


def test_demo_examples_have_required_fields() -> None:
    examples = list_demo_examples()

    assert examples

    first = examples[0]

    assert first["question"]
    assert first["dax"].strip().upper().startswith("EVALUATE")
    assert first["mode_label"] == "Demo Mode — cached result, not live API"


def test_find_demo_example_matches_normalized_question(tmp_path) -> None:
    cache_path = tmp_path / "demo_cache.json"

    cache_path.write_text(
        json.dumps(
            {
                "version": 1,
                "examples": [
                    {
                        "question": "Total sales overall",
                        "dax": "EVALUATE ROW(\"Total Sales\", [Total Sales])",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    assert normalize_question("  Total   Sales Overall ") == "total sales overall"

    match = find_demo_example("total sales overall", path=cache_path)

    assert match is not None
    assert match["question"] == "Total sales overall"
