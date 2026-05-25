# Demo Script — Power BI DAX Assistant

This is the local-first demo flow. The assistant runs on a single
developer machine, the FastAPI backend talks to the published Power BI
semantic model via `executeQueries`, and the Streamlit UI presents the
generated DAX, validation status, real result, and explanation.

## Demo goal

Show that a business user can ask a sales question in plain English and
get a real, governed, validated Power BI answer — without writing DAX and
without hallucinated results. The Power BI report screenshots beside the
assistant prove that the assistant and the dashboard agree on the
numbers.

## 5-Minute Demo Flow

### 1. Frame the problem (30s)

Business users often know the question they need to answer but can't
write DAX. BI developers become a bottleneck, and self-service tools
either expose raw data or hallucinate. This assistant gives a natural-
language interface over a real Power BI semantic model, with validation
that runs before any query reaches the model.

### 2. Architecture in one breath (30s)

> Streamlit UI → FastAPI backend → schema-grounded DAX generator →
> validator → Power BI `executeQueries` → result + audit log.

The DAX never escapes the model's allow-list. Validation is fail-closed.

### 3. Live question (90s)

Type or click:

> **Total sales by product category**

Walk through what appears:

- The generated `EVALUATE SUMMARIZECOLUMNS(...)` in the DAX panel.
- The green **Validation · Passed** badge with the structural / reference
  / safety / compatibility breakdown in the expander.
- The live result table from Power BI and the auto-chart.
- The one-line business answer.
- The Power BI report companion screenshot beside the assistant —
  numbers match the dashboard.

### 4. A safer, more interesting question (60s)

> **Which category has the highest margin %?**

Show that the assistant prefers the existing `[Gross Margin %]` measure
instead of recomputing margin by hand, and that the answer matches the
governed metric.

### 5. Demonstrate the validation gate (60s)

Briefly mention what is *not* allowed: fake tables, fake columns, fake
measures, multi-statement queries, unbounded full-table exports, and
`DEFINE MEASURE` blocks. The validator rejects all of these before any
network call to Power BI.

If time permits, switch the sidebar **Demo mode** toggle on and re-run
to show that demo mode is honestly labelled
`Demo Mode — cached result, not live API`.

### 6. Close (30s)

Close on the engineering posture:

- Schema-grounded DAX generation
- Multi-layer validation gate driven by the DAX Validator service
- Real Power BI ExecuteQueries execution against a published model
- Audit log with sensitive-value redaction
- 100+ passing tests at the current milestone
- Local-first delivery, with optional Azure Key Vault / App Service /
  Bicep deployment paths and an optional LLM provider available
  whenever they become useful

## 10-Minute Demo Flow

For a longer demo, add:

### A. Schema grounding (90s)

Open the **Model schema** card and walk through the tables, measures,
and relationships. Emphasise that the generator and validator are both
driven from this allow-list.

### B. Auto-repair (60s)

Show the run details and explain that the repair loop applies
deterministic suggestion patches, capped at the configured
`max_repair_attempts`. Mention that an LLM repair path is enabled
automatically when an LLM provider is configured.

### C. Audit log + CSV exports (60s)

Open the **Recent audit events** card to show per-request logging with
sensitive metadata redacted, and the CSV export button. Show the result
panel's own CSV download for downstream analysis.

### D. Power BI report companion (60s)

Switch focus to the report screenshots and confirm visually that the
assistant's answer matches the dashboard.

### E. Production-aware architecture (60s)

Mention the optional extension paths:

- Azure Key Vault for secret resolution
- App Service container deployment with Bicep
- Optional LLM provider for free-form paraphrase support

These are extension paths and are not required for the local demo.

## Best demo questions

1. Total sales overall
2. Total sales by product category
3. Top 10 customers by sales
4. Sales by region
5. Monthly sales trend for 2023
6. Year-over-year sales growth
7. Gross margin % by category
8. Average order value by region
9. Number of distinct customers
10. Highest sales month in 2023

## Failure-safe demo plan

If the network or Power BI service is flaky:

1. State plainly that live mode depends on Power BI Service availability.
2. Toggle **Demo mode** in the sidebar.
3. Point to the visible `Demo Mode — cached result, not live API` label.
4. Run the same question — the assistant serves the cached, labelled
   answer for the audience.
5. Open **Recent audit events** to show that the demo answer was logged
   with `mode = "demo"`.

## One-sentence summary

A local-first natural-language-to-DAX assistant for Power BI, with
schema-grounded generation, fail-closed validation, real `executeQueries`
execution, audit logging, a Power BI report companion, and optional
production extensions for Azure and for an LLM provider.
