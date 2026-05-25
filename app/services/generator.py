from __future__ import annotations

import json
import os
import re
import string
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_CARD_PATH = PROJECT_ROOT / "schema" / "model_card.json"
LIMITS_PATH = PROJECT_ROOT / "schema" / "execute_limits.json"
GLOSSARY_PATH = PROJECT_ROOT / "schema" / "business_glossary.json"


# Hand-curated business-term synonyms used by the deterministic fallback so a
# user typing "revenue", "profit", or "AOV" still hits a real intent. The
# generator extends this set with any term from `schema/business_glossary.json`
# whose mapping resolves to a known intent keyword.
_BUILTIN_SYNONYMS: dict[str, str] = {
    "revenue": "sales",
    "turnover": "sales",
    "topline": "sales",
    "top line": "sales",
    "profit": "gross margin",
    "gross profit": "gross margin",
    "margin %": "gross margin %",
    "aov": "average order value",
    "avg order value": "average order value",
    "buyers": "customer",
    "shoppers": "customer",
}


GENERATION_MODE_LLM = "llm"
GENERATION_MODE_DETERMINISTIC = "deterministic_fallback"
GENERATION_MODE_UNSUPPORTED = "unsupported"

UNSUPPORTED_MESSAGE = (
    "This question is outside the currently supported scope. "
    "Try one of the example questions, or rephrase using known fields and measures "
    "(for example: sales, gross margin, category, region, customer, store, year, month)."
)

UNSUPPORTED_INTENT = "unsupported_question"


def _load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _load_glossary_synonyms() -> dict[str, str]:
    """Map glossary terms (lowercased) to deterministic-generator keywords.

    The keywords are the same tokens our `if "..." in q:` branches look for,
    so adding a glossary entry like ``"top line" -> [Total Sales]`` lets the
    deterministic path recognise it without changing every branch.
    """
    if not GLOSSARY_PATH.exists():
        return dict(_BUILTIN_SYNONYMS)

    try:
        data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return dict(_BUILTIN_SYNONYMS)

    terms = data.get("terms", {}) if isinstance(data, dict) else {}
    mapping = dict(_BUILTIN_SYNONYMS)

    measure_to_keyword = {
        "[total sales]": "sales",
        "[total quantity]": "quantity",
        "[total cost]": "cost",
        "[gross margin]": "gross margin",
        "[gross margin %]": "gross margin",
        "[sales yoy %]": "year over year",
        "[sales ytd]": "ytd",
        "[avg order value]": "average order value",
        "[customer count]": "customer",
    }

    if isinstance(terms, dict):
        for term, payload in terms.items():
            if not isinstance(term, str):
                continue
            if not isinstance(payload, dict):
                continue
            maps_to = str(payload.get("maps_to", "")).strip().lower()
            keyword = measure_to_keyword.get(maps_to)
            if not keyword:
                continue
            mapping.setdefault(term.lower(), keyword)

    return mapping


_GLOSSARY_SYNONYMS_CACHE: dict[str, str] | None = None


def _glossary_synonyms() -> dict[str, str]:
    global _GLOSSARY_SYNONYMS_CACHE
    if _GLOSSARY_SYNONYMS_CACHE is None:
        _GLOSSARY_SYNONYMS_CACHE = _load_glossary_synonyms()
    return _GLOSSARY_SYNONYMS_CACHE


def _apply_glossary_synonyms(question: str) -> str:
    text = question
    for term, keyword in sorted(_glossary_synonyms().items(), key=lambda kv: -len(kv[0])):
        if term in text:
            text = text.replace(term, keyword)
    return text


def _normalise_question(question: str) -> str:
    compact = question.strip().lower()
    compact = compact.translate(str.maketrans({ch: " " for ch in string.punctuation if ch != "%"}))
    compact = re.sub(r"\s+", " ", compact)
    compact = _apply_glossary_synonyms(compact)
    return compact.strip()


def _extract_tables() -> dict[str, list[str]]:
    model_card = _load_json(MODEL_CARD_PATH, {"tables": {}})
    raw_tables = model_card.get("tables", {})
    tables: dict[str, list[str]] = {}

    if isinstance(raw_tables, dict):
        for table_name, payload in raw_tables.items():
            columns = payload.get("columns", []) if isinstance(payload, dict) else payload
            tables[str(table_name)] = [
                str(col["name"] if isinstance(col, dict) and "name" in col else col)
                for col in columns
                if isinstance(col, (str, dict))
            ]

    if isinstance(raw_tables, list):
        for payload in raw_tables:
            if not isinstance(payload, dict) or "name" not in payload:
                continue
            columns = payload.get("columns", [])
            tables[str(payload["name"])] = [
                str(col["name"] if isinstance(col, dict) and "name" in col else col)
                for col in columns
                if isinstance(col, (str, dict))
            ]

    return tables


