# Project Showcase Summary — Power BI DAX Assistant

## Project Title

Power BI DAX Assistant — Schema-Grounded Natural Language Analytics for Power BI

## Short Pitch

A production-aware assistant that converts business questions into validated DAX, executes them against a real Power BI semantic model, and returns result tables with explanations, audit logs, and a demo-safe fallback mode.

## Why This Project Matters

Many BI users can describe the analysis they need but cannot write DAX.

This project bridges that gap while preserving trust and governance. It does not blindly execute generated code. It grounds generation in a real semantic model and validates DAX before execution.

## Key Features

- Natural language to DAX generation
- Real Power BI ExecuteQueries integration
- Schema-grounded generation
- DAX validation against real tables, columns, and measures
- Auto-repair loop
- Result execution and explanation
- Streamlit UI
- Azure-ready deployment structure
- Docker smoke testing
- Audit logging with sensitive-value redaction
- Demo mode with honest cached-result labelling

## Technical Stack

- Python
- FastAPI
- Streamlit
- Power BI REST API
- DAX
- Power BI semantic model
- Azure App Service readiness
- Azure Key Vault-style configuration
- Docker
- Pytest

## Architecture Summary

Streamlit UI
-> FastAPI Backend
-> Schema Service
-> NL-to-DAX Generator
-> DAX Validator
-> Power BI Executor
-> Explanation Layer
-> Audit Log

## Interview Talking Points

- I built the project end-to-end from Power BI API de-risking to deployment readiness.
- I used schema-grounded generation to reduce hallucinated DAX.
- I implemented a validator so generated queries are checked before execution.
- I added audit logging and secret redaction for production awareness.
- I added demo mode because real demos should handle external service failures honestly.

## Current Quality Status

At the Phase 8.2 milestone, the project has 92 passing tests and tagged milestones from Phase 0 through Phase 8.
