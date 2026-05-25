"""Streamlit UI for the Power BI DAX Assistant.

This file is intentionally one module so the demo stays simple to inspect.
The design system is encoded in a single CSS block at the top of the page.

Public helpers re-exported for tests: result_to_dataframe, validation_badge,
validation_badge_markup, EXAMPLE_QUESTIONS, QUESTION_GROUPS,
discover_powerbi_screenshots, format_number.
"""
from __future__ import annotations

import io
import os
from html import escape
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import requests
import streamlit as st


# ---------------------------------------------------------------------------
# Constants / session keys
# ---------------------------------------------------------------------------

APP_TITLE = "Power BI DAX Assistant"
APP_TAGLINE = "Ask the model. Get validated DAX, a live Power BI result, and an answer you can defend."

DEFAULT_API_BASE_URL = os.getenv("DAX_ASSISTANT_API_URL", "http://127.0.0.1:8001")
REQUEST_TIMEOUT_SECONDS = 75

SESSION_LAST_RESPONSE = "sales_assistant_last_response"
SESSION_LAST_ERROR = "sales_assistant_last_error"
SESSION_LAST_QUESTION = "sales_assistant_last_question"
SESSION_API_BASE_URL = "sales_assistant_api_base_url"
SESSION_DEMO_MODE = "sales_assistant_demo_mode"
SESSION_SELECTED_EXAMPLE = "sales_assistant_selected_example"


RECOMMENDED_QUESTIONS = [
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

# Backward-compatible aliases for tests.
EXAMPLE_QUESTIONS = RECOMMENDED_QUESTIONS

QUESTION_GROUPS = {
    "Executive overview": [
        "Total sales overall",
        "Year-over-year sales growth",
        "Sales YTD as of last month",
        "Compare this year vs last year total sales",
    ],
    "Sales performance": [
        "Total sales by product category",
        "Sales by region",
        "Monthly sales trend for 2023",
        "Quarterly sales for the last two years",
        "Sales contribution % by category",
        "Sales by category and region",
        "Highest sales month in 2023",
    ],
    "Margin and profitability": [
        "Gross margin % by category",
        "Which category has the highest margin %?",
    ],
    "Customer and order analysis": [
        "Top 10 customers by sales",
        "Number of distinct customers",
        "Average order value by region",
        "Average sales per customer",
    ],
    "Product and store analysis": [
        "Top 5 products by quantity sold",
        "Bottom 10 products by sales",
        "Sales by store",
    ],
}

DIMENSION_NUMERIC_COLUMNS = {
    "year", "monthnumber", "month number", "quarter", "quarternumber",
    "day", "daynumber",
}

METRIC_HINTS = (
    "sales", "margin", "quantity", "cost", "count", "value",
    "amount", "%", "profit", "revenue", "aov", "average",
)


# ---------------------------------------------------------------------------
# Theme / design system
# ---------------------------------------------------------------------------

def configure_page() -> None:
    st.set_page_config(
        page_title=APP_TITLE,
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )


def apply_enterprise_theme() -> None:
    """Single, intentional design system. Light theme, generous whitespace,
    one accent colour (indigo), one success colour, one warning, one error.
    The cards are quiet; the data is loud."""
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --ink-900: #0B1220;
    --ink-700: #1F2A44;
    --ink-500: #4B5874;
    --ink-300: #94A0BB;
    --line:    #E5E9F2;
    --line-2:  #EEF1F8;
    --bg:      #F7F8FB;
    --card:    #FFFFFF;

    --accent:        #4F46E5;     /* indigo 600 */
    --accent-soft:   #EEF0FF;     /* indigo 50  */
    --accent-line:   #D9DEFF;

    --success:       #047857;
    --success-soft:  #ECFDF5;
    --success-line:  #A7F3D0;

    --warning:       #B45309;
    --warning-soft:  #FFFBEB;
    --warning-line:  #FDE68A;

    --danger:        #B91C1C;
    --danger-soft:   #FEF2F2;
    --danger-line:   #FECACA;

    --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04), 0 1px 3px rgba(15, 23, 42, 0.03);
    --shadow-md: 0 6px 24px rgba(15, 23, 42, 0.05), 0 2px 6px rgba(15, 23, 42, 0.04);
}

html, body, [class*="css"], .stApp {
    font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif !important;
    color: var(--ink-700);
    background: var(--bg);
    letter-spacing: -0.005em;
}

code, pre, .stCode {
    font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace !important;
    font-size: 0.86rem;
}

.block-container {
    padding-top: 1.6rem;
    padding-bottom: 4rem;
    max-width: 1380px;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #FFFFFF 0%, #F7F8FB 100%);
    border-right: 1px solid var(--line);
}
section[data-testid="stSidebar"] .block-container {
    padding-top: 1.2rem;
}
section[data-testid="stSidebar"] h3 {
    font-size: 0.78rem !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-weight: 700;
    color: var(--ink-500);
    margin-bottom: 0.5rem;
}
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] .stCaption,
section[data-testid="stSidebar"] small {
    color: var(--ink-500);
    font-size: 0.86rem;
    line-height: 1.55;
}

