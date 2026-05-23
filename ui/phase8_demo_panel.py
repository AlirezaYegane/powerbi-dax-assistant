from __future__ import annotations

from typing import Any

import pandas as pd
import requests
import streamlit as st


DEFAULT_API_BASE_URL = "http://127.0.0.1:8001"


def _get_api_base_url() -> str:
    return st.sidebar.text_input(
        "API base URL",
        value=DEFAULT_API_BASE_URL,
        help="FastAPI backend URL.",
    ).rstrip("/")


def _get_json(url: str) -> dict[str, Any]:
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.json()


def _post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(url, json=payload, timeout=60)
    response.raise_for_status()
    return response.json()


def _render_status_badge(mode: str) -> None:
    if mode == "Demo Mode":
        st.warning("Demo Mode — cached result, not live API")
    else:
        st.success("Live Mode — result comes from the live backend pipeline")


def _render_result(payload: dict[str, Any]) -> None:
    st.subheader("Generated DAX")
    st.code(str(payload.get("dax", "")), language="DAX")

    validation = payload.get("validation", {})
    status = validation.get("status", "unknown")

    if status == "passed":
        st.success(f"Validation: {status}")
    else:
        st.error(f"Validation: {status}")

    result = payload.get("result", {})
    rows = result.get("rows", []) if isinstance(result, dict) else []

    st.subheader("Result")
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
    else:
        st.info("No rows returned.")

    explanation = payload.get("explanation")
    if explanation:
        st.subheader("Explanation")
        st.write(explanation)

    with st.expander("Raw response"):
        st.json(payload)


def main() -> None:
    st.set_page_config(
        page_title="Power BI DAX Assistant — Demo Safe Panel",
        page_icon="📊",
        layout="wide",
    )

    st.title("📊 Power BI DAX Assistant")
    st.caption("Phase 8.2B — Live/Demo mode panel with honest cached fallback.")

    api_base_url = _get_api_base_url()

    mode = st.sidebar.radio(
        "Run mode",
        options=["Live Mode", "Demo Mode"],
        index=1,
        help="Use Demo Mode for safe presentations when Power BI/Azure may be unavailable.",
    )

    _render_status_badge(mode)

    if mode == "Demo Mode":
        try:
            examples_payload = _get_json(f"{api_base_url}/demo/examples")
            examples = examples_payload.get("examples", [])
        except requests.RequestException as exc:
            st.error(f"Could not load demo examples: {exc}")
            return

        if not examples:
            st.error("No demo examples found. Rebuild schema/demo_cache.json first.")
            return

        question_options = [str(item.get("question", "")) for item in examples]
        question = st.selectbox("Choose a cached demo question", question_options)

        if st.button("Ask in Demo Mode", type="primary"):
            try:
                payload = _post_json(
                    f"{api_base_url}/demo/ask",
                    {"question": question},
                )
                _render_result(payload)
            except requests.RequestException as exc:
                st.error(f"Demo request failed: {exc}")

    else:
        question = st.text_input(
            "Ask a business question",
            value="Total sales overall",
        )

        if st.button("Ask Live Backend", type="primary"):
            try:
                payload = _post_json(
                    f"{api_base_url}/ask",
                    {"question": question},
                )
                _render_result(payload)
            except requests.RequestException as exc:
                st.error(f"Live request failed: {exc}")

    st.divider()

    with st.expander("Recent audit events"):
        try:
            audit_payload = _get_json(f"{api_base_url}/audit/recent?limit=10")
            events = audit_payload.get("events", [])
            if events:
                st.dataframe(pd.DataFrame(events), use_container_width=True)
            else:
                st.info("No audit events yet.")
        except requests.RequestException as exc:
            st.warning(f"Could not load audit events: {exc}")


if __name__ == "__main__":
    main()
