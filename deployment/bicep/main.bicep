// Minimal Bicep skeleton for the Power BI DAX Assistant.
//
// Provisions:
//   - one App Service Plan (Linux, B1 by default)
//   - one Web App for the backend container image (port 8001)
//   - one Web App for the UI container image    (port 8501)
//   - one Key Vault (RBAC-authorised)
//   - role assignment so the backend's system-assigned managed identity can
//     read Key Vault secrets
//
// Out of scope on purpose: Azure Container Registry, Front Door, custom
// domains, application insights. Add those once the demo URL works.
//
// Secrets are NOT created here. Push real secret values manually with
// `az keyvault secret set` once the vault exists. See
// `deployment/deployment_checklist.md` for the secret names this project
// expects.

@description('Short name used as a prefix for every resource.')
@minLength(3)
@maxLength(12)
param namePrefix string = 'daxasst'

@description('Azure region for every resource.')
param location string = resourceGroup().location

@description('Container image reference for the FastAPI backend, e.g. myacr.azurecr.io/dax-assistant-backend:latest')
param backendImage string

@description('Container image reference for the Streamlit UI, e.g. myacr.azurecr.io/dax-assistant-ui:latest')
param uiImage string

@description('App Service Plan SKU. B1 is enough for a demo; bump to P0v3+ for production.')
param appServicePlanSku string = 'B1'

@description('Optional Power BI report URL exposed to the UI for iframe embed.')
param powerBiReportUrl string = ''

var planName     = '${namePrefix}-plan'
var backendName  = '${namePrefix}-backend'
var uiName       = '${namePrefix}-ui'
var keyVaultName = take('${namePrefix}-kv-${uniqueString(resourceGroup().id)}', 24)

resource plan 'Microsoft.Web/serverfarms@2024-04-01' = {
  name: planName
  location: location
  sku: {
    name: appServicePlanSku
  }
  kind: 'linux'
  properties: {
    reserved: true
  }
}

resource keyVault 'Microsoft.KeyVault/vaults@2024-04-01-preview' = {
  name: keyVaultName
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: {
      family: 'A'
      name: 'standard'
    }
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 7
    publicNetworkAccess: 'Enabled'
  }
}

resource backend 'Microsoft.Web/sites@2024-04-01' = {
  name: backendName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'DOCKER|${backendImage}'
      appSettings: [
        { name: 'WEBSITES_PORT', value: '8001' }
        { name: 'PORT', value: '8001' }
        { name: 'KEY_VAULT_NAME', value: keyVaultName }
        { name: 'HEALTH_CHECK_TOKEN', value: 'false' }
        // The actual Power BI / LLM secrets are stored in Key Vault. The
        // SecretProvider in app/auth/secrets.py resolves them at runtime via
        // DefaultAzureCredential. Do NOT bake values into IaC.
      ]
    }
  }
}

resource ui 'Microsoft.Web/sites@2024-04-01' = {
  name: uiName
  location: location
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'DOCKER|${uiImage}'
      appSettings: [
        { name: 'WEBSITES_PORT', value: '8501' }
        { name: 'DAX_ASSISTANT_API_URL', value: 'https://${backend.properties.defaultHostName}' }
        { name: 'POWERBI_REPORT_URL', value: powerBiReportUrl }
      ]
    }
  }
}

// Grant the backend's managed identity Key Vault Secrets User on the vault.
resource secretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, backend.id, 'Key Vault Secrets User')
  scope: keyVault
  properties: {
    // Built-in role: Key Vault Secrets User
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      '4633458b-17de-408a-b874-0445c86b69e6'
    )
    principalId: backend.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output backendUrl   string = 'https://${backend.properties.defaultHostName}'
output uiUrl        string = 'https://${ui.properties.defaultHostName}'
output keyVaultName string = keyVault.name
