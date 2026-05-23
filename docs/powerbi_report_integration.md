# Power BI Report Integration

This project includes a Streamlit demo surface that connects the natural-language DAX assistant to the Power BI report layer.

## Purpose

The Power BI report tab is used to demonstrate that:

- the assistant is not querying a fake dataset;
- generated DAX is executed against the real Power BI semantic model;
- the dashboard and assistant are aligned to the same business metrics;
- the demo has a fallback option if secure Power BI embed is not available.

## Local UI configuration

Start the backend:

```powershell
uvicorn app.main:app --reload --port 8001
Start the Streamlit UI:

$env:DAX_ASSISTANT_API_URL = "http://127.0.0.1:8001"
streamlit run .\ui\streamlit_app.py
Optional Power BI report URL

If a Power BI report URL is available, set:

$env:POWERBI_REPORT_URL = "https://app.powerbi.com/..."
streamlit run .\ui\streamlit_app.py

The UI will show:

a button to open the report;
an embedded iframe surface where possible.

Some Power BI links may block iframe embedding depending on tenant/security settings. In that case, use screenshots.

Screenshot fallback

Save report screenshots here:

powerbi/screenshots/

Recommended screenshot names:

page1_executive_overview.png
page2_sales_performance.png
page3_customer_insights.png
page4_assistant_tie_in.png

The Streamlit UI automatically discovers images from:

powerbi/screenshots/
docs/images/
Demo recommendation

For the strongest interview demo:

Open the Power BI report tab.
Show the dashboard screenshot or report link.
Ask: Total sales by product category.
Show generated DAX and validation.
Show the result table and chart.
Point out that the categories and sales totals match the report metrics.
Current limitation

Secure Power BI embedding depends on tenant, workspace, licensing, and sharing settings. Screenshots are an acceptable local-demo fallback as long as the UI clearly labels them as screenshots.
