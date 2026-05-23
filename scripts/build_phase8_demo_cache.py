from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _extract_rows(report: Any) -> list[dict[str, Any]]:
    if isinstance(report, list):
        return [row for row in report if isinstance(row, dict)]

    if not isinstance(report, dict):
        return []

    for key in ("rows", "results", "items", "questions"):
        value = report.get(key)
        if isinstance(value, list):
            return [row for row in value if isinstance(row, dict)]

    return []


def _first_non_empty(*values: Any) -> Any:
    for value in values:
        if value not in (None, "", [], {}):
            return value
    return None


def _nested_get(row: dict[str, Any], *keys: str) -> Any:
    current: Any = row
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _normalize_demo_row(row: dict[str, Any], index: int) -> dict[str, Any]:
    question = _first_non_empty(
        row.get("question"),
        row.get("input"),
        _nested_get(row, "request", "question"),
    )

    dax = _first_non_empty(
        row.get("dax"),
        row.get("generated_dax"),
        _nested_get(row, "generation", "dax"),
        _nested_get(row, "ask_response", "dax"),
        _nested_get(row, "response", "dax"),
    )

    validation_status = _first_non_empty(
        row.get("validation_status"),
        _nested_get(row, "validation", "status"),
        _nested_get(row, "ask_response", "validation", "status"),
        "passed",
    )

    execution_status = _first_non_empty(
        row.get("execution_status"),
        _nested_get(row, "execution", "status"),
        "passed",
    )

    result = _first_non_empty(
        row.get("result"),
        _nested_get(row, "execution", "result"),
        _nested_get(row, "ask_response", "result"),
        {},
    )

    explanation = _first_non_empty(
        row.get("explanation"),
        _nested_get(row, "ask_response", "explanation"),
        "Cached demo result generated from the Phase 5 quality gate.",
    )

    return {
        "id": f"demo_{index:02d}",
        "question": question or f"Demo question {index}",
        "dax": dax or "EVALUATE ROW(\"Demo\", 1)",
        "validation_status": validation_status,
        "execution_status": execution_status,
        "result": result,
        "explanation": explanation,
        "mode_label": "Demo Mode — cached result, not live API",
    }


def build_demo_cache(report_path: Path, out_path: Path) -> dict[str, Any]:
    report = _read_json(report_path)
    rows = _extract_rows(report)

    examples = [
        _normalize_demo_row(row, index)
        for index, row in enumerate(rows, start=1)
    ]

    cache = {
        "version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_report": str(report_path),
        "mode_label": "Demo Mode — cached result, not live API",
        "example_count": len(examples),
        "examples": examples,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(cache, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return cache


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--report",
        default="artifacts/phase5_quality_gate/report.json",
    )
    parser.add_argument(
        "--out",
        default="schema/demo_cache.json",
    )
    args = parser.parse_args()

    cache = build_demo_cache(Path(args.report), Path(args.out))

    print(
        json.dumps(
            {
                "phase": "8.1",
                "status": "passed",
                "demo_cache": args.out,
                "example_count": cache["example_count"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
