# Phase 5.1 — Power BI Executor

This phase adds the Power BI ExecuteQueries executor layer.

## Purpose

The executor is responsible for:

- acquiring an Entra ID access token;
- calling the Power BI REST API `executeQueries` endpoint;
- executing validated DAX queries;
- parsing result rows;
- cleaning Power BI column names into UI/API-friendly names.

## Files

- `app/auth/entra.py`
- `app/services/executor.py`
- `scripts/run_phase5_executor_smoke.py`
- `tests/test_executor.py`

## Environment variables

The executor accepts these names:

- `POWERBI_TENANT_ID` or `AZURE_TENANT_ID` or `TENANT_ID`
- `POWERBI_CLIENT_ID` or `AZURE_CLIENT_ID` or `CLIENT_ID`
- `POWERBI_CLIENT_SECRET` or `AZURE_CLIENT_SECRET` or `CLIENT_SECRET`
- `POWERBI_GROUP_ID` or `POWERBI_WORKSPACE_ID` or `GROUP_ID` or `WORKSPACE_ID`
- `POWERBI_DATASET_ID` or `DATASET_ID`

## Smoke test

```powershell
python .\scripts\run_phase5_executor_smoke.py
Safety note

This service only executes DAX. In the full /ask pipeline, DAX must pass validator checks before this executor is called.