/* Hero */
.dax-hero {
    background: linear-gradient(135deg, #FFFFFF 0%, #F7F8FB 60%, #EEF0FF 100%);
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 28px 32px;
    box-shadow: var(--shadow-md);
    margin-bottom: 18px;
    position: relative;
    overflow: hidden;
}
.dax-hero::after {
    content: "";
    position: absolute; right: -120px; top: -120px;
    width: 320px; height: 320px;
    background: radial-gradient(closest-side, rgba(79, 70, 229, 0.10), transparent 70%);
    pointer-events: none;
}
.dax-eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--accent);
    background: var(--accent-soft);
    border: 1px solid var(--accent-line);
    padding: 5px 11px;
    border-radius: 999px;
    margin-bottom: 14px;
}
.dax-hero-title {
    font-size: 2.05rem;
    line-height: 1.12;
    letter-spacing: -0.03em;
    font-weight: 800;
    color: var(--ink-900);
    margin: 0 0 8px 0;
}
.dax-hero-tagline {
    color: var(--ink-500);
    font-size: 1.02rem;
    line-height: 1.6;
    max-width: 740px;
    margin: 0;
}

/* Card primitives */
.dax-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 20px 22px;
    box-shadow: var(--shadow-sm);
}
.dax-card.tight { padding: 16px 18px; border-radius: 14px; }
.dax-card + .dax-card { margin-top: 14px; }

.dax-card-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 12px;
}
.dax-card-title {
    font-size: 0.84rem;
    font-weight: 700;
    color: var(--ink-900);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin: 0;
}
.dax-card-caption {
    color: var(--ink-500);
    font-size: 0.88rem;
    line-height: 1.55;
    margin: 0 0 12px 0;
}

/* KPI row */
.dax-kpi-row {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 10px;
}
.dax-kpi {
    background: var(--card);
    border: 1px solid var(--line-2);
    border-radius: 14px;
    padding: 14px 16px;
}
.dax-kpi-label {
    color: var(--ink-500);
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    font-weight: 600;
    margin-bottom: 4px;
}
.dax-kpi-value {
    font-size: 1.18rem;
    font-weight: 700;
    color: var(--ink-900);
    letter-spacing: -0.015em;
}
.dax-kpi-sub {
    color: var(--ink-300);
    font-size: 0.78rem;
    margin-top: 4px;
}

/* Badges (single source of truth) */
.dax-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 10px;
    border-radius: 999px;
    border: 1px solid transparent;
    font-size: 0.76rem;
    font-weight: 600;
    line-height: 1;
    white-space: nowrap;
    margin-right: 6px;
}
.dax-badge-success { color: var(--success); background: var(--success-soft); border-color: var(--success-line); }
.dax-badge-warning { color: var(--warning); background: var(--warning-soft); border-color: var(--warning-line); }
.dax-badge-error   { color: var(--danger);  background: var(--danger-soft);  border-color: var(--danger-line); }
.dax-badge-info    { color: var(--accent);  background: var(--accent-soft);  border-color: var(--accent-line); }
.dax-badge-neutral { color: var(--ink-500); background: #F3F5FA;             border-color: var(--line); }

.dax-badge-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }

/* Answer card */
.dax-answer {
    background: linear-gradient(180deg, #F8F9FE 0%, #FFFFFF 100%);
    border-left: 3px solid var(--accent);
    border-radius: 12px;
    padding: 16px 18px;
    color: var(--ink-700);
    font-size: 1rem;
    line-height: 1.65;
}

/* Empty / state cards */
.dax-state {
    border: 1px dashed var(--line);
    background: #FAFBFE;
    border-radius: 14px;
    padding: 28px 24px;
    text-align: center;
    color: var(--ink-500);
}
.dax-state-title {
    color: var(--ink-900);
    font-weight: 700;
    font-size: 1.02rem;
    margin-bottom: 6px;
}
.dax-error-state {
    border: 1px solid var(--danger-line);
    background: var(--danger-soft);
    color: var(--danger);
    border-radius: 14px;
    padding: 16px 18px;
    line-height: 1.55;
    font-size: 0.94rem;
}
.dax-unsupported {
    border: 1px solid var(--warning-line);
    background: var(--warning-soft);
    border-radius: 14px;
    padding: 18px 20px;
    color: var(--ink-700);
}
.dax-unsupported-title {
    color: var(--warning);
    font-weight: 700;
    font-size: 0.92rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 6px;
}

/* Buttons */
.stButton > button {
    background: var(--card) !important;
    color: var(--ink-700) !important;
    border: 1px solid var(--line) !important;
    border-radius: 999px !important;
    padding: 0.45rem 0.9rem !important;
    font-weight: 500 !important;
    font-size: 0.86rem !important;
    box-shadow: none !important;
    transition: border-color 0.15s, background 0.15s, transform 0.05s;
}
.stButton > button:hover {
    border-color: var(--accent-line) !important;
    background: var(--accent-soft) !important;
    color: var(--accent) !important;
}
.stButton > button:active { transform: translateY(1px); }
.stButton > button:focus { outline: none; box-shadow: 0 0 0 3px var(--accent-soft) !important; }

/* Primary action button (the Ask button) */
.dax-primary .stButton > button {
    background: var(--ink-900) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--ink-900) !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
    padding: 0.65rem 1.2rem !important;
}
.dax-primary .stButton > button:hover {
    background: #1A2440 !important;
    color: #FFFFFF !important;
    border-color: #1A2440 !important;
}

