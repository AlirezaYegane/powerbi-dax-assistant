# Azure Setup Guide

## Purpose

This document describes the Azure deployment contract for the Power BI DAX Assistant.

Phase 7.3 prepares the production-style configuration foundation. It does not require a live Azure deployment yet.

## Target Azure architecture

Recommended deployment:

```text
User
  |
  v
Azure App Service / Container App - Streamlit UI
  |
  v
Azure App Service / Container App - FastAPI Backend
  |
  v
Power BI REST API executeQueries
  |
  v
Published Power BI semantic model
Components
Backend container

The backend runs:

uvicorn app.main:app --host 0.0.0.0 --port 8001

Required port setting:

WEBSITES_PORT=8001
UI container

The UI runs:

streamlit run ui/streamlit_app.py --server.address=0.0.0.0 --server.port=8501

Required port setting:

WEBSITES_PORT=8501

The UI calls the backend through:

DAX_ASSISTANT_API_URL=https://<backend-app-name>.azurewebsites.net
Key Vault

Secrets should be stored in Azure Key Vault and referenced from App Service settings.

Required backend secrets:

powerbi-tenant-id
powerbi-client-id
powerbi-client-secret
powerbi-group-id
powerbi-dataset-id

These map to:

POWERBI_TENANT_ID
POWERBI_CLIENT_ID
POWERBI_CLIENT_SECRET
POWERBI_GROUP_ID
POWERBI_DATASET_ID
App Service settings templates

Backend:

deployment/azure_app_settings.backend.example.json

UI:

deployment/azure_app_settings.ui.example.json

Key Vault contract:

deployment/key_vault_secret_contract.json
Deployment notes

For a final Azure deployment:

Build backend and UI container images.
Push images to Azure Container Registry.
Create two App Services or Container Apps.
Assign managed identity to the backend app.
Grant the backend identity permission to read Key Vault secrets.
Configure backend app settings using Key Vault references.
Configure UI app settings with DAX_ASSISTANT_API_URL.
Test backend /health.
Test UI.
Test /ask only after Power BI secrets are configured.
Important limitation

The Docker smoke test only proves that the containers start, backend health works, and the Streamlit UI is reachable.

Live /ask execution in Azure requires:

valid Power BI service principal configuration;
workspace access;
dataset ID;
tenant settings allowing service principal access;
network access to Power BI APIs.
Security rules
Do not commit .env.
Do not commit raw client secrets.
Do not bake secrets into Docker images.
Prefer Key Vault references or managed identity.
Keep demo fallback/report screenshots clearly labelled when used.
