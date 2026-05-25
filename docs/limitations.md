# Limitations

A short, honest list of the boundaries of this release. These do not
affect the agreed local-first delivery — they describe scope and
extension paths.

## Scope

- The assistant is **read-only**. It only generates `EVALUATE` queries
  that reference existing tables, columns, and measures. It cannot
  create or change measures.
- The supported question shape is aggregation, group-by, simple filters,
  and basic time intelligence over the existing measures. Multi-step
  reasoning and "what-if" scenarios are intentionally out of scope.
- The deterministic generator covers a curated set of ~20 canonical
  business questions and common paraphrases through the business
  glossary. Free-form questions outside that set are handled either by
  the optional LLM extension (when configured) or by an explicit
  "out of supported scope" response — never by silently fabricating a
  Total Sales answer.

## Power BI tenant

- `executeQueries` requires the dataset to be published to Power BI
  Service (Pro / PPU / Premium) and the *Allow service principals to use
  Power BI APIs* tenant setting to be enabled for the service
  principal's security group. On a managed corporate tenant where you
  are not admin, this may not be possible — use a personal dev tenant
  for the demo.
- `executeQueries` enforces a per-call row cap (currently around 100k
  rows) and rejects multi-statement queries. The validator enforces the
  bounded-query rule via `schema/execute_limits.json`.

## Data

- The "Contoso-style" dataset under `data/processed/` is synthesised for
  reproducibility (see `scripts/generate_phase1_sales_data.py`). It has
  the same shape and an identical star schema, but customer / product /
  sales values are generated locally.

## Optional extensions

These are deliberately optional in the agreed delivery:

- **LLM mode** (`USE_LLM_GENERATOR=true` + `LLM_PROVIDER=...`).
  The assistant works without an LLM by using the deterministic
  schema-grounded generator. When an LLM provider key is available, the
  LLM path is used automatically for free-form paraphrases and richer
  repair, with safe fallback to the deterministic path if the call
  fails.
- **Azure Key Vault** (`KEY_VAULT_NAME` or `AZURE_KEY_VAULT_URL`).
  The `SecretProvider` resolves secrets from Key Vault via
  `DefaultAzureCredential` when configured, and otherwise reads from
  environment variables.
- **Azure App Service / Bicep deployment.** A minimal Bicep skeleton and
  a deployment checklist are included for the production path. They are
  not exercised in the local demo.

## What this project is not

- It is not a multi-model orchestration framework.
- It is not a Power BI replacement — it sits alongside the report.
- It does not perform write-back to the model.
- It does not use a vector store; the model card and glossary fit
  comfortably in a single prompt.

See `docs/architecture.md` for the full list of things this project
deliberately did not over-engineer.
