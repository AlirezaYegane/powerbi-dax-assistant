# Project Showcase Summary — Power BI DAX Assistant

## Project title

Power BI DAX Assistant — Schema-Grounded Natural Language Analytics for
Power BI.

## Short pitch

A local-first analytics assistant that converts business questions into
validated DAX, executes them against a real Power BI semantic model, and
returns governed result tables with explanations — all behind a polished
Streamlit experience and a Power BI report companion.

## Why it matters

Business users can describe the analysis they need, but they often
cannot write DAX. This project bridges that gap without giving up
governance. It does not invent answers, it does not blindly execute
generated code, and every figure is computed by the same Power BI engine
that powers the dashboard.

## Key features

- Natural-language to DAX generation, grounded in the model card
- Real Power BI ExecuteQueries integration (`executeQueries` REST API) against a published model
- Multi-layer DAX validator (structural / reference / safety /
  compatibility) — fail-closed
- Safe unsupported-question handling
- Bounded auto-repair (suggestion patch; optional LLM rewrite)
- Result explanation in one business-readable sentence
- Premium Streamlit UI with clickable example chips, CSV export for
  results and audit log, schema explorer, Power BI report companion
- Audit logging with sensitive-value redaction
- Demo mode with an honest cached-result label
- Optional LLM extension and optional Azure deployment path

## Technical stack

- Python · FastAPI · Pydantic · httpx · Uvicorn
- Streamlit (custom design system) · Altair
- Power BI Service REST API · DAX · star-schema model
- Microsoft Entra ID service principal (auth)
- pytest · quality gate scripts
- Docker (verified locally)
- Optional: OpenAI / Anthropic / Azure OpenAI · Azure Key Vault · App Service · Bicep

## Architecture summary

```
Streamlit UI → FastAPI backend → schema service → DAX generator
                                             → validator
                                             → executor → Power BI executeQueries
                                             → audit log
```

## Interview Talking Points

- I built the project end to end: from de-risking Power BI
  `executeQueries`, through schema grounding, validation, and
  audit-aware execution.
- I treated validation as the product. The LLM is the smallest, most
  replaceable part; the engineering that makes the answer trustworthy is
  what matters.
- I added safe out-of-scope handling so the assistant never silently
  fabricates a Total Sales number.
- I added a Power BI report companion to the UI so the audience can see
  that the assistant and the dashboard agree.
- I delivered a credible local-first product and kept the Azure /
  Key Vault / Bicep path open as an optional production extension.

## Current quality status

- 100+ passing tests covering validator, generator, repair, executor,
  schema, secrets, `/health`, and UI helpers
- Phase 5 quality gate runs the full pipeline against the live Power BI
  model with bounded transient-error retry and full per-row metadata
- Phase 8 global gate validates file presence, secret absence, and doc
  coverage
- Backend Docker image build verified on Docker Desktop 28.x
