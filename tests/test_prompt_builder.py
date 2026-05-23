from __future__ import annotations

import pytest

from app.services.llm_interface import build_llm_request, extract_dax_from_llm_text
from app.services.prompt_builder import build_prompt_context, build_schema_summary


def test_schema_summary_contains_core_model_terms() -> None:
    summary = build_schema_summary()

    assert "TABLES AND COLUMNS" in summary
    assert "MEASURES" in summary
    assert "Product" in summary
    assert "Total Sales" in summary


def test_prompt_context_contains_guardrails_and_question() -> None:
    context = build_prompt_context("Total sales by product category")

    assert context["question"] == "Total sales by product category"
    assert "Power BI DAX query generator" in context["system_prompt"]
    assert "STRICT OUTPUT RULES" in context["user_prompt"]
    assert "Return only one DAX query" in context["user_prompt"]
    assert "The query must start with EVALUATE" in context["user_prompt"]
    assert "Total sales by product category" in context["user_prompt"]
    assert context["few_shot_examples"]


def test_prompt_context_can_include_candidate_dax() -> None:
    candidate = "EVALUATE\nROW(\"Total Sales\", [Total Sales])"
    context = build_prompt_context("Improve this query", candidate_dax=candidate)

    assert context["candidate_dax"] == candidate
    assert "CANDIDATE DAX TO IMPROVE OR VALIDATE" in context["user_prompt"]
    assert candidate in context["user_prompt"]


def test_build_llm_request_delegates_to_prompt_context() -> None:
    request = build_llm_request("What is revenue by category?")

    assert request["question"] == "What is revenue by category?"
    assert "BUSINESS GLOSSARY" in request["user_prompt"]
    assert "revenue" in request["user_prompt"]


def test_extract_dax_from_plain_llm_text() -> None:
    text = "EVALUATE\nROW(\"Total Sales\", [Total Sales])"

    assert extract_dax_from_llm_text(text) == text


def test_extract_dax_from_markdown_fence() -> None:
    text = """```dax
EVALUATE
ROW("Total Sales", [Total Sales])
```"""

    dax = extract_dax_from_llm_text(text)

    assert dax.startswith("EVALUATE")
    assert "```" not in dax


def test_extract_dax_rejects_non_dax_output() -> None:
    with pytest.raises(ValueError):
        extract_dax_from_llm_text("Here is an explanation but no query.")
