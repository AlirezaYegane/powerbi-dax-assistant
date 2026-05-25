# Power BI & UI Screenshot Capture Guide

The Streamlit UI displays Power BI screenshots beside the assistant so
reviewers can see that the assistant and the dashboard are grounded in
the same semantic model. This page lists the exact filenames the UI and
docs look for, and the recommended way to produce them.

## Where to save screenshots

### Power BI report companion

These files are referenced by the README and the two-page project
report. The UI auto-discovers them.

- `docs/images/powerbi_report_overview.png`
- `docs/images/powerbi_sales_performance.png`
- `docs/images/powerbi_customer_insights.png`

### Assistant UI

These optional UI screenshots are referenced by the README gallery.

- `docs/images/streamlit_assistant_main.png`
- `docs/images/streamlit_result_table.png`
- `docs/images/streamlit_answer_continued.png`
- `docs/images/streamlit_validation_detail.png`
- `docs/images/streamlit_run_detail.png`
- `docs/images/streamlit_schema_panel.png`

### Additional sources (auto-discovered by the UI)

The UI also picks up any PNGs in `powerbi/screenshots/` for the
"More screenshots" expander.

## How to export the Power BI screenshots

### Option A — Power BI Desktop (recommended)

1. Open `powerbi/model.pbix` in Power BI Desktop.
2. Navigate to the report page you want to capture.
3. Maximise the window for a high-DPI capture.
4. `Win + Shift + S` (Windows Snipping Tool) → select the report area.
5. Save the PNG to the path listed above. Use the exact filename — the
   UI keys off the filename.

Recommended mapping:

| Report page | Save as |
|---|---|
| Executive Overview / landing page | `docs/images/powerbi_report_overview.png` |
| Sales Performance page | `docs/images/powerbi_sales_performance.png` |
| Customer Insights page | `docs/images/powerbi_customer_insights.png` |

### Option B — Power BI Service (published model)

If the model is published, the same screenshots can be exported via the
report's **Export → PDF** flow and converted to PNG, or captured
directly from the browser.

### Option C — Iframe embed

If your tenant allows it and you have a publish-to-web or secure embed
URL, set `POWERBI_REPORT_URL` before launching Streamlit. The UI will
then embed the live report and show the screenshots as a fallback
expander.

```powershell
$env:POWERBI_REPORT_URL = "https://app.powerbi.com/view?r=..."
streamlit run ui/streamlit_app.py
```

## How to capture the UI screenshots

1. Start the backend (`uvicorn app.main:app --reload --port 8001`).
2. Start the UI (`streamlit run ui/streamlit_app.py`).
3. Open the page in a clean browser window at a desktop width.
4. Capture each region with Snipping Tool and save with the filenames
   listed above.

## Filename rules

- Use only the clean filenames listed above. Do not use names with
  spaces in Markdown image paths.
- If you have older files with spaces (for example `UI main page.png`),
  leave them in place but do not reference them from Markdown.
- The README and the two-page report use the clean filenames only.
