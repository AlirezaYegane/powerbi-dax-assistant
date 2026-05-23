# Phase 4.2 — Prompt-ready Generator Layer

## Goal

Prepare the NL-to-DAX generator for LLM integration without depending on an LLM provider yet.

This layer builds a grounded prompt context from:

- the real Power BI semantic model schema
- business glossary mappings
- few-shot DAX examples
- strict output rules
- optional candidate DAX for repair or improvement

## Endpoint

```http
POST /generate-dax/prompt-context
Why this exists

The deterministic generator from Phase 4.1 gives a reliable baseline.

The prompt-ready layer from Phase 4.2 prepares the system for more flexible LLM generation while keeping the same safety philosophy:

generated DAX must be schema-grounded
generated DAX must pass the validator
generated DAX must never be executed before validation
Output rules

The prompt explicitly instructs the LLM to:

return only one DAX query
start with EVALUATE
avoid markdown fences
avoid explanations
avoid measure/table/column definitions
use only known schema references
prefer existing measures
use SUMMARIZECOLUMNS for grouped results
use TOPN for ranked results
Files
app/services/prompt_builder.py
app/services/llm_interface.py
schema/few_shot_examples.json
tests/test_prompt_builder.py
tests/test_prompt_context_api.py
