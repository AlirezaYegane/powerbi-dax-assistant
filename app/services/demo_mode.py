from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_DEMO_CACHE_PATH = Path("schema/demo_cache.json")


def load_demo_cache(path: Path = DEFAULT_DEMO_CACHE_PATH) -> dict[str, Any]:
    if not path.exists():
        return {
            "version": 1,
            "mode_label": "Demo Mode — cached result, not live API",
            "example_count": 0,
            "examples": [],
        }

    return json.loads(path.read_text(encoding="utf-8"))


def normalize_question(question: str) -> str:
    return " ".join(question.lower().strip().split())


def find_demo_example(
    question: str,
    path: Path = DEFAULT_DEMO_CACHE_PATH,
) -> dict[str, Any] | None:
    cache = load_demo_cache(path)
    target = normalize_question(question)

    for example in cache.get("examples", []):
        if normalize_question(str(example.get("question", ""))) == target:
            return example

    return None


def list_demo_examples(path: Path = DEFAULT_DEMO_CACHE_PATH) -> list[dict[str, Any]]:
    cache = load_demo_cache(path)
    examples = cache.get("examples", [])
    return examples if isinstance(examples, list) else []
