from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_CARD_PATH = PROJECT_ROOT / "schema" / "model_card.json"
GLOSSARY_PATH = PROJECT_ROOT / "schema" / "business_glossary.json"
FEW_SHOT_PATH = PROJECT_ROOT / "schema" / "few_shot_examples.json"


STRICT_OUTPUT_RULES = [
    "Return only one DAX query.",
    "The query must start with EVALUATE.",
    "Do not include markdown fences.",
    "Do not include explanations.",
    "Do not define measures, columns, or tables.",
    "Use only tables, columns, and measures present in the provided schema.",
    "Prefer existing measures over recalculating business logic.",
    "For grouped results, prefer SUMMARIZECOLUMNS.",
    "For ranked results, use TOPN with ORDER BY.",
]


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _extract_tables(model_card: dict[str, Any]) -> list[str]:
    raw_tables = model_card.get("tables", {})
    lines: list[str] = []

    if isinstance(raw_tables, dict):
        for table_name, payload in raw_tables.items():
            columns = payload.get("columns", []) if isinstance(payload, dict) else payload
            column_names = []
            for column in columns:
                if isinstance(column, str):
                    column_names.append(column)
                elif isinstance(column, dict) and "name" in column:
                    column_names.append(str(column["name"]))

            clean_columns = ", ".join(column_names)
            lines.append(f"- {table_name}: {clean_columns}")

    elif isinstance(raw_tables, list):
        for payload in raw_tables:
            if not isinstance(payload, dict):
                continue
            table_name = payload.get("name")
            if not table_name:
                continue
            columns = payload.get("columns", [])
            column_names = []
            for column in columns:
                if isinstance(column, str):
                    column_names.append(column)
                elif isinstance(column, dict) and "name" in column:
                    column_names.append(str(column["name"]))

            clean_columns = ", ".join(column_names)
            lines.append(f"- {table_name}: {clean_columns}")

    return lines


def _extract_measures(model_card: dict[str, Any]) -> list[str]:
    raw_measures = model_card.get("measures", [])
    measures: list[str] = []

    if isinstance(raw_measures, list):
        for measure in raw_measures:
            if isinstance(measure, str):
                measures.append(f"- [{measure}]")
            elif isinstance(measure, dict):
                name = measure.get("name")
                expression = measure.get("expression") or measure.get("dax")
                if name and expression:
                    measures.append(f"- [{name}] = {expression}")
                elif name:
                    measures.append(f"- [{name}]")

    return measures


def _extract_relationships(model_card: dict[str, Any]) -> list[str]:
    raw_relationships = model_card.get("relationships", [])
    relationships: list[str] = []

    if isinstance(raw_relationships, list):
        for relationship in raw_relationships:
            if isinstance(relationship, str):
                relationships.append(f"- {relationship}")
            elif isinstance(relationship, dict):
                from_table = relationship.get("from_table") or relationship.get("fromTable")
                from_column = relationship.get("from_column") or relationship.get("fromColumn")
                to_table = relationship.get("to_table") or relationship.get("toTable")
                to_column = relationship.get("to_column") or relationship.get("toColumn")

                if from_table and from_column and to_table and to_column:
                    relationships.append(
                        f"- '{from_table}'[{from_column}] -> '{to_table}'[{to_column}]"
                    )

    return relationships


def build_schema_summary() -> str:
    model_card = _load_json(MODEL_CARD_PATH, {"tables": {}, "measures": [], "relationships": []})

    table_lines = _extract_tables(model_card)
    measure_lines = _extract_measures(model_card)
    relationship_lines = _extract_relationships(model_card)

    sections = [
        "TABLES AND COLUMNS:",
        "\n".join(table_lines) if table_lines else "- No tables reported.",
        "",
        "MEASURES:",
        "\n".join(measure_lines) if measure_lines else "- No measures reported.",
        "",
        "RELATIONSHIPS:",
        "\n".join(relationship_lines) if relationship_lines else "- No relationships reported.",
    ]

    return "\n".join(sections).strip()


def build_glossary_summary() -> str:
    glossary = _load_json(GLOSSARY_PATH, {"terms": {}})
    terms = glossary.get("terms", {})

    if not isinstance(terms, dict) or not terms:
        return "No business glossary terms reported."

    lines = []
    for term, payload in sorted(terms.items()):
        if not isinstance(payload, dict):
            continue
        maps_to = payload.get("maps_to", "")
        description = payload.get("description", "")
        lines.append(f"- {term} -> {maps_to} ({description})")

    return "\n".join(lines)


def load_few_shot_examples() -> list[dict[str, str]]:
    examples = _load_json(FEW_SHOT_PATH, [])

    if not isinstance(examples, list):
        return []

    clean_examples: list[dict[str, str]] = []
    for example in examples:
        if not isinstance(example, dict):
            continue
        question = str(example.get("question", "")).strip()
        dax = str(example.get("dax", "")).strip()
        intent = str(example.get("intent", "")).strip()

        if question and dax:
            clean_examples.append(
                {
                    "question": question,
                    "intent": intent,
                    "dax": dax,
                }
            )

    return clean_examples


def build_prompt_context(question: str, candidate_dax: str | None = None) -> dict[str, Any]:
    clean_question = question.strip()
    schema_summary = build_schema_summary()
    glossary_summary = build_glossary_summary()
    examples = load_few_shot_examples()

    few_shot_text_parts = []
    for index, example in enumerate(examples, start=1):
        few_shot_text_parts.append(
            "\n".join(
                [
                    f"Example {index}",
                    f"Question: {example['question']}",
                    f"Intent: {example['intent']}",
                    "DAX:",
                    example["dax"],
                ]
            )
        )

    few_shot_text = "\n\n".join(few_shot_text_parts)

    system_prompt = "\n".join(
        [
            "You are a Power BI DAX query generator.",
            "Your job is to translate business questions into safe DAX queries.",
            "You must only use the provided semantic model schema.",
            "You must follow the strict output rules exactly.",
        ]
    )

    user_prompt_parts = [
        "USER QUESTION:",
        clean_question,
        "",
        "STRICT OUTPUT RULES:",
        "\n".join(f"- {rule}" for rule in STRICT_OUTPUT_RULES),
        "",
        "SEMANTIC MODEL SCHEMA:",
        schema_summary,
        "",
        "BUSINESS GLOSSARY:",
        glossary_summary,
        "",
        "FEW-SHOT EXAMPLES:",
        few_shot_text if few_shot_text else "No few-shot examples provided.",
    ]

    if candidate_dax:
        user_prompt_parts.extend(
            [
                "",
                "CANDIDATE DAX TO IMPROVE OR VALIDATE:",
                candidate_dax.strip(),
            ]
        )

    user_prompt_parts.extend(
        [
            "",
            "Return only the final DAX query.",
        ]
    )

    return {
        "question": clean_question,
        "system_prompt": system_prompt,
        "user_prompt": "\n".join(user_prompt_parts).strip(),
        "schema_summary": schema_summary,
        "glossary_summary": glossary_summary,
        "few_shot_examples": examples,
        "strict_output_rules": STRICT_OUTPUT_RULES,
        "candidate_dax": candidate_dax,
    }
