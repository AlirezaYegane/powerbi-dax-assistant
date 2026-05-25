# Power BI Executor

The executor layer talks to the Power BI REST API.

## Purpose

- Acquires a Microsoft Entra ID access token via client-credentials.
- Calls the Power BI `executeQueries` endpoint against the published
  semantic model.
- Executes validated DAX queries only.
- Parses result rows and cleans Power BI column names into
  UI/API-friendly names.

## Files

- `app/auth/entra.py`
- `app/services/executor.py`
- `scripts/run_phase5_executor_smoke.py`
- `tests/test_executor.py`

## Environment variables

The executor accepts any of the following aliases for each required
value. The `POWERBI_*` form is the canonical name; the other aliases are
common Entra ID service-principal conventions and are kept for
compatibility with existing tooling.

- Tenant: `POWERBI_TENANT_ID`, `PBI_TENANT_ID`, `AZURE_TENANT_ID`, `TENANT_ID`
- Client ID: `POWERBI_CLIENT_ID`, `PBI_CLIENT_ID`, `AZURE_CLIENT_ID`, `CLIENT_ID`
- Client secret: `POWERBI_CLIENT_SECRET`, `PBI_CLIENT_SECRET`, `AZURE_CLIENT_SECRET`, `CLIENT_SECRET`
- Workspace: `POWERBI_GROUP_ID`, `POWERBI_WORKSPACE_ID`, `PBI_GROUP_ID`, `PBI_WORKSPACE_ID`, `GROUP_ID`, `WORKSPACE_ID`
- Dataset: `POWERBI_DATASET_ID`, `PBI_DATASET_ID`, `DATASET_ID`

## Smoke test

```powershell
python .\scripts\run_phase5_executor_smoke.py
```

## Safety note

This service only executes DAX. In the full `/ask` pipeline, DAX must
pass the validator checks before the executor is called.
