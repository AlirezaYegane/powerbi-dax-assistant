# Power BI DAX Assistant

## Phase 0 — Power BI ExecuteQueries Smoke Test

This phase de-risks the most important dependency of the project: executing a real DAX query against a published Power BI semantic model from outside Power BI using the REST API.

## What has been verified

- Microsoft Entra App Registration created
- Service Principal authentication works
- Power BI workspace is reachable through REST API
- Published semantic model is reachable
- DAX query execution works through ExecuteQueries API

## Smoke query

`dax
EVALUATE
ROW("Test", 1)
Expected result
[
  {
    "[Test]": 1
  }
]
How to run
python .\scripts\token_check.py
python .\scripts\execute_smoke_test.py
Environment variables

Copy .env.example to .env and fill in the real values.

Do not commit .env.

<!-- PHASE8_FINAL_DEMO_START -->
## Final Demo and Delivery Status

This project is now in Phase 8 final polish. The assistant is designed as a production-aware Power BI analytics assistant, not just a basic LLM demo.

### Final Demo Flow

Business Question
-> Schema-grounded DAX generation
-> DAX validation
-> Power BI ExecuteQueries execution
-> Result table
-> Explanation
-> Audit log

### Demo Modes

The project supports two presentation modes:

- Live Mode — runs through the backend and live Power BI execution pipeline.
- Demo Mode — uses cached results and is clearly labelled as: Demo Mode — cached result, not live API.

### Current Delivery Highlights

- Real Power BI semantic model
- DAX validation against schema allow-list
- End-to-end /ask pipeline
- Auto-repair support
- Streamlit UI
- Azure deployment foundation
- Docker smoke test
- Audit logging
- Demo-safe fallback
- 92 passing tests at the Phase 8.2 milestone

See also:

- docs/demo_script.md
- docs/final_delivery_checklist.md
- docs/project_showcase_summary.md
<!-- PHASE8_FINAL_DEMO_END -->