def _column_ref(table: str, column: str) -> str:
    return f"'{table}'[{column}]"


def _find_column(preferred_tables: list[str], preferred_columns: list[str], fallback: str) -> str:
    tables = _extract_tables()
    table_lookup = {table.lower(): table for table in tables}

    for preferred_table in preferred_tables:
        actual_table = table_lookup.get(preferred_table.lower())
        if not actual_table:
            continue

        column_lookup = {column.lower(): column for column in tables[actual_table]}
        for preferred_column in preferred_columns:
            actual_column = column_lookup.get(preferred_column.lower())
            if actual_column:
                return _column_ref(actual_table, actual_column)

    for table, columns in tables.items():
        column_lookup = {column.lower(): column for column in columns}
        for preferred_column in preferred_columns:
            actual_column = column_lookup.get(preferred_column.lower())
            if actual_column:
                return _column_ref(table, actual_column)

    return fallback


def _top_n(question: str) -> int:
    limits = _load_json(LIMITS_PATH, {"default_top_n": 20, "max_top_n": 100})
    default_top_n = int(limits.get("default_top_n", 20))
    max_top_n = int(limits.get("max_top_n", 100))

    match = re.search(r"\b(?:top|bottom)\s+(\d+)\b", question)
    if not match:
        return default_top_n

    return max(1, min(int(match.group(1)), max_top_n))


def _year(question: str, default: int = 2023) -> int:
    match = re.search(r"\b(20\d{2})\b", question)
    return int(match.group(1)) if match else default


def _columns() -> dict[str, str]:
    return {
        "category": _find_column(["Product"], ["Category"], "'Product'[Category]"),
        "product": _find_column(["Product"], ["ProductName", "Product Name", "Name", "Product"], "'Product'[ProductName]"),
        "store": _find_column(["Store"], ["StoreName", "Store Name", "Name", "Store"], "'Store'[StoreName]"),
        "region": _find_column(["Store", "Customer"], ["Region", "Country", "State", "City", "StoreName"], "'Store'[StoreName]"),
        "customer": _find_column(["Customer"], ["CustomerName", "Customer Name", "Name", "CustomerKey"], "'Customer'[CustomerKey]"),
        "year": _find_column(["Date"], ["Year", "CalendarYear"], "'Date'[Year]"),
        "quarter": _find_column(["Date"], ["Quarter", "CalendarQuarter", "QuarterName"], "'Date'[Quarter]"),
        "month_number": _find_column(["Date"], ["MonthNumber", "Month Number", "MonthNo", "Month"], "'Date'[Month]"),
        "month_name": _find_column(["Date"], ["MonthName", "Month Name", "Month"], "'Date'[MonthName]"),
    }


def _result(
    *,
    question: str,
    dax: str,
    intent: str,
    confidence: float,
    matched_terms: list[str],
    warnings: list[str] | None = None,
    generation_mode: str = GENERATION_MODE_DETERMINISTIC,
    supported: bool = True,
    llm_attempted: bool = False,
    llm_error_type: str | None = None,
    llm_error_message_safe: str | None = None,
    fallback_reason: str | None = None,
) -> dict[str, Any]:
    return {
        "question": question,
        "dax": dax.strip(),
        "intent": intent,
        "confidence": confidence,
        "matched_terms": matched_terms,
        "warnings": warnings or [],
        "generation_mode": generation_mode,
        "supported": supported,
        "llm_attempted": llm_attempted,
        "llm_error_type": llm_error_type,
        "llm_error_message_safe": llm_error_message_safe,
        "fallback_reason": fallback_reason,
    }


