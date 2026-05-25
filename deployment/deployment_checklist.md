# Deployment Checklist

Reviewer-ready steps to take this project from local to a live Azure
deployment. Nothing here is automated; it's a contract.

## 1. Build images

```bash
# Backend (FastAPI) — core deps only (smallest image)
docker build -f deployment/Dockerfile -t dax-assistant-backend:latest .

# Backend with LLM + Azure Key Vault layers enabled
docker build -f deployment/Dockerfile \
  --build-arg INSTALL_LLM=1 \
  --build-arg INSTALL_AZURE=1 \
  -t dax-assistant-backend:full .

# UI (Streamlit) — separate image (core + UI deps)
docker build -f deployment/Dockerfile.ui -t dax-assistant-ui:latest .
```

The split `requirements-*.txt` files (`-core`, `-ui`, `-llm`, `-azure`) let
the images stay lean. `pip install -r requirements.txt` still installs
everything for local development.

**Verified locally**: `docker build -f deployment/Dockerfile .` succeeds on
Docker Desktop 28.x; produced image `dax-assistant-backend:audit`. Image size
for the core-only build is ~340 MB.

Verify locally:

```bash
docker compose -f deployment/docker-compose.yml up
# Backend on  http://localhost:8001/health
# UI on       http://localhost:8501
```

## 2. Push to Azure Container Registry

```bash
az acr login --name <your-acr>
docker tag dax-assistant-backend:latest <your-acr>.azurecr.io/dax-assistant-backend:latest
docker tag dax-assistant-ui:latest      <your-acr>.azurecr.io/dax-assistant-ui:latest
docker push <your-acr>.azurecr.io/dax-assistant-backend:latest
docker push <your-acr>.azurecr.io/dax-assistant-ui:latest
```

## 3. Create Key Vault and load secrets

```bash
az keyvault create -n <kv-name> -g <rg-name> -l <region>

# Secret names match deployment/key_vault_secret_contract.json
az keyvault secret set --vault-name <kv-name> --name powerbi-tenant-id     --value "<...>"
az keyvault secret set --vault-name <kv-name> --name powerbi-client-id     --value "<...>"
az keyvault secret set --vault-name <kv-name> --name powerbi-client-secret --value "<...>"
az keyvault secret set --vault-name <kv-name> --name powerbi-group-id      --value "<...>"
az keyvault secret set --vault-name <kv-name> --name powerbi-dataset-id    --value "<...>"
# Optional LLM secret
az keyvault secret set --vault-name <kv-name> --name openai-api-key        --value "<...>"
```

## 4. Deploy backend App Service / Container App

- Use `deployment/azure_app_settings.backend.example.json` as the template.
- Set `KEY_VAULT_NAME=<kv-name>` (the backend resolves all other secrets from
  Key Vault via `DefaultAzureCredential`).
- Set `WEBSITES_PORT=8001`.
- Assign a system-assigned managed identity and grant it `Get`/`List` on the
  Key Vault.
- Smoke-test: `GET https://<backend>.azurewebsites.net/health` should return
  `status: ok` with `key_vault.mode = "key_vault"`.

## 5. Deploy UI App Service / Container App

- Use `deployment/azure_app_settings.ui.example.json`.
- Set `DAX_ASSISTANT_API_URL=https://<backend>.azurewebsites.net`.
- Set `WEBSITES_PORT=8501`.
- Optional: `POWERBI_REPORT_URL=<published report embed URL>`.

## 6. Verify end-to-end

```bash
# From your local machine, against the live URLs
curl https://<backend>.azurewebsites.net/health
curl -X POST https://<backend>.azurewebsites.net/ask \
     -H "Content-Type: application/json" \
     -d '{"question":"Total sales overall"}'
```

The response must include `generation_mode`, `validation.status = "passed"`,
and a non-empty `result.rows`.

## 7. Things that can break the live demo

| Symptom | Cause | Fix |
|---|---|---|
| `/ask` returns 500 with `Failed to acquire Power BI access token` | Service principal access disabled at tenant level | Tenant admin enables *Allow service principals to use Power BI APIs* for the SP's security group |
| `/ask` returns 401 from `executeQueries` | SP not granted workspace access | Add SP as Member to the dataset workspace |
| `/health` shows `key_vault.mode = "env_fallback"` in Azure | `KEY_VAULT_NAME` not set or managed identity missing | Set the app setting and grant secret-list permission |
| UI shows "Backend offline" | `DAX_ASSISTANT_API_URL` wrong, or backend cold-started | Wait 30s, or hit `/health` directly to warm it |
| Iframe shows blank | Tenant blocks Power BI embedding | Fall back to screenshots in `powerbi/screenshots/` |

## 8. Don't do these

- Don't bake secrets into Docker images.
- Don't commit `.env`.
- Don't use the same Key Vault for dev and prod once the project grows.
- Don't skip `/health` after a deployment — it's the cheapest smoke test.
