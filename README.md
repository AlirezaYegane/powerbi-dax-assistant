# Power BI DAX Assistant

A local-first analytics assistant that lets a business user ask sales
questions in plain English, generates schema-grounded DAX, validates it
against the real Power BI semantic model, executes it through the official
`executeQueries` REST API, and returns a real result table with a one-line
business answer. The DAX never escapes the model's allow-list, the query
never runs until validation passes, and the numbers always match the
governed dashboard.

![Main assistant experience](docs/images/streamlit_assistant_main.png)

---

## Why this matters

- **Removes the DAX bottleneck.** Business users get answers without waiting
  for a BI developer to write a measure.
- **Self-service that stays governed.** Every answer is computed by the
  Power BI semantic model itself — same measures, same row-level security,
  same numbers as the report.
- **No raw-data exposure.** The generation layer only ever sees the model
  card (tables, columns, measures, relationships), never raw rows.
- **Bridges dashboards and conversation.** A natural-language interface
  *plus* a dashboard companion view, both pointing at the same model.

---

## Screenshots

### Main assistant experience

![Result table and chart](docs/images/streamlit_result_table.png)
![Answer continued](docs/images/streamlit_answer_continued.png)

### Power BI report companion

![Power BI report overview](docs/images/powerbi_report_overview.png)
![Sales performance](docs/images/powerbi_sales_performance.png)
![Customer insights](docs/images/powerbi_customer_insights.png)

### Validation, schema and run details

![Validation detail](docs/images/streamlit_validation_detail.png)
![Schema panel](docs/images/streamlit_schema_panel.png)
![Run detail](docs/images/streamlit_run_detail.png)

---

## Architecture

```
Streamlit UI  ──►  FastAPI backend  ──►  Schema service
                                    ──►  DAX generator   (deterministic; optional LLM)
                                    ──►  Validator       (anti-hallucination gate)
                                    ──►  Executor        ──►  Power BI executeQueries
                                    ──►  Audit log
```

| Component | Responsibility |
|---|---|
| **Streamlit UI** | Question entry, clickable examples, DAX panel, validation badges, result table + CSV, schema explorer, Power BI screenshot companion |
| **FastAPI backend** | Orchestrates `/ask`, `/generate-dax`, `/validate-dax`, `/schema`, `/health`, `/audit/recent`, `/demo/*` |
| **Schema service** | Loads the model card and exposes the allow-list to the generator and validator |
| **DAX generator** | Schema-grounded query generation (deterministic intent router; optional LLM if a provider is configured) |
| **Validator** | Structural, reference, safety, and Power BI compatibility checks — fail-closed |
| **Executor** | Acquires the Entra ID token and calls Power BI `executeQueries`; normalises the response |
| **Audit log** | Per-request JSONL with sensitive metadata redacted |
| **Optional LLM provider** | OpenAI, Anthropic, or Azure OpenAI; enables free-form paraphrase support |
| **Optional Azure path** | Key Vault secret resolution, App Service container deployment, Bicep template |

Full diagram and design notes in [docs/architecture.md](docs/architecture.md).

---

## Local-first quickstart (Windows PowerShell)

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies (umbrella file installs core + UI + optional layers)
pip install -r requirements.txt

# 3. Configure Power BI access
copy .env.example .env
notepad .env   # fill in PBI_TENANT_ID, PBI_CLIENT_ID, PBI_CLIENT_SECRET,
               # PBI_WORKSPACE_ID, PBI_DATASET_ID

# 4. Start the backend
uvicorn app.main:app --reload --port 8001

# 5. In a second terminal, start the UI
streamlit run ui/streamlit_app.py