def generate_dax_deterministic(question: str) -> dict[str, Any]:
    """Rule-based deterministic generator.

    Used as a safe fallback when no LLM provider is configured. Returns an
    explicit unsupported result when no intent matches, so the pipeline can
    surface a clear "out of scope" message instead of silently answering with
    Total Sales.
    """
    original_question = question.strip()
    q = _normalise_question(question)
    cols = _columns()
    n = _top_n(q)
    year = _year(q)

    if not q:
        return _result(
            question=original_question,
            intent="fallback_total_sales",
            confidence=0.2,
            matched_terms=[],
            warnings=["Empty question. Returned a safe default total sales query."],
            dax='EVALUATE\nROW("Total Sales", [Total Sales])',
        )

    if ("gross margin" in q or "margin" in q) and "category" in q:
        return _result(
            question=original_question,
            intent="gross_margin_percent_by_category",
            confidence=0.94,
            matched_terms=["gross margin", "category"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["category"]},
    "Gross Margin %", [Gross Margin %]
)
ORDER BY [Gross Margin %] DESC
""",
        )

    if ("average order value" in q or "aov" in q) and ("region" in q or "store" in q):
        group_col = cols["region"] if "region" in q else cols["store"]
        return _result(
            question=original_question,
            intent="average_order_value_by_region_or_store",
            confidence=0.92,
            matched_terms=["average order value", "region/store"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {group_col},
    "Avg Order Value", [Avg Order Value]
)
ORDER BY [Avg Order Value] DESC
""",
        )

    if "average sales per customer" in q or "sales per customer" in q:
        return _result(
            question=original_question,
            intent="average_sales_per_customer",
            confidence=0.88,
            matched_terms=["sales per customer"],
            dax="""
EVALUATE
ROW(
    "Average Sales per Customer", DIVIDE([Total Sales], [Customer Count])
)
""",
        )

    if "customer" in q and ("count" in q or "number" in q or "distinct" in q):
        return _result(
            question=original_question,
            intent="customer_count",
            confidence=0.95,
            matched_terms=["customer", "count"],
            dax='EVALUATE\nROW("Customer Count", [Customer Count])',
        )

    if "top" in q and "customer" in q:
        return _result(
            question=original_question,
            intent="top_customers_by_sales",
            confidence=0.94,
            matched_terms=["top", "customers", "sales"],
            dax=f"""
EVALUATE
TOPN(
    {n},
    SUMMARIZECOLUMNS(
        {cols["customer"]},
        "Total Sales", [Total Sales]
    ),
    [Total Sales], DESC
)
ORDER BY [Total Sales] DESC
""",
        )

    if "bottom" in q and "product" in q:
        return _result(
            question=original_question,
            intent="bottom_products_by_sales",
            confidence=0.94,
            matched_terms=["bottom", "products", "sales"],
            dax=f"""
EVALUATE
TOPN(
    {n},
    SUMMARIZECOLUMNS(
        {cols["product"]},
        "Total Sales", [Total Sales]
    ),
    [Total Sales], ASC
)
ORDER BY [Total Sales] ASC
""",
        )

    if "top" in q and "product" in q and "quantity" in q:
        return _result(
            question=original_question,
            intent="top_products_by_quantity",
            confidence=0.94,
            matched_terms=["top", "products", "quantity"],
            dax=f"""
EVALUATE
TOPN(
    {n},
    SUMMARIZECOLUMNS(
        {cols["product"]},
        "Total Quantity", [Total Quantity]
    ),
    [Total Quantity], DESC
)
ORDER BY [Total Quantity] DESC
""",
        )

    if "highest" in q and "month" in q:
        return _result(
            question=original_question,
            intent="highest_sales_month",
            confidence=0.9,
            matched_terms=["highest", "month", "sales"],
            dax=f"""
EVALUATE
TOPN(
    1,
    SUMMARIZECOLUMNS(
        {cols["year"]},
        {cols["month_number"]},
        {cols["month_name"]},
        "Total Sales", [Total Sales]
    ),
    [Total Sales], DESC
)
ORDER BY [Total Sales] DESC
""",
        )

    if "ytd" in q or "year to date" in q:
        return _result(
            question=original_question,
            intent="sales_ytd",
            confidence=0.9,
            matched_terms=["ytd"],
            dax='EVALUATE\nROW("Sales YTD", [Sales YTD])',
        )

    if ("monthly" in q or "month" in q) and ("trend" in q or "sales" in q):
        return _result(
            question=original_question,
            intent="monthly_sales_trend",
            confidence=0.9,
            matched_terms=["monthly", "sales"],
            dax=f"""
EVALUATE
FILTER(
    SUMMARIZECOLUMNS(
        {cols["year"]},
        {cols["month_number"]},
        {cols["month_name"]},
        "Total Sales", [Total Sales]
    ),
    {cols["year"]} = {year}
)
ORDER BY {cols["month_number"]}
""",
        )

    if "quarter" in q or "quarterly" in q:
        return _result(
            question=original_question,
            intent="quarterly_sales",
            confidence=0.9,
            matched_terms=["quarterly", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["year"]},
    {cols["quarter"]},
    "Total Sales", [Total Sales]
)
ORDER BY {cols["year"]}, {cols["quarter"]}
""",
        )

    if "year over year" in q or "yoy" in q:
        return _result(
            question=original_question,
            intent="sales_yoy_percent",
            confidence=0.93,
            matched_terms=["year over year"],
            dax='EVALUATE\nROW("Sales YoY %", [Sales YoY %])',
        )

    if "this year vs last year" in q or "vs last year" in q or "last year" in q:
        return _result(
            question=original_question,
            intent="compare_this_year_vs_last_year",
            confidence=0.88,
            matched_terms=["this year", "last year"],
            dax="""
