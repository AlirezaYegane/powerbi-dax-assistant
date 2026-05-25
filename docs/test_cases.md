# Test Cases

## How to run

```bash
# Full static suite (no Power BI / no LLM required)
pytest -q

# Specific layers
pytest -q tests/test_validator.py tests/test_validator_hardening.py
pytest -q tests/test_generator.py tests/test_generator_semantic_intents.py
pytest -q tests/test_repair.py
pytest -q tests/test_ask_pipeline.py tests/test_ask_pipeline_repair.py
pytest -q tests/test_health_endpoint.py tests/test_secrets_provider.py

# End-to-end against the live Power BI semantic model
# (requires .env with PBI_* secrets and a published model)
python scripts/run_phase5_quality_gate.py
```

## Acceptance gates

| Gate | What it asserts | Artifact |
|---|---|---|
| Phase 4 generator gate | The 20 questions produce DAX that passes validation | `artifacts/phase4_quality_gate/report.json` |
| Phase 5 ask pipeline | All 20 questions execute against the real Power BI model | `artifacts/phase5_quality_gate/report.json` |
| Phase 7 deployment | Dockerfile / compose / container config exist | `artifacts/phase7_quality_gate/report.json` |
| Phase 8 global gate | File presence, pytest count, tag list, secret absence | `artifacts/phase8_global_quality_gate/report.json` |

## The 20 business questions

These are the canonical questions the demo and the quality gates rely on.
Each question is expected to produce DAX of the shape in the third column.
Numbers are the live values returned by the published Contoso-style model at
the time of writing — they will move if the dataset is regenerated.

| # | Question | Expected query shape | Expected metric / row shape |
|---:|---|---|---|
| 1 | Total sales overall | `EVALUATE ROW("Total Sales", [Total Sales])` | 1 row, 1 column, scalar |
| 2 | Total sales by product category | `SUMMARIZECOLUMNS('Product'[Category], "Total Sales", [Total Sales])` | ~6 rows, sorted by sales desc |
| 3 | Top 10 customers by sales | `TOPN(10, SUMMARIZECOLUMNS('Customer'[...], "Total Sales", [Total Sales]), [Total Sales], DESC)` | 10 rows |
| 4 | Sales by region | `SUMMARIZECOLUMNS('Store'[Region], "Total Sales", [Total Sales])` | ≥1 row |
| 5 | Monthly sales trend for 2023 | grouped by Year+Month, filtered to 2023 | ~12 rows |
| 6 | Year-over-year sales growth | `ROW("Sales YoY %", [Sales YoY %])` | 1 scalar |
| 7 | Gross margin % by category | `SUMMARIZECOLUMNS('Product'[Category], "Gross Margin %", [Gross Margin %])` | ~6 rows |
| 8 | Average order value by region | grouped by region with `[Avg Order Value]` | ≥1 row |
| 9 | Number of distinct customers | `ROW("Customer Count", [Customer Count])` | 1 scalar |
| 10 | Top 5 products by quantity sold | TOPN on `[Total Quantity]` by product | 5 rows |
| 11 | Sales YTD as of last month | `ROW("Sales YTD", [Sales YTD])` | 1 scalar |
| 12 | Which category has the highest margin %? | category group + ORDER BY `[Gross Margin %]` DESC | ~6 rows |
| 13 | Sales by store | `SUMMARIZECOLUMNS('Store'[StoreName], "Total Sales", [Total Sales])` | many rows |
| 14 | Quarterly sales for the last two years | grouped by Year + Quarter | ~16 rows |
| 15 | Compare this year vs last year total sales | `ROW("Total Sales", ..., "Sales LY", ..., "Sales YoY %", ...)` | 1 row, 3 columns |
| 16 | Bottom 10 products by sales | TOPN ASC by sales | 10 rows |
| 17 | Sales contribution % by category | `ADDCOLUMNS(SUMMARIZECOLUMNS(...), "Sales Contribution %", DIVIDE(...))` | ~6 rows |
| 18 | Average sales per customer | `ROW(... DIVIDE([Total Sales], [Customer Count]))` | 1 scalar |
| 19 | Sales by category and region | `SUMMARIZECOLUMNS('Product'[Category], 'Store'[Region], ...)` | ≥1 row |
| 20 | Highest sales month in 2023 | TOPN(1) on month group filtered to 2023 | 1 row |

## Adversarial / safety cases

These are exercised by `tests/test_validator.py` and `tests/test_validator_hardening.py`:

- Unknown table → `UNKNOWN_TABLE` with a fuzzy suggestion.
- Unknown column → `UNKNOWN_COLUMN` with a fuzzy suggestion.
- Unknown measure → `UNKNOWN_MEASURE`.
- Multi-statement query → `MULTI_STATEMENT_NOT_ALLOWED`.
- Markdown-wrapped output → `MARKDOWN_NOT_ALLOWED`.
- `DEFINE MEASURE …` in a query → `MEASURE_DEFINITION_NOT_ALLOWED`.
- Direct full-table `EVALUATE TableName` → `UNBOUNDED_TABLE_EXPORT`.
- `TOPN(0, …)` or oversized TOPN → `INVALID_TOPN_VALUE` / `TOPN_LIMIT_EXCEEDED`.

## Unsupported / safe-fallback cases

Exercised by `tests/test_generator.py`:

- Empty question → `intent=unsupported_question`, `supported=False`, empty DAX.
- "How is the weather on Mars?" → `intent=unsupported_question`, no silent
  Total Sales fallback.

## Repair cases

Exercised by `tests/test_repair.py`:

- Markdown-fenced DAX → fences stripped, EVALUATE prefixed.
- Suggested replacement (`[Totl Sales]` → `[Total Sales]`) applied literally.
- LLM-enabled mock returns a fully corrected query; mode reported as
  `llm_repair`.
- No suggestion available and LLM disabled → no-op, `applied=False`.

## Secret provider cases

Exercised by `tests/test_secrets_provider.py`:

- No external vault configured → reads from environment.
- External vault configured → prefers the vault and falls back to env on
  failure.
- Neither source has a value → returns the default.
- `SecretLookup.__repr__` never includes the secret value.

## Health endpoint cases

Exercised by `tests/test_health_endpoint.py`:

- Returns a structured dependency report with the expected top-level keys.
- Does not leak `OPENAI_API_KEY` or `POWERBI_CLIENT_SECRET` values in its body.
- Skips the live token probe unless `HEALTH_CHECK_TOKEN=true`.
