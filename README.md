# Power BI DAX Assistant

A local-first natural-language assistant for Power BI. A user types a sales
question; the system generates a schema-grounded DAX query, validates it
against the real semantic model, executes it through the Power BI
`executeQueries` REST API, and returns a governed result with a one-line
business answer.

![Main assistant experience](docs/images/streamlit_assistant_main.png)

---

## 1. Project Summary

The assistant runs entirely on a local developer machine and talks to a
published Power BI semantic model. Every answer is computed by Power BI
itself — same measures, same time intelligence, same numbers as the
governed report. The DAX never escapes the model's allow-list, and the
validator runs before any query reaches Power BI.

## 2. Assessment Context

This project was built as a technical assessment for **Agile Insights**.
The brief was to demonstrate skills across Power BI modelling, DAX
generation, REST integration, validation engineering, testing, and product
delivery. The deliverable is intentionally local-first: one FastAPI
service, one Streamlit UI, one published Power BI model, and a clear
pipeline between them.

## 3. Core Capabilities

- **Schema-grounded DAX generation.** The generator only references
  tables, columns, and measures present in the model card; it prefers
  existing measures over recomputing business logic.
- **Fail-closed validation gate.** Structural, reference, safety, and
  Power BI compatibility checks. Unknown tables, unknown columns,
  unknown measures, multi-statement queries, and unbounded scans are
  rejected with precise error codes and fuzzy suggestions.
- **Real Power BI execution.** Queries run through the official
  `executeQueries` REST API against the published semantic model.
- **Safe unsupported-question handling.** If the assistant cannot ground
  a question, it returns an explicit "out of scope" response rather than
  fabricating a Total Sales number.
- **Bounded auto-repair.** Deterministic suggestion repair (and an
  optional LLM rewrite when configured) capped at a small attempt count.
- **Audit log** per request, with sensitive metadata redacted.
- **Premium Streamlit UI** with clickable example chips, CSV export, a
  schema explorer, and a Power BI report companion.
- **Quality gates** covering the validator, the generator, the full
  `/ask` pipeline against the live model, and a global project gate.

## 4. Architecture Overview

```
Streamlit UI ─► FastAPI backend ─► Schema service
                                ─► DAX generator   (schema-grounded; optional LLM)
                                ─► Validator       (fail-closed gate)
                                ─► Executor        ─► Power BI executeQueries
                                ─► Audit log
```

| Component | Responsibility |
|---|---|
| Streamlit UI | Question entry, clickable examples, DAX panel, validation badges, result table, CSV export, schema explorer, Power BI report companion |
| FastAPI backend | Orchestrates `/ask`, `/generate-dax`, `/validate-dax`, `/schema`, `/health`, `/audit/recent`, `/demo/*` |
| Schema service | Loads the model card and exposes the allow-list to generator and validator |
| DAX generator | Schema-grounded query generation; deterministic intent router with an optional LLM provider |
| Validator | Structural, reference, safety, and Power BI compatibility checks |
| Executor | Acquires a Microsoft Entra ID token and calls `executeQueries`; normalises the response |
| Audit log | Per-request JSONL with sensitive metadata redacted |
| Optional LLM provider | OpenAI or Anthropic — enables free-form paraphrase support |

The full diagram and design notes live in [docs/architecture.md](docs/architecture.md).

## 5. Local Setup

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
notepad .env   # fill in the variables listed below
```

macOS / Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
$EDITOR .env
```

For a leaner install you can use the split files:
`pip install -r requirements-core.txt -r requirements-ui.txt`.

## 6. Environment Variables

The assistant requires a published Power BI semantic model and a
Microsoft Entra ID app registration that the Power BI tenant authorises
to call the `executeQueries` REST API.

| Variable | Purpose |
|---|---|
| `PBI_TENANT_ID` | Microsoft Entra tenant ID for the Power BI workspace |
| `PBI_CLIENT_ID` | Entra app registration client ID |
| `PBI_CLIENT_SECRET` | Entra app registration client secret |
| `PBI_WORKSPACE_ID` | Power BI workspace (group) ID containing the dataset |
| `PBI_DATASET_ID` | Published semantic model (dataset) ID |
| `DAX_ASSISTANT_API_URL` | Base URL for the Streamlit UI to call the backend (default `http://127.0.0.1:8001`) |
| `POWERBI_REPORT_URL` | Optional — embed URL for the published Power BI report |
| `USE_LLM_GENERATOR` | Optional — set to `false` to force the deterministic generator |
| `LLM_PROVIDER` | Optional — `openai` or `anthropic` |
| `LLM_MODEL` | Optional — model name for the chosen provider |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | Optional — only if the LLM provider is enabled |

A full template lives in `.env.example`. Do not commit `.env`.

## 7. Running the API

```powershell
uvicorn app.main:app --reload --port 8001
```

Sanity-check the backend:

```powershell
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8001/schema
```

## 8. Running the Streamlit UI

In a second terminal:

```powershell
streamlit run ui/streamlit_app.py
```

The UI defaults to `http://localhost:8501` and calls the backend at the
URL given by `DAX_ASSISTANT_API_URL`.

## 9. Running Tests / Quality Gates