EVALUATE
ROW(
    "Total Sales", [Total Sales],
    "Sales LY", [Sales LY],
    "Sales YoY %", [Sales YoY %]
)
""",
        )


    if "contribution" in q and "category" in q:
        return _result(
            question=original_question,
            intent="sales_contribution_by_category",
            confidence=0.86,
            matched_terms=["contribution", "category"],
            dax=f"""
EVALUATE
ADDCOLUMNS(
    SUMMARIZECOLUMNS(
        {cols["category"]},
        "Total Sales", [Total Sales]
    ),
    "Sales Contribution %", DIVIDE([Total Sales], CALCULATE([Total Sales], ALL({cols["category"]})))
)
ORDER BY [Total Sales] DESC
""",
        )

    if "category" in q and "region" in q:
        return _result(
            question=original_question,
            intent="sales_by_category_and_region",
            confidence=0.9,
            matched_terms=["category", "region"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["category"]},
    {cols["region"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "category" in q:
        return _result(
            question=original_question,
            intent="sales_by_category",
            confidence=0.95,
            matched_terms=["category", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["category"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "region" in q:
        return _result(
            question=original_question,
            intent="sales_by_region",
            confidence=0.9,
            matched_terms=["region", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["region"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "store" in q:
        return _result(
            question=original_question,
            intent="sales_by_store",
            confidence=0.9,
            matched_terms=["store", "sales"],
            dax=f"""
