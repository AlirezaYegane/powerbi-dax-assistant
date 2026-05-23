# Phase 3 — DAX Validator

## Purpose

The DAX Validator prevents unsafe or hallucinated DAX from being executed against the Power BI semantic model.

The validator checks:

1. Structural correctness
2. Table, column, and measure references
3. Safety and boundedness
4. Compatibility with the project execution policy

## Main endpoint

`POST /validate-dax`

Example request:

```json
{
  "dax": "EVALUATE ROW(\"Total Sales\", [Total Sales])"
}
Example response:

{
  "status": "passed",
  "passed": true,
  "errors": [],
  "warnings": [],
  "references": {
    "tables": [],
    "columns": [],
    "measures": ["[Total Sales]"]
  }
}
Rejected examples
Missing EVALUATE
Markdown-wrapped output
Multi-statement DAX
Fake table references
Fake column references
Fake measure references
Direct full-table export such as EVALUATE Sales
Blocked patterns such as DEFINE MEASURE
Why this matters

The assistant must never execute LLM-generated DAX unless the validator passes it first.

## Phase 3.2 Hardening Additions

The validator now also returns:

- `query_shape`
- `repair_context`
- TOPN policy checks
- direct fake table detection
- direct full-table export rejection
- ORDER BY reference validation
- repair-friendly suggestions

Supported query shapes:

- `single_row`
- `summarizecolumns`
- `topn`
- `direct_table_export`
- `unknown`

The `repair_context` payload is designed for the later auto-repair loop. It includes:

- error codes
- warning codes
- suggested replacements
- policy limits
- detected references
- repair hints

This ensures Phase 5 can repair invalid generated DAX without executing unsafe or hallucinated queries.