/* Form container */
div[data-testid="stForm"] {
    border: 1px solid var(--line) !important;
    background: var(--card) !important;
    border-radius: 18px !important;
    padding: 20px 22px !important;
    box-shadow: var(--shadow-sm) !important;
}

/* Textarea */
textarea, .stTextArea textarea {
    border-radius: 12px !important;
    border-color: var(--line) !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.98rem !important;
    color: var(--ink-700) !important;
    background: #FCFCFE !important;
}

/* DataFrame frame */
div[data-testid="stDataFrame"] {
    border-radius: 14px;
    overflow: hidden;
    border: 1px solid var(--line);
}

/* st.code block — premium DAX panel */
pre, .stCodeBlock, [data-testid="stCode"] {
    background: #0E1326 !important;
    border-radius: 14px !important;
    padding: 16px 18px !important;
    border: 1px solid #1B2240 !important;
    box-shadow: 0 6px 18px rgba(15, 23, 42, 0.18);
}
pre code, .stCodeBlock code {
    color: #E5E9F2 !important;
}

/* Expanders */
details[data-testid="stExpander"] {
    border: 1px solid var(--line) !important;
    background: var(--card) !important;
    border-radius: 12px !important;
    box-shadow: none !important;
}
details[data-testid="stExpander"] summary { font-weight: 500 !important; color: var(--ink-700) !important; }

/* Section divider */
.dax-rule { height: 1px; background: var(--line); margin: 18px 0; border: 0; }

/* Soft section caption */
.dax-section-cap {
    color: var(--ink-300);
    font-size: 0.78rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    font-weight: 600;
    margin: 22px 0 8px 0;
}

