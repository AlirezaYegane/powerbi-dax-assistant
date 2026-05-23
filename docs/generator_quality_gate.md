# Phase 4.3 — Generator Quality Gate

## Goal

Run the complete set of demo questions through the Phase 4 generator and Phase 3 validator.

Flow:

```text
Natural-language question
-> /generate-dax
-> generated DAX
-> /validate-dax
-> pass/fail report
Acceptance rule

The generator must produce validator-approved DAX for at least 80% of the 20 canonical demo questions in first try.

This threshold matches the Phase 4 MVP target. After the baseline passes, the remaining failed cases can be hardened until the system reaches 20/20.

Files
schema/demo_questions.json
scripts/run_phase4_quality_gate.py
tests/test_phase4_quality_gate.py
artifacts/phase4_quality_gate/report.json
artifacts/phase4_quality_gate/report.md
Run
python .\scripts\run_phase4_quality_gate.py
Why this matters

This gives the project a measurable NL-to-DAX quality gate before moving to Phase 5.

Phase 5 will execute generated DAX against the real Power BI model, so Phase 4 must prove that generation is grounded and validator-safe first.