EVALUATE
SUMMARIZECOLUMNS(
    {cols["store"]},
    "Total Sales", [Total Sales]
)
ORDER BY [Total Sales] DESC
""",
        )

    if "gross margin" in q or "profit" in q:
        return _result(
            question=original_question,
            intent="gross_margin",
            confidence=0.85,
            matched_terms=["gross margin/profit"],
            dax='EVALUATE\nROW("Gross Margin", [Gross Margin])',
        )

    if "quantity" in q:
        return _result(
            question=original_question,
            intent="total_quantity",
            confidence=0.85,
            matched_terms=["quantity"],
            dax='EVALUATE\nROW("Total Quantity", [Total Quantity])',
        )

    if "sales" in q or "revenue" in q:
        return _result(
            question=original_question,
            intent="total_sales",
            confidence=0.9,
            matched_terms=["sales/revenue"],
            dax='EVALUATE\nROW("Total Sales", [Total Sales])',
        )

    return _result(
        question=original_question,
        intent=UNSUPPORTED_INTENT,
        confidence=0.0,
        matched_terms=[],
        warnings=[UNSUPPORTED_MESSAGE],
        dax="",
        generation_mode=GENERATION_MODE_UNSUPPORTED,
        supported=False,
    )


def _llm_result_payload(
    *,
    question: str,
    dax: str,
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    return _result(
        question=question,
        dax=dax,
        intent="llm_generated",
        confidence=0.75,
        matched_terms=["llm"],
        warnings=warnings,
        generation_mode=GENERATION_MODE_LLM,
        supported=True,
        llm_attempted=True,
    )


def _llm_unsupported_payload(question: str, reason: str) -> dict[str, Any]:
    return _result(
        question=question,
        dax="",
        intent=UNSUPPORTED_INTENT,
        confidence=0.0,
        matched_terms=[],
        warnings=[UNSUPPORTED_MESSAGE, reason],
        generation_mode=GENERATION_MODE_UNSUPPORTED,
        supported=False,
    )


def _llm_explicitly_disabled() -> bool:
    flag = (os.getenv("USE_LLM_GENERATOR") or "").strip().lower()
    return flag in {"0", "false", "no", "off"}


def _safe_error_message(exc: Exception) -> str:
    """Return a message safe for API responses — no secrets, keys, or tokens."""
    raw = str(exc)
    # Strip anything that looks like a key/token value
    sanitised = re.sub(r"(sk-[A-Za-z0-9_\-]+)", "[REDACTED_KEY]", raw)
    sanitised = re.sub(r"(api[_-]?key\s*[=:]\s*)\S+", r"\1[REDACTED]", sanitised, flags=re.IGNORECASE)
    # Truncate very long messages
    if len(sanitised) > 300:
        sanitised = sanitised[:300] + "…"
    return sanitised


def generate_dax(question: str) -> dict[str, Any]:
    """Public entry point. Picks the LLM generator when configured, otherwise
    falls back to the deterministic rule generator. Surfaces an explicit
    unsupported result rather than silently answering with Total Sales.

    Always populates diagnostic fields:
      - llm_attempted: whether the LLM path was tried
      - llm_error_type: exception class name if LLM failed
      - llm_error_message_safe: sanitised error (no secrets)
      - fallback_reason: human-readable reason for fallback
    """
    original_question = (question or "").strip()
    if not original_question:
        return _result(
            question=original_question,
            intent=UNSUPPORTED_INTENT,
            confidence=0.0,
            matched_terms=[],
            warnings=["Empty question received."],
            dax="",
            generation_mode=GENERATION_MODE_UNSUPPORTED,
            supported=False,
        )

    # --- Determine whether to try the LLM path ---
    if _llm_explicitly_disabled():
        deterministic = generate_dax_deterministic(original_question)
        deterministic["llm_attempted"] = False
        deterministic["fallback_reason"] = "USE_LLM_GENERATOR is explicitly disabled"
        return deterministic

    # Try to import LLM interface
    try:
        from app.services.llm_interface import (
            LlmCallError,
            LlmNotConfiguredError,
            generate_dax_via_llm,
            is_llm_enabled,
        )
    except ImportError as exc:
        deterministic = generate_dax_deterministic(original_question)
        deterministic["llm_attempted"] = False
        deterministic["llm_error_type"] = "ImportError"
        deterministic["llm_error_message_safe"] = _safe_error_message(exc)
        deterministic["fallback_reason"] = "llm_interface module could not be imported"
        return deterministic

    # Check if LLM is enabled via env configuration
    if not is_llm_enabled():
        deterministic = generate_dax_deterministic(original_question)
        deterministic["llm_attempted"] = False
        deterministic["fallback_reason"] = (
            "LLM not enabled: check USE_LLM_GENERATOR, LLM_PROVIDER, "
            "and the corresponding API key environment variables"
        )
        return deterministic

    # --- LLM is enabled — attempt generation ---
    try:
        dax = generate_dax_via_llm(original_question)
        return _llm_result_payload(question=original_question, dax=dax)

    except LlmNotConfiguredError as exc:
        deterministic = generate_dax_deterministic(original_question)
        deterministic["llm_attempted"] = True
        deterministic["llm_error_type"] = "LlmNotConfiguredError"
        deterministic["llm_error_message_safe"] = _safe_error_message(exc)
        deterministic["fallback_reason"] = f"LLM not configured at call time: {_safe_error_message(exc)}"
        deterministic.setdefault("warnings", []).append(
            f"LLM was enabled but not configured: {_safe_error_message(exc)}"
        )
        return deterministic

    except LlmCallError as exc:
        deterministic = generate_dax_deterministic(original_question)
        deterministic["llm_attempted"] = True
        deterministic["llm_error_type"] = "LlmCallError"
        deterministic["llm_error_message_safe"] = _safe_error_message(exc)
        deterministic["fallback_reason"] = f"LLM call failed: {_safe_error_message(exc)}"
        deterministic.setdefault("warnings", []).append(
            f"LLM generation failed, used deterministic fallback: {_safe_error_message(exc)}"
        )
        return deterministic

    except Exception as exc:  # pragma: no cover - unexpected provider errors
        deterministic = generate_dax_deterministic(original_question)
        deterministic["llm_attempted"] = True
        deterministic["llm_error_type"] = type(exc).__name__
        deterministic["llm_error_message_safe"] = _safe_error_message(exc)
        deterministic["fallback_reason"] = f"Unexpected LLM error ({type(exc).__name__}): {_safe_error_message(exc)}"
        deterministic.setdefault("warnings", []).append(
            f"Unexpected LLM error, used deterministic fallback: {_safe_error_message(exc)}"
        )
        return deterministic
