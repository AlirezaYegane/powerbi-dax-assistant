# Demo Script — Power BI DAX Assistant

## Demo Goal

This demo shows a production-aware Power BI DAX Assistant.

The assistant converts business questions into DAX, validates the generated DAX against the real semantic model, executes safe queries through Power BI ExecuteQueries, returns result tables, explains the answer, and records audit logs.

## 5-Minute Demo Flow

### 1. Business Problem

Business users often know what they want to ask, but they do not always know how to write DAX.

This assistant lets users ask natural language questions while still respecting the real Power BI semantic model.

### 2. Architecture

Flow:

User Question
-> Schema-grounded Generator
-> DAX Validator
-> Power BI ExecuteQueries
-> Result Table
-> Explanation
-> Audit Log

Main message:

The assistant does not blindly execute generated DAX. Every query is validated before execution.

### 3. Live Question

Use this question:

Total sales overall

Show:

- Generated DAX
- Validation status
- Result table
- Explanation

### 4. Grouped Question

Use this question:

Total sales by product category

Show that the assistant can return a business table, not only one scalar number.

### 5. Demo Mode

Switch to Demo Mode.

Explain:

Demo Mode — cached result, not live API

This protects the demo if Power BI, Azure authentication, tenant settings, or networking fail during a presentation.

### 6. Engineering Quality

Mention:

- Schema grounding
- DAX validation
- Power BI ExecuteQueries
- Auto-repair
- Audit logging
- Secret redaction
- Docker and Azure readiness
- 92 passing tests at the Phase 8.2 milestone

## 10-Minute Demo Flow

For a longer demo, add these sections:

### A. Schema Grounding

Show that the assistant uses real model metadata: tables, columns, measures, and relationships.

### B. DAX Validator

Explain that fake tables, fake columns, fake measures, unsafe patterns, and multi-statement DAX are rejected.

### C. Auto-Repair

Explain that invalid DAX can be repaired using validator feedback and the schema allow-list.

Important point:

Invalid DAX is never executed directly.

### D. Deployment Readiness

Mention:

- Docker
- Azure App Service readiness
- Key Vault-style configuration
- Health checks
- Deployment quality gates

## Best Demo Questions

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

## Failure-Safe Demo Plan

If live mode fails:

1. Say clearly that live mode depends on Power BI Service, Azure auth, and tenant permissions.
2. Switch to Demo Mode.
3. Point to the visible warning label.
4. Show cached outputs.
5. Open recent audit events.

## One-Sentence Summary

A production-aware natural language to DAX assistant for Power BI, with schema grounding, DAX validation, real ExecuteQueries integration, Azure-ready deployment, audit logging, and demo-safe fallback.
