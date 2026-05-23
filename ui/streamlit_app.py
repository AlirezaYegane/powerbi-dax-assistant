from __future__ import annotations

import json
import os
from typing import Any

import altair as alt
import httpx
import pandas as pd
import streamlit as st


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

    with st.sidebar.expander("Tables & Columns", expanded=True):
        if isinstance(tables, dict):
            for table_name, table_value in tables.items():
                st.markdown(f"**{table_name}**")
                columns = table_value.get("columns", []) if isinstance(table_value, dict) else table_value
                for column in columns:
                    st.caption(str(column))
        else:
            st.write(tables)

    with st.sidebar.expander("Measures", expanded=True):
        for measure in measures:
            st.caption(str(measure))

    with st.sidebar.expander("Relationships"):
        if relationships:
            for rel in relationships:
                st.caption(str(rel))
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

        selected_example = st.selectbox(
            "Example questions",
            options=[""] + EXAMPLE_QUESTIONS,
            index=0,
        )

        default_question = selected_example or "Total sales by product category"

        question = st.text_input(
            "Question",
            value=default_question,
            placeholder="Example: Total sales by product category",
        )

        ask_clicked = st.button("Ask", type="primary")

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
        st.subheader("Power BI Report Integration")
        st.info(
            "Phase 6.1 placeholder: add report embed URL or screenshots here. "
            "For now, this tab proves the UI has a dedicated Power BI integration surface."
        )

        report_url = os.getenv("POWERBI_REPORT_URL", "").strip()
        if report_url:
            st.link_button("Open Power BI Report", report_url)
            st.components.v1.iframe(report_url, height=720, scrolling=True)
        else:
            st.caption(
                "Set POWERBI_REPORT_URL in your environment later if you want to show a secure/report link."
            )


if __name__ == "__main__":
    main()
