# Phase 5.4 — Ask Pipeline Quality Gate

This quality gate runs the full `/ask` pipeline against the demo question set.

## Pipeline under test

```text
question
→ generator
→ validator
→ optional repair
→ Power BI ExecuteQueries executor
→ result parser
→ explanation
Output

The script writes:

artifacts/phase5_quality_gate/report.json
artifacts/phase5_quality_gate/report.md
Acceptance threshold

The default threshold is 0.80.

A row passes when:

validation passes;
execution completes;
a result object with columns and rows is returned.
Command
python .\scripts\run_phase5_quality_gate.py

