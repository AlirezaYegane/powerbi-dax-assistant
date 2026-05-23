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