@media (max-width: 980px) {
    .dax-kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .dax-hero-title { font-size: 1.65rem; }
}
</style>
        """,
        unsafe_allow_html=True,
    )


def initialize_session_state() -> None:
    defaults = {
        SESSION_LAST_RESPONSE: None,
        SESSION_LAST_ERROR: None,
        SESSION_LAST_QUESTION: "",
        SESSION_API_BASE_URL: DEFAULT_API_BASE_URL,
        SESSION_DEMO_MODE: False,
        SESSION_SELECTED_EXAMPLE: "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


# ---------------------------------------------------------------------------
# Small utilities (kept stable for tests)
# ---------------------------------------------------------------------------

def safe_get(mapping: dict[str, Any] | None, key: str, default: Any = None) -> Any:
    if not isinstance(mapping, dict):
        return default
    return mapping.get(key, default)


def api_url(path: str) -> str:
    base_url = str(st.session_state.get(SESSION_API_BASE_URL, DEFAULT_API_BASE_URL)).rstrip("/")
    clean_path = path if path.startswith("/") else f"/{path}"
    return f"{base_url}{clean_path}"


def friendly_api_error(exc: Exception) -> str:
    message = str(exc)
    if "Connection refused" in message or "Max retries exceeded" in message:
        return (
            "The assistant backend is not reachable. Start the FastAPI service with "
            "`uvicorn app.main:app --reload --port 8001`, then try again."
        )
    if "Read timed out" in message or "ConnectTimeout" in message or "timed out" in message:
        return (
            "The request timed out while contacting the backend or Power BI. "
            "This is usually transient — retry once."
        )
    return f"The request could not be completed: {message}"


def get_json(path: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        response = requests.get(api_url(path), timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json(), None
    except requests.RequestException as exc:
        return None, friendly_api_error(exc)


def post_json(path: str, payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    try:
        response = requests.post(api_url(path), json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json(), None
    except requests.RequestException as exc:
        return None, friendly_api_error(exc)


def get_health() -> dict[str, Any] | None:
    health, error = get_json("/health")
    if error:
        return None
    return health


def get_schema() -> dict[str, Any] | None:
    schema, schema_error = get_json("/schema")
    if schema and not schema_error:
        return schema
    allow_list, allow_list_error = get_json("/schema/allow-list")
    if allow_list and not allow_list_error:
        return allow_list
    return None


def ask_sales_model(question: str) -> tuple[dict[str, Any] | None, str | None]:
    return post_json("/ask", {"question": question})


def validation_status(validation: dict[str, Any] | None) -> str:
    if not isinstance(validation, dict):
        return "unknown"
    status = str(validation.get("status", "unknown")).lower()
    if status in {"passed", "pass", "ok"}:
        return "passed"
    if status in {"warning", "warn"}:
        return "warning"
    if status in {"failed", "fail", "error", "rejected"}:
        return "failed"
    if validation.get("errors", []):
        return "failed"
    if validation.get("warnings", []):
        return "warning"
    return status


def badge_html(label: str, kind: str = "neutral") -> str:
    safe_label = escape(label)
    css_class = {
        "success": "dax-badge-success",
        "passed":  "dax-badge-success",
        "warning": "dax-badge-warning",
        "failed":  "dax-badge-error",
        "error":   "dax-badge-error",
        "info":    "dax-badge-info",
        "neutral": "dax-badge-neutral",
    }.get(kind, "dax-badge-neutral")
    return f'<span class="dax-badge {css_class}"><span class="dax-badge-dot"></span>{safe_label}</span>'


def validation_badge(validation: dict[str, Any] | str | None) -> tuple[str, str]:
    """Tuple form kept for existing UI tests."""
    if isinstance(validation, str):
        status = validation.lower()
        repaired = False
    else:
        status = validation_status(validation)
        repaired = bool(safe_get(validation, "repaired", False))

    if repaired:
        return "Repaired", "DAX was repaired before execution."
    if status == "passed":
        return "Passed", "The generated DAX passed validation."
    if status == "warning":
        return "Warning", "Validation passed with warnings."
    if status == "failed":
        return "Rejected", "The generated DAX failed validation."
    if status == "skipped":
        return "Skipped", "Validation was skipped (question outside scope)."
    return "Unknown", "Validation status unknown."


def validation_badge_markup(validation: dict[str, Any] | str | None) -> str:
    label, _ = validation_badge(validation)
    kind = {
        "Passed":   "success",
        "Repaired": "warning",
        "Warning":  "warning",
        "Rejected": "failed",
        "Skipped":  "neutral",
        "Unknown":  "neutral",
    }.get(label, "neutral")
    return badge_html(f"Validation · {label}", kind)


def generation_mode_label(response: dict[str, Any]) -> tuple[str, str]:
    mode = str(safe_get(response, "generation_mode", "")).lower() or str(
        safe_get(safe_get(response, "generation", {}), "generation_mode", "")
    ).lower()
    if mode == "llm":
        return "Generation · LLM", "info"
    if mode == "deterministic_fallback":
        return "Generation · deterministic", "neutral"
    if mode == "unsupported":
        return "Generation · unsupported", "warning"
    return "Generation · unknown", "neutral"


def repair_mode_label(response: dict[str, Any]) -> tuple[str, str]:
    mode = str(safe_get(response, "repair_mode", "none")).lower()
    if mode == "llm_repair":
        return "Repair · LLM corrected", "warning"
    if mode == "suggestion_repair":
        return "Repair · suggestion patch", "warning"
    if mode == "failed":
        return "Repair · failed", "failed"
    return "Repair · not needed", "success"


def execution_mode_label() -> tuple[str, str]:
    if bool(st.session_state.get(SESSION_DEMO_MODE, False)):
        return "Execution · demo cache", "warning"
    return "Execution · live Power BI", "info"


def format_percent(value: Any) -> str:
    try:
        return f"{float(value) * 100:.0f}%"
    except (TypeError, ValueError):
        return "—"


def format_latency(value: Any) -> str:
    try:
        return f"{int(value):,} ms"
    except (TypeError, ValueError):
        return "—"


def format_number(value: Any) -> str:
    if isinstance(value, float):
        if abs(value) >= 1_000_000:
            return f"{value / 1_000_000:.2f}M"
        if abs(value) >= 1000:
            return f"{value:,.2f}"
        return f"{value:.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    if value is None:
        return "—"
    return str(value)


def result_to_dataframe(result: dict[str, Any] | None) -> pd.DataFrame:
    if not isinstance(result, dict):
        return pd.DataFrame()
    rows = result.get("rows", [])
    columns = result.get("columns", [])
    if not isinstance(rows, list) or not rows:
        return pd.DataFrame(columns=columns if isinstance(columns, list) else None)
    first_row = rows[0]
    if isinstance(first_row, dict):
        return pd.DataFrame(rows)
    if isinstance(first_row, list) and isinstance(columns, list):
        return pd.DataFrame(rows, columns=columns)
    return pd.DataFrame(rows)


def is_dimension_numeric_column(column_name: str) -> bool:
    normalized = column_name.replace("_", " ").replace("-", " ").lower()
    compact = normalized.replace(" ", "")
    return normalized in DIMENSION_NUMERIC_COLUMNS or compact in DIMENSION_NUMERIC_COLUMNS


def preferred_metric_column(dataframe: pd.DataFrame) -> str | None:
    if dataframe.empty:
        return None
    numeric_columns = [c for c in dataframe.columns if pd.api.types.is_numeric_dtype(dataframe[c])]
    if not numeric_columns:
        return None
    preferred = [
        c for c in numeric_columns
        if any(h in c.lower() for h in METRIC_HINTS) and not is_dimension_numeric_column(c)
    ]
    if preferred:
        return preferred[0]
    non_dim = [c for c in numeric_columns if not is_dimension_numeric_column(c)]
    if non_dim:
        return non_dim[-1]
    return numeric_columns[-1]


def preferred_label_column(dataframe: pd.DataFrame, metric_column: str | None = None) -> str | None:
    if dataframe.empty:
        return None
    object_columns = [
        c for c in dataframe.columns
        if c != metric_column and not pd.api.types.is_numeric_dtype(dataframe[c])
    ]
    if object_columns:
        for preferred_name in ("MonthName", "Category", "ProductName", "CustomerName", "StoreName", "Region"):
            if preferred_name in object_columns:
                return preferred_name
        return object_columns[0]
    fallback = [c for c in dataframe.columns if c != metric_column]
    return fallback[0] if fallback else None


def build_result_chart(dataframe: pd.DataFrame) -> alt.Chart | None:
    if dataframe.empty or len(dataframe) < 2:
        return None
    metric = preferred_metric_column(dataframe)
    label = preferred_label_column(dataframe, metric_column=metric)
    if not metric or not label:
        return None
    chart_data = dataframe.copy()
    chart_data[label] = chart_data[label].astype(str)
    return (
        alt.Chart(chart_data)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#4F46E5")
        .encode(
            x=alt.X(f"{label}:N", sort="-y", title=None, axis=alt.Axis(labelAngle=-25)),
            y=alt.Y(f"{metric}:Q", title=metric, axis=alt.Axis(grid=True)),
            tooltip=[
                alt.Tooltip(f"{label}:N", title=label),
                alt.Tooltip(f"{metric}:Q", title=metric, format=",.2f"),
            ],
        )
        .properties(height=300)
        .configure_view(strokeWidth=0)
        .configure_axis(labelColor="#4B5874", titleColor="#1F2A44", labelFontSize=11)
    )


def discover_powerbi_screenshots(project_root: Path | str = Path(".")) -> list[Path]:
    root = Path(project_root)
    screenshot_dirs = [root / "powerbi" / "screenshots", root / "docs" / "images"]
    found: list[Path] = []
    for d in screenshot_dirs:
        if d.exists():
            found.extend(sorted(d.glob("*.png")))
    return found


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------

def render_html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def render_hero() -> None:
    render_html(
        f"""
