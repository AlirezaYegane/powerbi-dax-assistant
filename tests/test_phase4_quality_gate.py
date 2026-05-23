from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_QUESTIONS_PATH = PROJECT_ROOT / "schema" / "demo_questions.json"

client = TestClient(app)


def _load_questions() -> list[str]:
    payload = json.loads(DEMO_QUESTIONS_PATH.read_text(encoding="utf-8-sig"))
    return [str(question) for question in payload["questions"]]


def test_demo_questions_file_has_expected_coverage() -> None:
    questions = _load_questions()

    assert len(questions) == 20
    assert "Total sales overall" in questions
    assert "Sales by category and region" in questions
    assert "Highest sales month in 2023" in questions


def test_phase4_generator_quality_gate_acceptance_threshold() -> None:
    questions = _load_questions()
    passed_count = 0

    for question in questions:
        generated = client.post("/generate-dax", json={"question": question})

        assert generated.status_code == 200
        generated_payload = generated.json()

        dax = generated_payload["dax"]
        assert dax.startswith("EVALUATE")
        assert "```" not in dax
        assert generated_payload["intent"]

        validated = client.post("/validate-dax", json={"dax": dax})

        assert validated.status_code == 200
        validation_payload = validated.json()

        if validation_payload["passed"]:
            passed_count += 1

    pass_rate = passed_count / len(questions)

    assert pass_rate >= 0.8, f"Generator quality gate pass rate too low: {pass_rate:.1%}"
