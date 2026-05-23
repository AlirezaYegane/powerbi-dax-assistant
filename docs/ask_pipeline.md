# Phase 5.2 — Full `/ask` Pipeline

This phase connects the existing generator, validator, and Power BI executor into one end-to-end API pipeline.

## Flow

```text
User question
→ NL-to-DAX generator
→ DAX validator
→ Power BI ExecuteQueries executor
→ result parser
→ lightweight explanation
→ JSON API response
Endpoint
POST /ask

Example body:

{
  "question": "Total sales by product category"
}
Safety rule

The executor is only called if validation passes.

If validation fails, the API returns the generated DAX and validation errors, but does not execute the query.

Files
app/services/ask_pipeline.py
app/services/explainer.py
app/main.py
scripts/run_phase5_ask_smoke.py
tests/test_ask_pipeline.py
tests/test_ask_api.py