<div class="dax-hero">
    <div class="dax-eyebrow">⚡ Schema-grounded · Validated · Live Power BI</div>
    <h1 class="dax-hero-title">{escape(APP_TITLE)}</h1>
    <p class="dax-hero-tagline">{escape(APP_TAGLINE)}</p>
</div>
        """
    )


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("### Workspace")

        st.text_input(
            "Backend URL",
            key=SESSION_API_BASE_URL,
            help="FastAPI base URL. Default: http://127.0.0.1:8001",
        )

        st.toggle(
            "Demo mode label",
            key=SESSION_DEMO_MODE,
            help="Label answers as cached when you are demoing offline.",
        )

        health = get_health()
        if health:
            st.markdown(badge_html("Backend · online", "success"), unsafe_allow_html=True)
            model_name = health.get("model_name") or "loaded"
            gen = health.get("generator", {}) or {}
            mode = gen.get("mode", "—")
            st.caption(f"Model: **{model_name}**")
            st.caption(f"Generator: **{mode}**")
        else:
            st.markdown(badge_html("Backend · offline", "failed"), unsafe_allow_html=True)
            st.caption("Start FastAPI on the URL above, then refresh.")

        st.markdown('<hr class="dax-rule"/>', unsafe_allow_html=True)
        st.markdown("### How the pipeline works")
        st.caption(
            "1 · Ask in plain English\n\n"
            "2 · Schema-grounded DAX is generated\n\n"
            "3 · Validator checks against the real model\n\n"
            "4 · Power BI executes the query\n\n"
            "5 · The result is summarised in one line"
        )

        st.markdown('<hr class="dax-rule"/>', unsafe_allow_html=True)
        st.markdown("### Scope")
        st.caption(
            "The supported release covers 20 canonical business questions, plus paraphrases when an LLM provider is configured."
        )


def render_question_form() -> None:
    render_html(
        """
<div class="dax-card-header" style="margin-bottom:4px;">
    <p class="dax-card-title">Ask a business question</p>
</div>
<p class="dax-card-caption" style="margin-bottom:14px;">
Type a question, or click one of the curated examples. Every answer is generated
through the same controlled pipeline.
</p>
        """
    )

    default_question = st.session_state.get(SESSION_LAST_QUESTION, "")

    with st.form("dax_assistant_question_form", clear_on_submit=False):
        question = st.text_area(
            "Business question",
            value=default_question,
            height=92,
            placeholder="e.g. Which product category had the highest margin % last year?",
            key="dax_assistant_question_input",
            label_visibility="collapsed",
        )

        st.markdown('<div class="dax-primary">', unsafe_allow_html=True)
        col_a, col_b = st.columns([1, 4])
        with col_a:
            submitted = st.form_submit_button("Ask the model", use_container_width=True)
        with col_b:
            st.caption(
                "Generate validated DAX · execute against Power BI · summarise the result."
            )
        st.markdown("</div>", unsafe_allow_html=True)

    if submitted:
        clean = question.strip()
        if not clean:
            st.session_state[SESSION_LAST_ERROR] = "Please enter a business question."
            st.session_state[SESSION_LAST_RESPONSE] = None
            return
        st.session_state[SESSION_LAST_QUESTION] = clean
        st.session_state[SESSION_LAST_ERROR] = None
        with st.spinner("Generating validated DAX and querying the Power BI semantic model…"):
            response, error = ask_sales_model(clean)
        if error:
            st.session_state[SESSION_LAST_ERROR] = error
            st.session_state[SESSION_LAST_RESPONSE] = None
        else:
            st.session_state[SESSION_LAST_RESPONSE] = response
            st.session_state[SESSION_LAST_ERROR] = None


def render_example_chips() -> None:
    render_html(
        """
