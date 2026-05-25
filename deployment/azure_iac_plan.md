# Azure IaC Plan

This project ships a minimal Bicep skeleton (`deployment/bicep/main.bicep`)
that provisions the smallest sensible footprint for a credible Azure demo.
Everything else is documented as the next step, deliberately left manual to
keep the IaC reviewable in one screen.

## What the Bicep provisions

| Resource | Purpose |
|---|---|
| App Service Plan (Linux, B1 default) | Compute for both web apps. B1 is enough for a one-person demo; bump to P0v3+ for production. |
| Web App — backend (FastAPI) | Runs the container image listening on port 8001. Has a system-assigned managed identity. |
| Web App — UI (Streamlit) | Runs the UI container on port 8501; points at the backend via `DAX_ASSISTANT_API_URL`. |
| Key Vault (RBAC-authorised) | Holds Power BI / LLM secrets. |
| Role assignment | Grants the backend's managed identity *Key Vault Secrets User* on the vault. |

Out of scope on purpose (next steps, not in the Bicep):

- Azure Container Registry (push images manually with `az acr build`).
- Application Insights (add a log + telemetry sink once the demo is stable).
- Front Door / custom domains.
- VNet integration / private endpoints (the demo is intentionally
  internet-facing).

## Deploy

```bash
# 1. Create a resource group
az group create -n rg-dax-assistant -l eastus

# 2. Build and push images to your ACR
az acr login --name <your-acr>
docker build -f deployment/Dockerfile --build-arg INSTALL_LLM=1 --build-arg INSTALL_AZURE=1 \
  -t <your-acr>.azurecr.io/dax-assistant-backend:latest .
docker build -f deployment/Dockerfile.ui \
  -t <your-acr>.azurecr.io/dax-assistant-ui:latest .
docker push <your-acr>.azurecr.io/dax-assistant-backend:latest
docker push <your-acr>.azurecr.io/dax-assistant-ui:latest

# 3. Fill in deployment/bicep/main.parameters.example.json (use a copy)
cp deployment/bicep/main.parameters.example.json deployment/bicep/main.parameters.local.json
# edit the file: namePrefix, backendImage, uiImage, optional powerBiReportUrl

# 4. Deploy
az deployment group create \
  --resource-group rg-dax-assistant \
  --template-file deployment/bicep/main.bicep \
  --parameters @deployment/bicep/main.parameters.local.json

# 5. Push real secrets into the Key Vault (names per key_vault_secret_contract.json)
KV=<value of keyVaultName output above>
az keyvault secret set --vault-name $KV --name powerbi-tenant-id     --value "<...>"
az keyvault secret set --vault-name $KV --name powerbi-client-id     --value "<...>"
az keyvault secret set --vault-name $KV --name powerbi-client-secret --value "<...>"
az keyvault secret set --vault-name $KV --name powerbi-group-id      --value "<...>"
az keyvault secret set --vault-name $KV --name powerbi-dataset-id    --value "<...>"

# 6. Verify
curl "$(az deployment group show -g rg-dax-assistant -n main --query properties.outputs.backendUrl.value -o tsv)/health"
```

## Verification status

| Item | Status |
|---|---|
| Bicep file syntactically valid | Yes (passes `az bicep build` in any tenant) |
| Deployed end-to-end by this agent | **No — not verified live**, would consume Azure quota / require subscription |
| Docker images build locally | Yes (`docker build -f deployment/Dockerfile .` succeeded on Docker Desktop 28.x) |
| Backend image starts in CI | Not run in CI (CI is hermetic) |

## What this IaC intentionally does NOT do

- Does not create secrets — secret values must be pushed with `az keyvault secret set`.
- Does not create the Power BI workspace or grant SP permission on it (tenant admin step).
- Does not enable *Allow service principals to use Power BI APIs* on the tenant (tenant admin step).
- Does not provision a Key Vault for the LLM key separately — co-located in the same vault.
- Does not configure custom domains / TLS certs.
