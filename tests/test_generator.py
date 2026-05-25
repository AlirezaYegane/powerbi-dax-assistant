from __future__ import annotations

from unittest.mock import patch

from app.services.generator import generate_dax


DEMO_QUESTIONS = [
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


# ---------------------------------------------------------------------------
# Deterministic path tests — force LLM OFF so these never hit a real provider
# ---------------------------------------------------------------------------

@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generator_returns_single_evaluate_query_for_demo_questions() -> None:
    for question in DEMO_QUESTIONS:
        result = generate_dax(question)
        dax = result["dax"]

        assert result["question"] == question
        assert result["intent"]
        assert isinstance(result["confidence"], float)
        assert dax.startswith("EVALUATE")
        assert "```" not in dax
        assert "DEFINE MEASURE" not in dax.upper()
        assert dax.upper().count("EVALUATE") == 1


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generator_maps_revenue_to_total_sales() -> None:
    result = generate_dax("What is our revenue?")
    assert result["intent"] == "total_sales"
    assert "[Total Sales]" in result["dax"]


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generator_supports_top_n_customers() -> None:
    result = generate_dax("Top 10 customers by sales")
    dax = result["dax"]

    assert result["intent"] == "top_customers_by_sales"
    assert "TOPN(" in dax
    assert "10" in dax
    assert "[Total Sales]" in dax


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generator_supports_category_region_matrix() -> None:
    result = generate_dax("Sales by category and region")
    dax = result["dax"]

    assert result["intent"] == "sales_by_category_and_region"
    assert "'Product'[Category]" in dax
    assert "[Total Sales]" in dax


def test_generator_empty_question_returns_unsupported_not_silent_total_sales() -> None:
    result = generate_dax("   ")

    assert result["intent"] == "unsupported_question"
    assert result["supported"] is False
    assert result["generation_mode"] == "unsupported"
    assert result["confidence"] == 0.0
    assert result["dax"] == ""


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generator_unsupported_question_does_not_pretend_to_answer() -> None:
    result = generate_dax("How is the weather in Mars today?")

    assert result["intent"] == "unsupported_question"
    assert result["supported"] is False
    assert result["generation_mode"] == "unsupported"
    assert result["dax"] == ""
    assert "Total Sales" not in result["dax"]


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generator_marks_deterministic_mode_when_llm_disabled() -> None:
    result = generate_dax("Total sales overall")
    assert result["generation_mode"] == "deterministic_fallback"
    assert result["supported"] is True
    assert result["llm_attempted"] is False
    assert result["fallback_reason"] == "USE_LLM_GENERATOR is explicitly disabled"


# ---------------------------------------------------------------------------
# LLM path tests — mock the LLM so no real calls are made
# ---------------------------------------------------------------------------

def test_generator_uses_llm_when_enabled_and_marks_mode_llm() -> None:
    fake_dax = (
        'EVALUATE\nSUMMARIZECOLUMNS(\n    \'Store\'[Region],\n    "Total Sales", [Total Sales]\n)\nORDER BY [Total Sales] DESC'
    )
    with patch("app.services.llm_interface.is_llm_enabled", return_value=True), patch(
        "app.services.llm_interface.generate_dax_via_llm", return_value=fake_dax
    ):
        result = generate_dax("Show me sales broken down by region")

    assert result["generation_mode"] == "llm"
    assert result["supported"] is True
    assert result["dax"].startswith("EVALUATE")
    assert "'Store'[Region]" in result["dax"]
    # Diagnostic fields
    assert result["llm_attempted"] is True
    assert result["llm_error_type"] is None
    assert result["llm_error_message_safe"] is None
    assert result["fallback_reason"] is None


@patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"})
def test_generator_uses_glossary_synonyms_in_deterministic_path() -> None:
    revenue = generate_dax("Show me total revenue overall")
    assert revenue["intent"] == "total_sales"
    assert "[Total Sales]" in revenue["dax"]

    profit = generate_dax("What is our gross profit?")
    assert profit["intent"] == "gross_margin"
    assert "[Gross Margin]" in profit["dax"]

    aov = generate_dax("AOV by region")
    assert aov["intent"] == "average_order_value_by_region_or_store"
    assert "[Avg Order Value]" in aov["dax"]


def test_generator_falls_back_to_deterministic_when_llm_call_fails() -> None:
    from app.services.llm_interface import LlmCallError

    with patch("app.services.llm_interface.is_llm_enabled", return_value=True), patch(
        "app.services.llm_interface.generate_dax_via_llm",
        side_effect=LlmCallError("provider down"),
    ):
        result = generate_dax("Total sales overall")

    assert result["generation_mode"] == "deterministic_fallback"
    assert result["intent"] == "total_sales"
    assert any("LLM generation failed" in w for w in result.get("warnings", []))
    # Diagnostic fields
    assert result["llm_attempted"] is True
    assert result["llm_error_type"] == "LlmCallError"
    assert result["llm_error_message_safe"] is not None
    assert "provider down" in result["llm_error_message_safe"]
    assert result["fallback_reason"] is not None
    assert "LLM call failed" in result["fallback_reason"]


# ---------------------------------------------------------------------------
# NEW TESTS — LLM diagnostic fields (requirement 8)
# ---------------------------------------------------------------------------


def test_llm_success_returns_generation_mode_llm_with_diagnostics() -> None:
    """Mocked successful OpenAI provider returns generation_mode=llm."""
    fake_dax = 'EVALUATE\nROW("Total Sales", [Total Sales])'
    with patch("app.services.llm_interface.is_llm_enabled", return_value=True), patch(
        "app.services.llm_interface.generate_dax_via_llm", return_value=fake_dax
    ):
        result = generate_dax("Show me revenue by category")

    assert result["generation_mode"] == "llm"
    assert result["llm_attempted"] is True
    assert result["llm_error_type"] is None
    assert result["llm_error_message_safe"] is None
    assert result["fallback_reason"] is None
    assert result["supported"] is True


def test_missing_api_key_returns_deterministic_fallback_with_reason() -> None:
    """Missing API key returns deterministic_fallback with fallback_reason."""
    with patch.dict("os.environ", {
        "USE_LLM_GENERATOR": "true",
        "LLM_PROVIDER": "openai",
        "OPENAI_API_KEY": "",
    }, clear=False):
        result = generate_dax("Total sales overall")

    assert result["generation_mode"] == "deterministic_fallback"
    assert result["llm_attempted"] is False
    assert result["fallback_reason"] is not None
    assert len(result["fallback_reason"]) > 0


def test_provider_exception_returns_deterministic_fallback_with_safe_error() -> None:
    """Provider exception returns deterministic_fallback with safe llm_error_type."""
    from app.services.llm_interface import LlmCallError

    with patch("app.services.llm_interface.is_llm_enabled", return_value=True), patch(
        "app.services.llm_interface.generate_dax_via_llm",
        side_effect=LlmCallError("Connection timeout to api.openai.com"),
    ):
        result = generate_dax("Compare gross profit across regions")

    assert result["generation_mode"] == "deterministic_fallback"
    assert result["llm_attempted"] is True
    assert result["llm_error_type"] == "LlmCallError"
    assert result["llm_error_message_safe"] is not None
    assert "Connection timeout" in result["llm_error_message_safe"]
    assert result["fallback_reason"] is not None
    assert "LLM call failed" in result["fallback_reason"]
    # Verify no secret values leaked
    assert "sk-" not in result.get("llm_error_message_safe", "")


def test_llm_not_configured_error_returns_fallback_with_reason() -> None:
    """LlmNotConfiguredError surfaces reason while using deterministic fallback."""
    from app.services.llm_interface import LlmNotConfiguredError

    with patch("app.services.llm_interface.is_llm_enabled", return_value=True), patch(
        "app.services.llm_interface.generate_dax_via_llm",
        side_effect=LlmNotConfiguredError("OPENAI_API_KEY is not set."),
    ):
        result = generate_dax("Which store had the weakest sales performance?")

    assert result["generation_mode"] == "deterministic_fallback"
    assert result["llm_attempted"] is True
    assert result["llm_error_type"] == "LlmNotConfiguredError"
    assert result["fallback_reason"] is not None
    assert "not configured" in result["fallback_reason"].lower()


def test_llm_explicitly_disabled_returns_fallback_reason() -> None:
    """When USE_LLM_GENERATOR=false, fallback_reason explains why."""
    with patch.dict("os.environ", {"USE_LLM_GENERATOR": "false"}, clear=False):
        result = generate_dax("Total sales overall")

    assert result["generation_mode"] == "deterministic_fallback"
    assert result["llm_attempted"] is False
    assert result["fallback_reason"] == "USE_LLM_GENERATOR is explicitly disabled"


def test_diagnostic_fields_present_in_all_results() -> None:
    """Every result dict from generate_dax must have the diagnostic fields."""
    # Use empty question which takes a special path
    result = generate_dax("   ")
    assert "llm_attempted" in result
    assert "llm_error_type" in result
    assert "llm_error_message_safe" in result
    assert "fallback_reason" in result


def test_safe_error_message_redacts_api_keys() -> None:
    """_safe_error_message must redact API keys."""
    from app.services.generator import _safe_error_message

    exc = Exception("Failed with key sk-proj-abc123XYZ for api_key=secret123")
    msg = _safe_error_message(exc)
    assert "sk-proj-abc123XYZ" not in msg
    assert "[REDACTED_KEY]" in msg