<p class="dax-section-cap">Recommended questions</p>
        """
    )

    columns_per_row = 2
    for row_start in range(0, len(RECOMMENDED_QUESTIONS), columns_per_row):
        chunk = RECOMMENDED_QUESTIONS[row_start : row_start + columns_per_row]
        cols = st.columns(len(chunk))
        for col, question in zip(cols, chunk):
            with col:
                clicked = st.button(
                    question,
                    key=f"chip_{row_start}_{question}",
                    use_container_width=True,
                )
                if clicked:
                    st.session_state[SESSION_LAST_QUESTION] = question
                    st.session_state[SESSION_LAST_ERROR] = None
                    with st.spinner("Generating validated DAX and querying the Power BI semantic model…"):
                        response, error = ask_sales_model(question)
                    if error:
                        st.session_state[SESSION_LAST_ERROR] = error
                        st.session_state[SESSION_LAST_RESPONSE] = None
                    else:
                        st.session_state[SESSION_LAST_RESPONSE] = response
                        st.session_state[SESSION_LAST_ERROR] = None
                    st.rerun()


def render_empty_state() -> None:
    render_html(
        """
<div class="dax-state">
    <div class="dax-state-title">Ready when you are</div>
    Ask one of the recommended questions to see the full pipeline:
    generated DAX, validation checks, live Power BI result, and a one-line business answer.
</div>
        """
    )


def render_error_state(message: str) -> None:
    render_html(
        f"""
<div class="dax-error-state">
    <strong>The analysis could not be completed.</strong><br/>
    {escape(message)}
</div>
        """
    )


def render_unsupported_state(response: dict[str, Any]) -> None:
    explanation = safe_get(
        response,
        "explanation",
        "This question is outside the currently supported scope.",
    )
    render_html(
        f"""
<div class="dax-unsupported">
    <div class="dax-unsupported-title">Out of supported scope</div>
    <p style="margin:0 0 8px 0;">{escape(str(explanation))}</p>
    <p style="margin:0;color:var(--ink-500);font-size:0.92rem;line-height:1.55;">
        The assistant deliberately did not fabricate an answer. Try one of the recommended
        questions, or rephrase using known fields and measures
        (sales, gross margin, category, region, customer, store, year, month).
    </p>
</div>
        """
    )


def render_run_summary(response: dict[str, Any]) -> None:
    """Tight KPI strip + status chips."""
    result = safe_get(response, "result", {})
    generation = safe_get(response, "generation", {})

    confidence = safe_get(response, "confidence")
    confidence_reason = safe_get(response, "confidence_reason", "")
    elapsed_ms = safe_get(response, "elapsed_ms")
    row_count = safe_get(result, "raw_row_count", 0)
    intent_raw = safe_get(generation, "intent") or safe_get(response, "generation_mode", "—")
    intent = str(intent_raw).replace("_", " ").title()

    render_html(
        f"""
<div class="dax-kpi-row">
    <div class="dax-kpi">
        <div class="dax-kpi-label">Intent</div>
        <div class="dax-kpi-value">{escape(intent)}</div>
    </div>
    <div class="dax-kpi">
        <div class="dax-kpi-label">Latency</div>
        <div class="dax-kpi-value">{escape(format_latency(elapsed_ms))}</div>
        <div class="dax-kpi-sub">end-to-end</div>
    </div>
    <div class="dax-kpi">
        <div class="dax-kpi-label">Rows returned</div>
        <div class="dax-kpi-value">{escape(format_number(row_count))}</div>
    </div>
    <div class="dax-kpi">
        <div class="dax-kpi-label">Confidence</div>
        <div class="dax-kpi-value" style="font-size:1rem;color:var(--ink-500);font-weight:600;">
            {escape(format_percent(confidence))}
        </div>
        <div class="dax-kpi-sub">heuristic, not calibrated</div>
    </div>
</div>
        """
    )

    val_badge = validation_badge_markup(safe_get(response, "validation", {}))
    gen_lbl, gen_kind = generation_mode_label(response)
    repair_lbl, repair_kind = repair_mode_label(response)
    exec_lbl, exec_kind = execution_mode_label()
    badges = (
        val_badge
        + badge_html(gen_lbl, gen_kind)
        + badge_html(repair_lbl, repair_kind)
        + badge_html(exec_lbl, exec_kind)
    )
    st.markdown(badges, unsafe_allow_html=True)

    if confidence_reason:
        st.caption(f"Why this score: {confidence_reason}")


def render_business_answer(response: dict[str, Any]) -> None:
    explanation = safe_get(response, "explanation", "The query executed successfully.")
    render_html(
        f"""
<div class="dax-card">
    <div class="dax-card-header">
        <p class="dax-card-title">Answer</p>
    </div>
    <div class="dax-answer">{escape(str(explanation))}</div>
</div>
        """
    )


def render_dax_panel(response: dict[str, Any]) -> None:
    dax = safe_get(response, "dax", "")
    render_html(
        """
<div class="dax-card tight" style="padding-bottom:8px;">
    <div class="dax-card-header" style="margin-bottom:6px;">
        <p class="dax-card-title">Generated DAX</p>
    </div>
    <p class="dax-card-caption" style="margin-bottom:8px;">
        Schema-grounded query. Validated before execution.
    </p>