# 6. Run the test suite
pytest -q
```

On macOS / Linux replace `.\.venv\Scripts\Activate.ps1` with
`source .venv/bin/activate` and `copy` with `cp`.

For leaner installs use the split requirement files:
`pip install -r requirements-core.txt -r requirements-ui.txt`.

---

## Demo flow

1. **Ask a business question** — type, or click one of the recommended chips.
2. **Generated DAX appears** in a syntax-highlighted panel.
3. **Validation gate** runs structural / reference / safety / compatibility
   checks against the live model schema.
4. **`executeQueries`** runs the validated query against the published Power
   BI semantic model.
5. **The UI shows** the result table, a one-line business answer, and an
   auto-chart when the shape fits.
6. **The Power BI screenshots** beside the assistant show the same numbers
   on the governed dashboard.

---

## Quality gates and tests

- **100+ passing tests** covering validator, generator, repair loop,
  executor, schema service, secret provider, `/health`, and UI helpers.
- **Phase 5 quality gate** executes the full pipeline against the live
  Power BI semantic model and records intent, generation mode, validation,
  repair mode, attempts used, and confidence per question
  (`artifacts/phase5_quality_gate/report.json`).
- **Phase 8 global gate** checks file presence, secret absence, doc
  coverage, and pytest health (`artifacts/phase8_global_quality_gate/report.md`).
- **Backend Docker build** verified: `docker build -f deployment/Dockerfile .`
  on Docker Desktop 28.x.

```powershell
pytest -q
python scripts/run_phase5_quality_gate.py --max-questions 3
python scripts/run_phase8_4_global_quality_gate.py
```

---

## Optional extensions

These are production extension paths, not required for the local demo:

- **LLM generation and repair.** Set `LLM_PROVIDER=openai|anthropic|azure_openai`
  and the matching API key in `.env`. When enabled, free-form paraphrases
  are supported and the repair loop can rewrite invalid DAX with full
  context. When not enabled, the assistant uses the deterministic
  schema-grounded generator.
- **Azure Key Vault secrets.** Set `KEY_VAULT_NAME` (or `AZURE_KEY_VAULT_URL`)
  to resolve secrets via `DefaultAzureCredential` instead of `.env`.
- **Azure App Service + Bicep deployment.** A minimal IaC skeleton lives at
  [deployment/bicep/main.bicep](deployment/bicep/main.bicep); see
  [deployment/azure_iac_plan.md](deployment/azure_iac_plan.md).

---

## Scope statement

The agreed final delivery is **local-first and Power BI-backed**.
Azure live deployment and paid LLM execution are available as extension
paths but are not required for this handoff. The local demo runs against a
real Power BI semantic model with the deterministic schema-grounded
generator and the full validation, execution, and audit pipeline.

---

## Docs

- [Project report (two pages)](docs/project_report_two_page.md)
- [Architecture](docs/architecture.md)
- [Power BI model](docs/powerbi_model.md)
- [Power BI report integration](docs/powerbi_report_integration.md)
- [Screenshot capture guide](docs/screenshots_capture_guide.md)
- [Demo script](docs/demo_script.md)
- [Test cases](docs/test_cases.md)
- [Limitations](docs/limitations.md)
- [Azure setup (optional)](docs/azure_setup.md)
- [Azure IaC plan (optional)](deployment/azure_iac_plan.md)
- [Deployment checklist (optional)](deployment/deployment_checklist.md)
- [Final delivery checklist](docs/final_delivery_checklist.md)
- [Project showcase summary](docs/project_showcase_summary.md)

<!-- PHASE8_FINAL_DEMO_START -->
## Final Demo and Delivery Status

This release is the agreed local-first delivery. The assistant runs end to
end on a single developer machine, against a real published Power BI
semantic model, with the full pipeline: schema-grounded DAX generation,
validation, `executeQueries` execution, business explanation, and audit log.

### Demo modes

- **Live mode** — the default flow described above; runs through the local
  FastAPI backend and the live Power BI semantic model.
- **Demo mode** — cached results clearly labelled
  `Demo Mode — cached result, not live API`, available as a safety net for
  presentations on flaky networks.

### Highlights

- Real Power BI `executeQueries` integration against a published model
- Schema-grounded deterministic DAX generator with the validator as a
  fail-closed gate
- Safe unsupported-question handling (the assistant says "out of scope"
  rather than fabricating an answer)
- Bounded auto-repair with deterministic suggestion patching
- Audit log with sensitive-value redaction
- Premium Streamlit UI with clickable examples, CSV export, and a Power BI
  report companion
- Phase 5 quality gate with bounded transient-error retry and full per-row
  metadata
- 100+ passing tests, Phase 8 global gate green
- Backend container build verified on Docker Desktop 28.x
- Optional LLM extension (OpenAI / Anthropic / Azure OpenAI) and optional
  Azure Key Vault / App Service / Bicep deployment path

See [docs/demo_script.md](docs/demo_script.md),
[docs/final_delivery_checklist.md](docs/final_delivery_checklist.md),
[docs/project_showcase_summary.md](docs/project_showcase_summary.md), and
[docs/test_cases.md](docs/test_cases.md).
<!-- PHASE8_FINAL_DEMO_END -->
