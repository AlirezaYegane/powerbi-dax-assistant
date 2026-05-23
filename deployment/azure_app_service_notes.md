# Azure App Service Deployment Notes

## Purpose

Phase 7.1 creates the deployment foundation for the Power BI DAX Assistant.

This phase does not deploy the app yet. It prepares:

- backend container definition;
- Streamlit UI container definition;
- local Docker Compose orchestration;
- environment variable contract;
- Azure deployment notes.

## Services

### Backend

FastAPI backend:

```text
app.main:app
Default port:

8001

Health endpoint:

GET /health
UI

Streamlit app:

ui/streamlit_app.py

Default port:

8501

The UI talks to the backend through:

DAX_ASSISTANT_API_URL

In local Docker Compose this is:

http://backend:8001
Required backend environment variables
POWERBI_TENANT_ID
POWERBI_CLIENT_ID
POWERBI_CLIENT_SECRET
POWERBI_GROUP_ID
POWERBI_DATASET_ID
POWERBI_AUTHORITY_URL
POWERBI_SCOPE
Required UI environment variables
DAX_ASSISTANT_API_URL
POWERBI_REPORT_URL

POWERBI_REPORT_URL is optional until the final dashboard/report polish stage.

Local Docker run

From project root:

docker compose -f .\deployment\docker-compose.yml up --build

Backend:

http://localhost:8001/health

UI:

http://localhost:8501
Azure direction

Recommended final deployment options:

Azure App Service for Containers: backend and UI as separate apps.
Azure Container Apps: backend and UI as separate container apps.
Azure Key Vault for secrets.
Managed identity where possible.
App settings for non-secret configuration.
Important security rule

Do not bake .env, client secrets, tenant IDs, or service principal secrets into Docker images.

Use Azure App Settings or Key Vault references instead.