</div>
        """
    )
    st.code(dax or "-- No DAX returned --", language="dax")


def render_validation_panel(response: dict[str, Any]) -> None:
    validation = safe_get(response, "validation", {})
    warnings = safe_get(validation, "warnings", [])
    errors = safe_get(validation, "errors", [])
    references = safe_get(validation, "references", {})

    render_html(
        """
<div class="dax-card tight">
    <div class="dax-card-header" style="margin-bottom:4px;">
        <p class="dax-card-title">Validation</p>
    </div>
    <p class="dax-card-caption" style="margin-bottom:8px;">
        Structural, reference, safety and Power BI compatibility checks.
    </p>
</div>
        """
    )
    st.markdown(validation_badge_markup(validation), unsafe_allow_html=True)

    with st.expander("Validation details", expanded=False):
        if errors:
            st.error("Validation errors")
            st.json(errors)
        elif warnings:
            st.warning("Validation passed with warnings")
            st.json(warnings)
        else:
            st.success("All checks passed — no errors or warnings.")

        if references:
            st.markdown("**Detected references**")
            st.json(references)


def render_result_preview(response: dict[str, Any]) -> None:
    result = safe_get(response, "result", {})
    df = result_to_dataframe(result)

    render_html(
        """
<div class="dax-card-header" style="margin-bottom:4px;">
    <p class="dax-card-title">Result</p>
</div>
<p class="dax-card-caption" style="margin-bottom:10px;">
    Live rows returned by the Power BI semantic model.
</p>
        """
    )

    if df.empty:
        render_empty_state()
        return

    st.dataframe(df, use_container_width=True, hide_index=True)

    csv_buf = io.StringIO()
    df.to_csv(csv_buf, index=False)
    slug = (
        str(safe_get(response, "question", "result")).strip().lower().replace(" ", "_")[:48]
        or "result"
    )
    st.download_button(
        label="⬇  Download result as CSV",
        data=csv_buf.getvalue(),
        file_name=f"dax_result_{slug}.csv",
        mime="text/csv",
        use_container_width=True,
    )

    chart = build_result_chart(df)
    if chart is not None:
        st.altair_chart(chart, use_container_width=True)


def render_run_details(response: dict[str, Any]) -> None:
    generation = safe_get(response, "generation", {})
    result = safe_get(response, "result", {})
    repair_attempts = safe_get(response, "repair_attempts", [])

    with st.expander("Run details", expanded=False):
        st.markdown("**Question understood as**")
        st.json(
            {
                "question": safe_get(response, "question"),
                "intent": safe_get(generation, "intent"),
                "matched_terms": safe_get(generation, "matched_terms", []),
                "generation_mode": safe_get(response, "generation_mode"),
                "llm_attempted": safe_get(generation, "llm_attempted"),
                "llm_error_type": safe_get(generation, "llm_error_type"),
                "fallback_reason": safe_get(generation, "fallback_reason"),
                "generation_warnings": safe_get(generation, "warnings", []),
            }
        )

        st.markdown("**Execution**")
        st.json(
            {
                "elapsed_ms": safe_get(response, "elapsed_ms"),
                "powerbi_elapsed_ms": safe_get(result, "elapsed_ms"),
                "raw_row_count": safe_get(result, "raw_row_count"),
                "repaired": safe_get(response, "repaired", False),
                "repair_mode": safe_get(response, "repair_mode"),
                "repair_attempts": repair_attempts,
            }
        )


def render_schema_explorer() -> None:
    schema = get_schema()

    render_html(
        """
<div class="dax-card-header" style="margin-bottom:4px;">
    <p class="dax-card-title">Model schema</p>
</div>
<p class="dax-card-caption" style="margin-bottom:10px;">
    The generator and validator are grounded in this allow-list.
</p>
        """
    )

    if not schema:
        st.caption("Schema unavailable. Start the backend and refresh the page.")
        return

    with st.expander("Explore tables, measures and relationships", expanded=False):
        tables = schema.get("tables", {})
        if isinstance(tables, dict):
            for table_name, table_body in tables.items():
                with st.container(border=True):
                    st.markdown(f"**{table_name}**")
                    columns = safe_get(table_body, "columns", [])
                    if isinstance(columns, dict):
                        st.write(", ".join(columns.keys()))
                    elif isinstance(columns, list):
                        names = [
                            c.get("name") if isinstance(c, dict) else str(c)
                            for c in columns
                        ]
                        st.write(", ".join(map(str, names)))
                    else:
                        st.write(columns)

        if "measures" in schema:
            st.markdown("**Measures**")
            measures = schema.get("measures", [])
            if isinstance(measures, list):
                names = [
                    m.get("name") if isinstance(m, dict) else str(m)
                    for m in measures
                ]
                st.write(", ".join(map(str, names)))
            else:
                st.json(measures)

        if "relationships" in schema:
            st.markdown("**Relationships**")
            st.json(schema.get("relationships"))


def render_audit_log_panel() -> None:
    render_html(
        """
<div class="dax-card-header" style="margin-bottom:4px;">
    <p class="dax-card-title">Recent audit events</p>
</div>
<p class="dax-card-caption" style="margin-bottom:10px;">
    Per-request log with sensitive metadata redacted.
