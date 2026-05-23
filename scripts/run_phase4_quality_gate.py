from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_QUESTIONS_PATH = PROJECT_ROOT / "schema" / "demo_questions.json"
OUT_DIR = PROJECT_ROOT / "artifacts" / "phase4_quality_gate"
REPORT_JSON_PATH = OUT_DIR / "report.json"
REPORT_MD_PATH = OUT_DIR / "report.md"


client = TestClient(app)


def _load_demo_questions() -> dict[str, Any]:
    if not DEMO_QUESTIONS_PATH.exists():
        raise FileNotFoundError(f"Missing demo questions file: {DEMO_QUESTIONS_PATH}")

    payload = json.loads(DEMO_QUESTIONS_PATH.read_text(encoding="utf-8-sig"))
    questions = payload.get("questions", [])

    if not isinstance(questions, list) or not questions:
        raise ValueError("schema/demo_questions.json must contain a non-empty questions list.")

    return payload


def _generate_dax(question: str) -> dict[str, Any]:
    response = client.post("/generate-dax", json={"question": question})

    if response.status_code != 200:
        return {
            "ok": False,
            "status_code": response.status_code,
            "error": response.text,
        }

    payload = response.json()
    return {
        "ok": True,
        "status_code": response.status_code,
        "payload": payload,
    }


def _validate_dax(dax: str) -> dict[str, Any]:
    response = client.post("/validate-dax", json={"dax": dax})

    if response.status_code != 200:
        return {
            "ok": False,
            "status_code": response.status_code,
            "error": response.text,
            "passed": False,
        }

    payload = response.json()
    return {
        "ok": True,
        "status_code": response.status_code,
        "payload": payload,
        "passed": bool(payload.get("passed", False)),
    }


def _run_gate() -> dict[str, Any]:
    demo_payload = _load_demo_questions()
    questions = [str(q) for q in demo_payload["questions"]]
    threshold = float(demo_payload.get("acceptance_threshold", 0.8))

    rows: list[dict[str, Any]] = []

    for index, question in enumerate(questions, start=1):
        generated = _generate_dax(question)

        row: dict[str, Any] = {
            "index": index,
            "question": question,
            "generation_ok": generated["ok"],
            "generation_status_code": generated["status_code"],
            "validation_ok": False,
            "validation_passed": False,
        }

        if not generated["ok"]:
            row["generation_error"] = generated.get("error", "")
            rows.append(row)
            continue

        generated_payload = generated["payload"]
        dax = str(generated_payload.get("dax", ""))

        row.update(
            {
                "intent": generated_payload.get("intent"),
                "confidence": generated_payload.get("confidence"),
                "matched_terms": generated_payload.get("matched_terms", []),
                "generation_warnings": generated_payload.get("warnings", []),
                "dax": dax,
            }
        )

        validated = _validate_dax(dax)
        row["validation_ok"] = validated["ok"]
        row["validation_status_code"] = validated["status_code"]
        row["validation_passed"] = validated["passed"]

        if validated["ok"]:
            validation_payload = validated["payload"]
            row["validation_status"] = validation_payload.get("status")
            row["query_shape"] = validation_payload.get("query_shape")
            row["validation_errors"] = validation_payload.get("errors", [])
            row["validation_warnings"] = validation_payload.get("warnings", [])
        else:
            row["validation_error"] = validated.get("error", "")

        rows.append(row)

    total = len(rows)
    generated_count = sum(1 for row in rows if row["generation_ok"])
    validation_passed_count = sum(1 for row in rows if row["validation_passed"])
    first_try_pass_rate = validation_passed_count / total if total else 0.0
    gate_passed = first_try_pass_rate >= threshold

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": "4.3",
        "name": "Generator Quality Gate",
        "total_questions": total,
        "generated_count": generated_count,
        "validation_passed_count": validation_passed_count,
        "first_try_pass_rate": first_try_pass_rate,
        "acceptance_threshold": threshold,
        "gate_passed": gate_passed,
        "rows": rows,
    }


def _write_markdown(report: dict[str, Any]) -> None:
    lines = [
        "# Phase 4.3 — Generator Quality Gate",
        "",
        f"- Generated at UTC: `{report['generated_at_utc']}`",
        f"- Total questions: **{report['total_questions']}**",
        f"- Generated successfully: **{report['generated_count']}**",
        f"- Validator passed: **{report['validation_passed_count']}**",
        f"- First-try pass rate: **{report['first_try_pass_rate']:.1%}**",
        f"- Acceptance threshold: **{report['acceptance_threshold']:.0%}**",
        f"- Gate passed: **{report['gate_passed']}**",
        "",
        "| # | Question | Intent | Confidence | Validation | Shape |",
        "|---:|---|---|---:|---|---|",
    ]

    for row in report["rows"]:
        validation = "PASS" if row["validation_passed"] else "FAIL"
        intent = row.get("intent", "")
        confidence = row.get("confidence", "")
        shape = row.get("query_shape", "")
        lines.append(
            f"| {row['index']} | {row['question']} | {intent} | {confidence} | {validation} | {shape} |"
        )

    lines.extend(["", "## Failed cases", ""])

    failed_rows = [row for row in report["rows"] if not row["validation_passed"]]
    if not failed_rows:
        lines.append("No failed cases.")
    else:
        for row in failed_rows:
            lines.extend(
                [
                    f"### {row['index']}. {row['question']}",
                    "",
                    f"- Intent: `{row.get('intent', '')}`",
                    f"- Generation OK: `{row.get('generation_ok')}`",
                    f"- Validation status: `{row.get('validation_status', '')}`",
                    f"- Validation errors: `{json.dumps(row.get('validation_errors', []), ensure_ascii=False)}`",
                    "",
                    "```dax",
                    row.get("dax", ""),
                    "```",
                    "",
                ]
            )

    REPORT_MD_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    report = _run_gate()

    REPORT_JSON_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    _write_markdown(report)

    print(json.dumps(
        {
            "phase": report["phase"],
            "total_questions": report["total_questions"],
            "generated_count": report["generated_count"],
            "validation_passed_count": report["validation_passed_count"],
            "first_try_pass_rate": report["first_try_pass_rate"],
            "acceptance_threshold": report["acceptance_threshold"],
            "gate_passed": report["gate_passed"],
            "report_json": str(REPORT_JSON_PATH),
            "report_md": str(REPORT_MD_PATH),
        },
        indent=2,
    ))

    return 0 if report["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
