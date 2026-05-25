# Architecture

> A governed natural-language → DAX query layer over a real Power BI semantic
> model. The "AI" part is the smallest and most replaceable component; the
> engineering that makes the system trustworthy is the product.

## Components

| Component | Responsibility | Lives in |
|---|---|---|
| **Streamlit UI** | Question entry, clickable example chips, DAX panel, validation badges, result table, CSV export, schema explorer, Power BI report embed/screenshot | `ui/streamlit_app.py` |
| **FastAPI backend** | Orchestrates the pipeline; exposes `/ask`, `/generate-dax`, `/validate-dax`, `/schema`, `/health`, `/demo/*`, `/audit/recent` | `app/main.py`, `app/routers/` |
| **Schema service** | Loads and validates the model card, exposes the allow-list to the generator and validator | `app/services/schema_service.py`, `schema/model_card.json` |
| **Prompt builder** | Builds the LLM system + user prompt from model card, business glossary, and few-shot examples | `app/services/prompt_builder.py` |
| **LLM interface** | Provider-agnostic LLM client (OpenAI, Anthropic, Azure OpenAI). Exposes `generate_dax_via_llm` and `repair_dax_via_llm`. | `app/services/llm_interface.py` |
| **DAX generator** | Public `generate_dax(question)`. Picks LLM when configured; falls back to a deterministic rule generator; returns explicit `unsupported` for out-of-scope questions. | `app/services/generator.py` |
| **DAX validator** | Layered structural / reference / safety / compatibility checks against the schema allow-list. Fail-closed. | `app/services/validator.py` |
| **Repair loop** | LLM-driven repair when configured; deterministic suggestion repair as fallback; capped at `max_repair_attempts`. | `app/services/repair.py` |
| **Executor** | Acquires Entra ID token (Key Vault or env), calls Power BI `executeQueries`, normalises the response. | `app/services/executor.py`, `app/auth/entra.py` |
| **Explainer** | Produces a one-sentence business answer from the result table. | `app/services/explainer.py` |
| **Audit log** | Per-request JSONL log with sensitive-value redaction. | `app/services/audit.py`, `artifacts/audit/requests.jsonl` |
| **Demo mode** | Cached responses for live presentations; clearly labelled "Demo Mode — cached result, not live API". | `app/services/demo_mode.py`, `schema/demo_cache.json` |
| **Secret provider** | `SecretProvider` resolves secrets from Azure Key Vault (when `KEY_VAULT_NAME` / `AZURE_KEY_VAULT_URL` is set) with `.env` fallback. | `app/auth/secrets.py` |

## Request lifecycle

```
                          ┌──────────────────────────────────────────────┐
                          │              Streamlit UI                      │
                          │  question · DAX · validation · result · embed  │
                          └───────────────┬───────────────────────────────┘
                                          │  POST /ask  {question}
                                          ▼
        ┌─────────────────────────── FastAPI Backend ───────────────────────────┐
        │                                                                        │
        │   ┌────────────┐  schema   ┌──────────────────────────┐   raw DAX     │
        │   │  Schema    │──────────▶│ Generator                │──────────┐    │
        │   │  Service   │  +allow   │  • LLM via prompt_builder│          │    │
        │   └─────┬──────┘  list     │  • deterministic fallback│          ▼    │
        │         │                  │  • explicit unsupported  │   ┌──────────┐│
        │         │                  └──────────────────────────┘   │Validator ││
        │         └───────────────────────────────────────────────▶ │ exists?  ││
        │                                                            │ safe?    ││
        │                                                            └────┬─────┘│
        │                                          pass │                 │     │
        │                                               ▼                 ▼     │
        │                                       ┌──────────────┐   fail        │
        │                                       │   Executor   │   ┌────────┐  │
        │                                       └──────┬───────┘   │ Repair │  │
        └──────────────────────────────────────────────┼───────────│ LLM/sub│──┘
                                                       │           └────────┘
                          token ◀── Entra ID SP        ▼  (max_repair_attempts)
                          secrets ◀── Key Vault   ┌──────────────────┐
                                                  │  Power BI Service│
                                                  │  Semantic Model  │◀── Contoso-style data
                                                  └──────────────────┘
```

## Generation modes

The `/ask` response always reports `generation_mode`:

| Mode | When | Confidence ceiling |
|---|---|---|
| `llm` | `USE_LLM_GENERATOR=true` and a provider is configured | 0.85 |
| `deterministic_fallback` | No LLM configured, intent matches a built-in rule | 0.80 |
| `unsupported` | No intent matched and no LLM available | 0.00 |

And `repair_mode`:

| Mode | When |
|---|---|
| `none` | First-try validation passed |
| `llm_repair` | An LLM produced a corrected query that validated |
| `suggestion_repair` | Deterministic literal-replacement fixed the query |
| `failed` | Repair attempted but never produced a valid query |

## Why we *deliberately* did not build

- **No AKS / Synapse / Data Factory / Functions.** A single-fact star schema
  doesn't justify any of them.
- **No bespoke front-end framework.** Streamlit is the right call when the
  differentiator is the validation layer, not the UI toolkit.
- **No real-time write path.** The assistant is read-only by construction;
  DAX queries cannot mutate the model and the validator rejects `DEFINE MEASURE`.
- **No vector store.** The model card + business glossary fit in a single
  prompt; retrieval would add latency without changing answers.
- **No mocked database tests for the executor.** The executor is exercised
  end-to-end against the live Power BI Service in the Phase 5 quality gate
  (`artifacts/phase5_quality_gate/report.json`).

## Failure isolation

- An LLM outage degrades to deterministic fallback; the system stays up.
- A schema reload error degrades `/health` to `degraded` but `/demo/*` still serves cached results.
- A Power BI API outage surfaces in the UI as a friendly retry message; demo
  mode is one toggle away.
- Validation never short-circuits: every query passes through the same four
  layers before reaching Power BI.