</p>
        """
    )

    events, error = get_json("/audit/recent?limit=10")
    if error:
        st.caption(f"Audit log unavailable: {error}")
        return
    if not events:
        st.caption("No audit events recorded yet.")
        return

    items = events.get("events", []) if isinstance(events, dict) else []
    if not items:
        st.caption("No audit events recorded yet. Ask a question to create one.")
        return

    safe_rows = [
        {
            "timestamp": event.get("timestamp_utc", ""),
            "mode": event.get("mode", ""),
            "question": event.get("question", ""),
            "validation": event.get("validation_status", ""),
            "repaired": event.get("repaired", False),
            "rows": (event.get("result_shape") or {}).get("rows", 0),
            "elapsed_ms": event.get("elapsed_ms", 0),
        }
        for event in items
    ]
    table = pd.DataFrame(safe_rows)
    st.dataframe(table, use_container_width=True, hide_index=True)

    csv_buf = io.StringIO()
    table.to_csv(csv_buf, index=False)
    st.download_button(
        label="⬇  Download audit log (CSV)",
        data=csv_buf.getvalue(),
        file_name="dax_assistant_audit_log.csv",
        mime="text/csv",
        use_container_width=True,
        help="Exports only the safe public fields shown above.",
    )


def render_powerbi_area() -> None:
    render_html(
        """
<div class="dax-card-header" style="margin-bottom:4px;">
    <p class="dax-card-title">Power BI report</p>
</div>
<p class="dax-card-caption" style="margin-bottom:10px;">
    The assistant and the dashboard share one semantic model. Numbers should match.
</p>
        """
    )

    report_url = os.getenv("POWERBI_REPORT_URL", "").strip()

    image_candidates = [
        Path("docs/images/powerbi_report_overview.png"),
        Path("docs/images/powerbi_sales_performance.png"),
        Path("docs/images/powerbi_customer_insights.png"),
        Path("docs/images/powerbi_executive_overview.png"),
        Path("docs/images/powerbi_sales_by_category.png"),
    ]
    existing_images = [p for p in image_candidates if p.exists()]

    screenshot_dir = Path("powerbi/screenshots")
    if screenshot_dir.exists():
        existing_images.extend(sorted(p for p in screenshot_dir.glob("*.png")))

    if report_url:
        try:
            import streamlit.components.v1 as components
            components.iframe(report_url, height=520, scrolling=True)
            st.caption(f"Embedded · {report_url}")
        except Exception:
            st.markdown(f"[Open the Power BI report]({report_url})")
        if existing_images:
            with st.expander("Report screenshots", expanded=False):
                for img in existing_images:
                    st.image(str(img), use_container_width=True)
        return

    if existing_images:
        st.image(str(existing_images[0]), use_container_width=True)
        if len(existing_images) > 1:
            with st.expander("More report screenshots", expanded=False):
                for img in existing_images[1:]:
                    st.image(str(img), use_container_width=True)
        st.caption("Set POWERBI_REPORT_URL in your environment to embed the live report.")
        return

    render_html(
        """
<div class="dax-state">
    <div class="dax-state-title">Report companion not connected</div>
    Connect a published Power BI report by setting
    <code style="background:#EEF0FF;padding:2px 6px;border-radius:6px;">POWERBI_REPORT_URL</code>,
    or place report screenshots in
    <code style="background:#EEF0FF;padding:2px 6px;border-radius:6px;">docs/images/</code>.
    See <code style="background:#EEF0FF;padding:2px 6px;border-radius:6px;">docs/screenshots_capture_guide.md</code>.
</div>
        """
    )


def render_response(response: dict[str, Any]) -> None:
    if response.get("supported") is False:
        render_unsupported_state(response)
        render_run_details(response)
        return

    render_run_summary(response)

    st.markdown('<hr class="dax-rule"/>', unsafe_allow_html=True)

    left, right = st.columns([1.05, 0.95], gap="large")
    with left:
        render_business_answer(response)
        st.markdown(' ', unsafe_allow_html=True)
        render_result_preview(response)
    with right:
        render_dax_panel(response)
        st.markdown(' ', unsafe_allow_html=True)
        render_validation_panel(response)

    render_run_details(response)


def render_main_layout() -> None:
    render_hero()

    question_column, support_column = st.columns([1.1, 0.9], gap="large")
    with question_column:
        render_question_form()
    with support_column:
        render_example_chips()

    error = st.session_state.get(SESSION_LAST_ERROR)
    response = st.session_state.get(SESSION_LAST_RESPONSE)

    if error:
        render_error_state(str(error))
    elif response:
        render_response(response)
    else:
        render_empty_state()

    st.markdown('<p class="dax-section-cap">Grounding · Report · Audit</p>', unsafe_allow_html=True)
    lower_left, lower_right = st.columns([1, 1], gap="large")
    with lower_left:
        render_schema_explorer()
        st.markdown(' ', unsafe_allow_html=True)
        render_audit_log_panel()
    with lower_right:
        render_powerbi_area()


def main() -> None:
    configure_page()
    apply_enterprise_theme()
    initialize_session_state()
    render_sidebar()
    render_main_layout()


if __name__ == "__main__":
    main()
