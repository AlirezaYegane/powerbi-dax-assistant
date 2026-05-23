from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import altair as alt
import httpx
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


DEFAULT_API_BASE_URL = "http://127.0.0.1:8001"


EXAMPLE_QUESTIONS = [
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


QUESTION_GROUPS = {
    "Executive": [
        "Total sales overall",
        "Total sales by product category",
        "Year-over-year sales growth",
        "Compare this year vs last year total sales",
        "Sales YTD as of last month",
    ],
    "Products": [
        "Top 5 products by quantity sold",
        "Bottom 10 products by sales",
        "Gross margin % by category",
        "Which category has the highest margin %?",
        "Sales contribution % by category",
        "Sales by category and region",
    ],
    "Customers": [
        "Top 10 customers by sales",
        "Number of distinct customers",
        "Average sales per customer",
        "Average order value by region",
    ],
    "Time & Store": [
        "Monthly sales trend for 2023",
        "Quarterly sales for the last two years",
        "Highest sales month in 2023",
        "Sales by region",
        "Sales by store",
    ],
}


def get_api_base_url() -> str:
    return os.getenv("DAX_ASSISTANT_API_URL", DEFAULT_API_BASE_URL).rstrip("/")


def request_json(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"{get_api_base_url()}{path}"

    with httpx.Client(timeout=60.0) as client:
        response = client.request(method=method, url=url, json=payload)
        response.raise_for_status()
        data = response.json()

    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object from {path}, got {type(data).__name__}")

    return data


def health_check() -> dict[str, Any]:
    return request_json("GET", "/health")


def load_schema_allow_list() -> dict[str, Any]:
    return request_json("GET", "/schema/allow-list")


def ask_backend(question: str) -> dict[str, Any]:
    return request_json("POST", "/ask", {"question": question})


def result_to_dataframe(result: dict[str, Any]) -> pd.DataFrame:
    rows = result.get("rows", [])
    columns = result.get("columns", [])

    if not rows:
        return pd.DataFrame(columns=columns)

    if isinstance(rows[0], dict):
        return pd.DataFrame(rows)

    return pd.DataFrame(rows, columns=columns)


def validation_badge(validation: dict[str, Any]) -> tuple[str, str]:
    status = str(validation.get("status", "")).lower()
    repaired = bool(validation.get("repaired", False))

    if repaired:
        return "🟠 Repaired", "DAX was repaired before execution."

    if status in {"passed", "pass", "valid"} or validation.get("passed") is True:
        return "🟢 Passed", "DAX passed validation before execution."

    return "🔴 Rejected", "DAX failed validation and was not executed."


def initialize_session_state() -> None:
    st.session_state.setdefault("question_input", "Total sales by product category")


def render_example_question_chips() -> None:
    st.markdown("**Example questions**")
    st.caption("Pick a demo question, then click Ask. You can also edit the question manually.")

    tabs = st.tabs(list(QUESTION_GROUPS.keys()))

    for tab, (group_name, questions) in zip(tabs, QUESTION_GROUPS.items()):
        with tab:
            cols = st.columns(2)
            for index, question in enumerate(questions):
                key = f"example_{group_name.lower().replace(' ', '_')}_{index}"
                if cols[index % 2].button(question, key=key, width="stretch"):
                    st.session_state["question_input"] = question


def discover_powerbi_screenshots(project_root: Path | None = None) -> list[Path]:
    root = project_root or Path.cwd()
    screenshot_dirs = [
        root / "powerbi" / "screenshots",
        root / "docs" / "images",
    ]

    screenshots: list[Path] = []
    for directory in screenshot_dirs:
        if not directory.exists():
            continue

        for pattern in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
            screenshots.extend(sorted(directory.glob(pattern)))

    return screenshots


def render_powerbi_report_tab() -> None:
    st.subheader("Power BI Report Integration")

    st.markdown(
        """
        This section is the demo bridge between the assistant and the Power BI report.
        Use it for a live report link, embed URL, or screenshots when secure embed is not available.
        """
    )

    report_url = os.getenv("POWERBI_REPORT_URL", "").strip()
    screenshots = discover_powerbi_screenshots()

    if report_url:
        st.success("Power BI report URL configured.")
        st.link_button("Open Power BI Report", report_url)
        components.iframe(report_url, height=760, scrolling=True)
    else:
        st.warning("No POWERBI_REPORT_URL configured yet.")
        st.caption(
            "For local demos, screenshots are enough. For deployed demos, configure a secure Power BI link later."
        )

    if screenshots:
        st.subheader("Report screenshots")
        for screenshot in screenshots:
            st.image(str(screenshot), caption=screenshot.name)
    else:
        st.info(
            "No report screenshots found yet. Add images to powerbi/screenshots or docs/images."
        )

    with st.expander("Configuration notes"):
        st.code(
            '$env:POWERBI_REPORT_URL = "https://app.powerbi.com/..."\n'
            "streamlit run .\\ui\\streamlit_app.py",
            language="powershell",
        )


def render_metric_cards(response: dict[str, Any]) -> None:
    validation = response.get("validation", {})
    badge, detail = validation_badge(validation)

    confidence = response.get("confidence", None)
    elapsed_ms = response.get("elapsed_ms", None)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Validation", badge)
        st.caption(detail)

    with col2:
        if confidence is None:
            st.metric("Confidence", "N/A")
        else:
            st.metric("Confidence", f"{float(confidence):.2f}")

    with col3:
        if elapsed_ms is None:
            st.metric("Latency", "N/A")
        else:
            st.metric("Latency", f"{int(elapsed_ms)} ms")


def render_schema_sidebar(schema: dict[str, Any]) -> None:
    st.sidebar.header("Schema Explorer")

    tables = schema.get("tables", {})
    measures = schema.get("measures", [])
    relationships = schema.get("relationships", [])

    table_count = len(tables) if isinstance(tables, dict) else 0
    measure_count = len(measures) if isinstance(measures, list) else 0
    relationship_count = len(relationships) if isinstance(relationships, list) else 0

    metric_cols = st.sidebar.columns(3)
    metric_cols[0].metric("Tables", table_count)
    metric_cols[1].metric("Measures", measure_count)
    metric_cols[2].metric("Rels", relationship_count)

    with st.sidebar.expander("Tables & Columns", expanded=True):
        if isinstance(tables, dict):
            for table_name, table_value in tables.items():
                st.markdown(f"**{table_name}**")
                columns = table_value.get("columns", []) if isinstance(table_value, dict) else table_value

                if not columns:
                    st.caption("No columns returned.")
                    continue

                for column in columns:
                    if isinstance(column, dict):
                        column_name = column.get("name") or column.get("column") or str(column)
                    else:
                        column_name = str(column)
                    st.caption(f"• {column_name}")
        else:
            st.write(tables)

    with st.sidebar.expander("Measures", expanded=True):
        if measures:
            for measure in measures:
                st.caption(f"• {measure}")
        else:
            st.caption("No measures returned.")

    with st.sidebar.expander("Relationships"):
        if relationships:
            for rel in relationships:
                if isinstance(rel, dict):
                    from_ref = rel.get("from") or rel.get("from_column") or rel.get("source")
                    to_ref = rel.get("to") or rel.get("to_column") or rel.get("target")
                    if from_ref and to_ref:
                        st.caption(f"• {from_ref} → {to_ref}")
                    else:
                        st.caption(f"• {rel}")
                else:
                    st.caption(f"• {rel}")
        else:
            st.caption("No relationships returned by schema endpoint.")


def format_number(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)

    if abs(number) >= 1_000_000:
        return f"{number / 1_000_000:.2f}M"
    if abs(number) >= 1_000:
        return f"{number:,.0f}"
    return f"{number:,.2f}"


def render_auto_chart(df: pd.DataFrame) -> None:
    if df.empty or df.shape[1] < 2:
        return

    first_col = df.columns[0]
    numeric_cols = list(df.select_dtypes(include="number").columns)

    if not numeric_cols:
        return

    value_col = numeric_cols[0]
    chart_df = df[[first_col, value_col]].dropna().head(20).copy()

    if chart_df.empty:
        return

    st.subheader("Auto Chart")

    chart = (
        alt.Chart(chart_df)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X(f"{first_col}:N", sort=None, title=first_col),
            y=alt.Y(f"{value_col}:Q", title=value_col),
            tooltip=[
                alt.Tooltip(f"{first_col}:N", title=first_col),
                alt.Tooltip(f"{value_col}:Q", title=value_col, format=",.2f"),
            ],
        )
        .properties(height=360)
    )

    st.altair_chart(chart, width="stretch")


def render_downloads(df: pd.DataFrame, response: dict[str, Any]) -> None:
    col1, col2 = st.columns(2)

    with col1:
        st.download_button(
            label="Download CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="dax_assistant_result.csv",
            mime="text/csv",
            disabled=df.empty,
        )

    with col2:
        st.download_button(
            label="Download JSON",
            data=json.dumps(response, indent=2, ensure_ascii=False).encode("utf-8"),
            file_name="dax_assistant_response.json",
            mime="application/json",
        )


def main() -> None:
    st.set_page_config(
        page_title="Power BI DAX Assistant",
        page_icon="📊",
        layout="wide",
    )

    st.markdown(
        """
        <div style="padding: 1.25rem 1.5rem; border-radius: 1rem; background: linear-gradient(135deg, #eef4ff 0%, #f8fbff 100%); border: 1px solid #dbe7ff;">
            <h1 style="margin-bottom: 0.25rem;">📊 Power BI DAX Assistant</h1>
            <p style="font-size: 1.05rem; margin-bottom: 0;">
                Ask business questions in natural language, generate schema-grounded DAX,
                validate it, execute it against the real Power BI semantic model, and explain the answer.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")

    api_base_url = get_api_base_url()
    st.sidebar.caption(f"API: `{api_base_url}`")

    try:
        health = health_check()
        st.sidebar.success("Backend online")
        with st.sidebar.expander("Health"):
            st.json(health)
    except Exception as exc:
        st.sidebar.error("Backend offline")
        st.error(f"Cannot reach backend at `{api_base_url}`.")
        st.exception(exc)
        return

    try:
        schema = load_schema_allow_list()
        render_schema_sidebar(schema)
    except Exception as exc:
        st.sidebar.warning("Schema unavailable")
        with st.sidebar.expander("Schema error"):
            st.exception(exc)

    tab_ask, tab_powerbi = st.tabs(["Ask Assistant", "Power BI Report"])

    with tab_ask:
        st.subheader("Ask a question")

        initialize_session_state()
        render_example_question_chips()

        question = st.text_input(
            "Question",
            key="question_input",
            placeholder="Example: Total sales by product category",
        )

        ask_clicked = st.button("Ask", type="primary", width="stretch")

        if ask_clicked:
            if not question.strip():
                st.warning("Please enter a question.")
                return

            with st.spinner("Generating, validating, executing, and explaining..."):
                try:
                    response = ask_backend(question.strip())
                except Exception as exc:
                    st.error("The /ask pipeline failed.")
                    st.exception(exc)
                    return

            render_metric_cards(response)

            explanation = response.get("explanation")
            if explanation:
                st.subheader("Explanation")
                st.info(str(explanation))

            dax = response.get("dax")
            if dax:
                st.subheader("Generated DAX")
                st.code(str(dax), language="dax")

            validation = response.get("validation", {})
            with st.expander("Validation details", expanded=False):
                st.json(validation)

            result = response.get("result", {})
            df = result_to_dataframe(result if isinstance(result, dict) else {})

            st.subheader("Result")
            st.dataframe(df, width="stretch")

            render_auto_chart(df)
            render_downloads(df, response)

            with st.expander("Raw API response", expanded=False):
                st.json(response)

    with tab_powerbi:
        render_powerbi_report_tab()


if __name__ == "__main__":
    main()
