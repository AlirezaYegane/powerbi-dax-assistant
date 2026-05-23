# Phase 5.3 — Auto Repair Loop

This phase adds a deterministic repair loop to the `/ask` pipeline.

## Rule

Invalid DAX is never executed.

The pipeline is now:

```text
question
→ generate DAX
→ validate
→ if failed: repair attempt 1
→ validate
→ if failed: repair attempt 2
→ validate
→ execute only if validation passes
Repair sources

The repair service uses:

validator repair_context;
suggested replacements;
validator error suggestions;
simple structural cleanup, such as removing markdown fences and adding missing EVALUATE.
Files
app/services/repair.py
app/services/ask_pipeline.py
scripts/run_phase5_repair_smoke.py
tests/test_repair.py
tests/test_ask_pipeline_repair.py
Smoke test
python .\scripts\run_phase5_repair_smoke.py

Expected result:

initial DAX contains [Totl Sales];
repair changes it to [Total Sales];
repaired DAX validates;
repaired DAX executes against Power BI;
response has "repaired": true.