```powershell
# Full static suite (no Power BI / no LLM required)
pytest -q

# End-to-end against the live Power BI semantic model (requires .env)
python scripts/run_phase5_quality_gate.py --max-questions 3

# Project-wide gate: file presence, secret absence, doc coverage, pytest count
python scripts/run_phase8_4_global_quality_gate.py
```

Expected results: 100+ tests passing, Phase 5 mini gate reports a 100%
pass rate against the live model, Phase 8 global gate reports
`status: passed`.

## 10. Demo Flow

1. Type a sales question or click one of the recommended chips.
2. The generated `EVALUATE` query appears in the DAX panel.
3. The validation gate runs structural / reference / safety /
   compatibility checks against the live allow-list.
4. The executor calls `executeQueries` on the published Power BI model.
5. The UI shows the result table, an auto-chart when the shape fits, and
   a one-line business answer.
6. The Power BI report companion screenshots beside the assistant show
   the same model answering the same question on the governed
   dashboard.

A full script for the 5-minute and 10-minute demo flows lives in
[docs/demo_script.md](docs/demo_script.md).

## 11. UI Test Video

A short demo / testing recording of the Streamlit UI lives at the path
below. Drop the file into place (recommended name: `ui-demo.mp4`) before
the assessment review.

[UI Demo Video](docs/demo/video/ui-demo.mp4)

## 12. Important Project Files

| Path | Purpose |
|---|---|
| `app/main.py` | FastAPI application + routes |
| `app/services/generator.py` | Schema-grounded DAX generator |
| `app/services/validator.py` | Multi-layer DAX validator |
| `app/services/executor.py` | Power BI `executeQueries` client |
| `app/services/ask_pipeline.py` | End-to-end `/ask` orchestration |
| `app/services/repair.py` | Bounded repair loop |
| `app/services/audit.py` | Audit log writer with redaction |
| `app/auth/entra.py` | Microsoft Entra ID client-credentials token |
| `ui/streamlit_app.py` | Streamlit UI |
| `schema/model_card.json` | Allow-list consumed by generator + validator |
| `schema/business_glossary.json` | Business-term to measure/column mapping |
| `schema/execute_limits.json` | Validator and execution policy |
| `powerbi/model.pbix` | Power BI semantic model |
| `powerbi/measures.dax` | Hand-authored measures |
| `tests/` | pytest suite |
| `scripts/run_phase5_quality_gate.py` | Live-pipeline quality gate |
| `scripts/run_phase8_4_global_quality_gate.py` | Global project gate |
| `docs/` | Documentation set |

## 13. Limitations / Notes

- The assistant is read-only and intentionally scoped to aggregation,
  group-by, simple filters, and basic time intelligence over the
  existing measures.
- The deterministic generator covers a curated set of canonical business
  questions plus paraphrases via the business glossary. Free-form
  questions outside that set are either handled by the optional LLM
  extension or surfaced as an explicit "out of supported scope" response.
- The "Contoso-style" dataset under `data/processed/` is synthesised for
  reproducibility (see `scripts/generate_phase1_sales_data.py`); it has
  the same star-schema shape but locally generated values.
- `executeQueries` enforces a per-call row cap and rejects multi-
  statement queries; the validator enforces the bounded-query rule via
  `schema/execute_limits.json`.
- The Power BI tenant must allow service-principal access to the Power
  BI APIs and grant the app registration access to the workspace.

Full reference docs:

- [Architecture](docs/architecture.md)
- [Power BI model](docs/powerbi_model.md)
- [Power BI report integration](docs/powerbi_report_integration.md)
- [Screenshot capture guide](docs/screenshots_capture_guide.md)
- [Demo script](docs/demo_script.md)
- [Test cases](docs/test_cases.md)
- [Limitations](docs/limitations.md)
- [Two-page project report](docs/project_report_two_page.md)

<!-- PHASE8_FINAL_DEMO_START -->
## Final Demo and Delivery Status

This is the local-first delivery for the Agile Insights technical
assessment. The assistant runs end to end on a single developer machine
against a real published Power BI semantic model, with the full pipeline:
schema-grounded DAX generation, validation, `executeQueries` execution,
business explanation, and audit log.

### Demo modes

- **Live mode** — the default flow; runs through the local FastAPI
  backend and the live Power BI semantic model.
- **Demo mode** — cached results clearly labelled
  `Demo Mode — cached result, not live API`, available as a safety net
  for presentations on flaky networks.

### Highlights

- Real Power BI `executeQueries` integration against a published model
- Schema-grounded deterministic DAX generator with the validator as a
  fail-closed gate
- Safe unsupported-question handling
- Bounded auto-repair with deterministic suggestion patching
- Audit log with sensitive-value redaction
- Premium Streamlit UI with clickable examples, CSV export, and a Power
  BI report companion
- Phase 5 quality gate with bounded transient-error retry and full
  per-row metadata
- 100+ passing tests, Phase 8 global gate green

See [docs/demo_script.md](docs/demo_script.md),
[docs/final_delivery_checklist.md](docs/final_delivery_checklist.md), and
[docs/project_showcase_summary.md](docs/project_showcase_summary.md).
<!-- PHASE8_FINAL_DEMO_END -->
