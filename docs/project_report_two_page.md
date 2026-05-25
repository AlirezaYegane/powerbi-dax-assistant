# Azure-Powered Power BI DAX Assistant — Project Report

## 1. Project Overview

The Power BI DAX Assistant is a local-first analytics assistant for Power BI
sales models. A business user types a question in plain English; the system
generates a schema-grounded DAX query, validates it against the live model
allow-list, executes it through the official `executeQueries` REST API, and
returns a real result table together with a one-line business answer.

It is built as a small, opinionated product: one FastAPI service, one
Streamlit UI, one published Power BI semantic model, and a clear pipeline
between them. The DAX never escapes the model's allow-list, the query never
runs until validation passes, and every answer is computed by the same
Power BI engine that powers the governed report.

![Main assistant experience](images/streamlit_assistant_main.png)

## 2. Business Value

- **Removes the DAX bottleneck.** Analysts and decision-makers stop waiting
  for a BI developer to author a measure or fix a slicer.
- **Self-service that stays governed.** Every figure comes from the
  semantic model — same measures, same time intelligence, same row-level
  security as the official report.
- **No raw-data exposure.** The generation layer sees a compact model card
  (tables, columns, measures, relationships), never raw rows.
- **Trust through validation.** A multi-layer validator rejects fake
  tables, fake columns, fake measures, unbounded scans, and
  multi-statement queries before they ever reach Power BI.
- **Bridges dashboards and conversation.** The assistant sits next to the
  Power BI report so users can move fluidly between asking a question and
  reading the dashboard, with the numbers matching by construction.

## 3. System Architecture

```
Streamlit UI  ──►  FastAPI backend  ──►  Schema service
                                    ──►  DAX generator   (deterministic; optional LLM)
                                    ──►  Validator       (fail-closed gate)
                                    ──►  Executor        ──►  Power BI executeQueries
                                    ──►  Audit log
```

| Component | Responsibility |
|---|---|
| Streamlit UI | Question entry, clickable examples, DAX panel, validation badges, result table + CSV, schema explorer, Power BI screenshot companion |
| FastAPI backend | Orchestrates `/ask`, `/generate-dax`, `/validate-dax`, `/schema`, `/health`, `/audit/recent`, `/demo/*` |
| Schema service | Loads and validates the model card; exposes the allow-list to generator and validator |
| DAX generator | Schema-grounded query generation — deterministic intent router with an optional LLM provider |
| Validator | Structural, reference, safety and Power BI compatibility checks |
| Executor | Acquires the Entra ID token and calls `executeQueries`; normalises the response |
| Audit log | Per-request JSONL with sensitive metadata redacted |
| Power BI semantic model | The single source of truth — same model that powers the report |
| Optional LLM provider | OpenAI, Anthropic, or Azure OpenAI; enables free-form paraphrase support |
| Optional Azure path | Key Vault secret resolution, App Service container deployment, Bicep template |

## 4. Key Engineering Highlights

- **Real Power BI integration.** The executor speaks the official
  `executeQueries` REST API against a published model and returns
  governed, real numbers — not LLM hallucinations.
- **Schema-grounded generation.** The generator only ever references
  tables, columns, and measures that exist in the model card, and prefers
  existing measures over recomputing business logic.
- **Anti-hallucination validator.** Four layered checks (structural,
  reference, safety, compatibility) with fuzzy suggestions and explicit
  error codes. Fail-closed by design.
- **Safe unsupported-question handling.** When the assistant can't ground
  a question, it returns an explicit out-of-scope response rather than
  silently answering with Total Sales.
- **Bounded fallback and repair.** The repair loop applies deterministic
  suggestion patches (and an optional LLM rewrite when configured), capped
  at the configured `max_repair_attempts`. Nothing un-validated ever runs.
- **Retry-aware quality gate.** The Phase 5 gate retries transient Power
  BI network errors with bounded backoff and records intent, generation
  mode, validation status, repair mode, attempts used, and a calibrated
  confidence reason per question.
- **Audit logging.** Every request emits a JSONL event with
  sensitive-value redaction.
- **Premium Streamlit UI.** Hand-built design system (Inter typography,
  one indigo accent, clean badge taxonomy, dark DAX code panel,
  professional state cards). Real clickable example chips. CSV export
  for results and audit log.
- **Power BI report companion.** Curated screenshots beside the assistant
  show the same model answering the same business questions on the
  dashboard.
- **Automated tests and quality gates.** 100+ passing tests covering
  validator, generator, repair, executor, schema, secrets, `/health`, and
  UI helpers. The Phase 8 global gate validates file presence, secret
  absence in tracked files, and doc coverage.

## 5. Demo Workflow

1. The user types or clicks a recommended question.
2. The schema-grounded generator produces a single `EVALUATE` query.
3. The validator runs structural, reference, safety, and compatibility
   checks against the live allow-list.
4. The executor calls `executeQueries` on the published Power BI model.
5. The UI shows the result table, an auto-chart when shape fits, a
   one-line business answer, and the validation status.
6. The Power BI screenshots beside the assistant give the audience a
   visual reference that the assistant and the dashboard agree.

![Power BI report overview](images/powerbi_report_overview.png)

## 6. Final Delivery Scope

The agreed final delivery is **local-first and Power BI-backed**. The
project runs end to end on a single developer machine, against a real
published Power BI semantic model, with the full validation, execution,
and audit pipeline.

- **LLM mode is an optional extension.** The deterministic schema-grounded
  generator covers the demo reliably. When an LLM provider key is
  available, the LLM path is automatically used for free-form paraphrases
  and richer repair, with safe fallback to the deterministic path.
- **Azure deployment is an optional extension.** Key Vault secret
  resolution, container Dockerfiles, an App Service deployment checklist,
  and a Bicep IaC skeleton are included for the production path. They are
  not required for the agreed handoff.

## 7. Final Outcome

The project ships as a credible, demo-ready Power BI analytics assistant:
governed natural-language access to a real semantic model, with a
production-aware architecture, a polished Streamlit experience, a Power BI
report companion, and clear extension paths to Azure and to an LLM
provider when those become useful. Numbers come from the real model;
queries that would hallucinate never run; the demo holds up under
scrutiny.
