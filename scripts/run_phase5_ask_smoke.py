from __future__ import annotations

import json

from app.services.ask_pipeline import answer_question


def main() -> None:
    questions = [
        "Total sales overall",
        "Total sales by product category",
    ]

    for question in questions:
        print("=" * 80)
        print(f"PHASE 5.2 ASK PIPELINE SMOKE: {question}")
        print("=" * 80)

        response = answer_question(question)

        print(json.dumps(response, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
