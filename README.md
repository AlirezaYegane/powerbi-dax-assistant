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
