from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.ask_pipeline import answer_question


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUESTIONS_PATH = PROJECT_ROOT / "schema" / "demo_questions.json"
DEFAULT_OUT_DIR = PROJECT_ROOT / "artifacts" / "phase5_quality_gate"


FALLBACK_QUESTIONS = [
    "Total sales overall",
    "Total sales by product category",
    "Top 10 customers by sales",
    "Sales by region",
    "Monthly sales trend for 2023",
    "Year-over-year sales growth",
    "Gross margin % by category",
    "Average order value by region",
    "Number of distinct customers",
    "Top 5 products by quantity sold",
    "Sales YTD as of last month",
    "Which category has the highest margin %?",
    "Sales by store",
    "Quarterly sales for the last two years",
    "Compare this year vs last year total sales",
    "Bottom 10 products by sales",
    "Sales contribution % by category",
    "Average sales per customer",
    "Sales by category and region",
    "Highest sales month in 2023",
]


def _extract_questions(payload: Any) -> list[str]:
    if isinstance(payload, list):
        questions: list[str] = []
        for item in payload:
            if isinstance(item, str):
                questions.append(item)
            elif isinstance(item, dict):
                value = item.get("question") or item.get("text") or item.get("input")
                if isinstance(value, str):
                    questions.append(value)
        return questions

    if isinstance(payload, dict):
        for key in ("questions", "demo_questions", "examples", "items"):
            value = payload.get(key)
            questions = _extract_questions(value)
            if questions:
                return questions

    return []


def load_questions(path: Path) -> list[str]:
    if not path.exists():
        return FALLBACK_QUESTIONS

    payload = json.loads(path.read_text(encoding="utf-8"))
    questions = _extract_questions(payload)

    return questions or FALLBACK_QUESTIONS


def _validation_passed(response: dict[str, Any]) -> bool:
    validation = response.get("validation") or {}
    return bool(validation.get("passed") is True or validation.get("status") == "passed")


def _execution_passed(response: dict[str, Any]) -> bool:
    result = response.get("result") or {}
    rows = result.get("rows") or []
    columns = result.get("columns") or []
    return bool(columns and isinstance(rows, list))


def run_quality_gate(
    questions: list[str],
    acceptance_threshold: float,
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    started = time.perf_counter()

    for index, question in enumerate(questions, start=1):
        row_started = time.perf_counter()

        try:
            response = answer_question(question)
            validation_ok = _validation_passed(response)
            execution_ok = _execution_passed(response)
            passed = validation_ok and execution_ok

            result = response.get("result") or {}
            validation = response.get("validation") or {}

            rows.append(
                {
                    "index": index,
                    "question": question,
                    "passed": passed,
                    "validation_passed": validation_ok,
                    "execution_passed": execution_ok,
                    "repaired": bool(response.get("repaired")),
                    "confidence": response.get("confidence"),
                    "elapsed_ms": response.get("elapsed_ms"),
                    "query_shape": validation.get("query_shape"),
                    "row_count": result.get("raw_row_count", len(result.get("rows") or [])),
                    "columns": result.get("columns") or [],
                    "dax": response.get("dax"),
                    "explanation": response.get("explanation"),
                    "error": None,
                    "wall_elapsed_ms": int((time.perf_counter() - row_started) * 1000),
                }
            )

        except Exception as exc:  # noqa: BLE001 - quality gate should record failures
            rows.append(
                {
                    "index": index,
                    "question": question,
                    "passed": False,
                    "validation_passed": False,
                    "execution_passed": False,
                    "repaired": False,
                    "confidence": 0.0,
                    "elapsed_ms": None,
                    "query_shape": None,
                    "row_count": 0,
                    "columns": [],
                    "dax": None,
                    "explanation": None,
                    "error": f"{type(exc).__name__}: {exc}",
                    "wall_elapsed_ms": int((time.perf_counter() - row_started) * 1000),
                }
            )

    total = len(rows)
    passed_count = sum(1 for row in rows if row["passed"])
    validation_passed_count = sum(1 for row in rows if row["validation_passed"])
    execution_passed_count = sum(1 for row in rows if row["execution_passed"])
    repaired_count = sum(1 for row in rows if row["repaired"])
    pass_rate = passed_count / total if total else 0.0

    return {
        "phase": "5.4",
        "total_questions": total,
        "passed_count": passed_count,
        "validation_passed_count": validation_passed_count,
        "execution_passed_count": execution_passed_count,
        "repaired_count": repaired_count,
        "pass_rate": round(pass_rate, 4),
        "acceptance_threshold": acceptance_threshold,
        "gate_passed": pass_rate >= acceptance_threshold,
        "elapsed_ms": int((time.perf_counter() - started) * 1000),
        "rows": rows,
    }


def write_markdown_report(report: dict[str, Any], path: Path) -> None:
    lines: list[str] = []

    lines.append("# Phase 5.4 Ask Pipeline Quality Gate")
    lines.append("")
    lines.append(f"- Total questions: {report['total_questions']}")
    lines.append(f"- Passed: {report['passed_count']}")
    lines.append(f"- Validation passed: {report['validation_passed_count']}")
    lines.append(f"- Execution passed: {report['execution_passed_count']}")
    lines.append(f"- Repaired: {report['repaired_count']}")
    lines.append(f"- Pass rate: {report['pass_rate']}")
    lines.append(f"- Acceptance threshold: {report['acceptance_threshold']}")
    lines.append(f"- Gate passed: {report['gate_passed']}")
    lines.append("")
    lines.append("| # | Question | Passed | Repaired | Rows | Confidence | Error |")
    lines.append("|---:|---|---:|---:|---:|---:|---|")

    for row in report["rows"]:
        error = row["error"] or ""
        error = error.replace("|", "\\|")
        lines.append(
            "| "
            f"{row['index']} | "
            f"{row['question']} | "
            f"{row['passed']} | "
            f"{row['repaired']} | "
            f"{row['row_count']} | "
            f"{row['confidence']} | "
            f"{error} |"
        )

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--acceptance-threshold", type=float, default=0.80)
    parser.add_argument("--max-questions", type=int, default=0)
    args = parser.parse_args()

    questions = load_questions(args.questions)
    if args.max_questions > 0:
        questions = questions[: args.max_questions]

    args.out_dir.mkdir(parents=True, exist_ok=True)

    report = run_quality_gate(
        questions=questions,
        acceptance_threshold=args.acceptance_threshold,
    )

    report_json = args.out_dir / "report.json"
    report_md = args.out_dir / "report.md"

    report_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown_report(report, report_md)

    print(
        json.dumps(
            {
                "phase": report["phase"],
                "total_questions": report["total_questions"],
                "passed_count": report["passed_count"],
                "validation_passed_count": report["validation_passed_count"],
                "execution_passed_count": report["execution_passed_count"],
                "repaired_count": report["repaired_count"],
                "pass_rate": report["pass_rate"],
                "acceptance_threshold": report["acceptance_threshold"],
                "gate_passed": report["gate_passed"],
                "report_json": str(report_json),
                "report_md": str(report_md),
            },
            indent=2,
            ensure_ascii=False,
        )
    )

    if not report["gate_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
