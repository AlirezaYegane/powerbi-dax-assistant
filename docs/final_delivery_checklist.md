# Final Delivery Checklist — Power BI DAX Assistant

The agreed delivery is **local-first and Power BI-backed**. This
checklist is the contract for that release.

## Core product

- [x] Real Power BI semantic model with `executeQueries` integration
- [x] Schema service with model card + allow-list
- [x] Business glossary used by the deterministic generator
- [x] Execute limits config used by the validator
- [x] Multi-layer DAX validator (structural / reference / safety / compatibility)
- [x] Schema-grounded deterministic DAX generator
- [x] Safe unsupported-question handling
- [x] `/ask` pipeline orchestrating generation → validation → execution → explanation
- [x] Bounded auto-repair (suggestion patch; optional LLM rewrite when available)
- [x] Result explanation layer
- [x] Premium Streamlit UI with clickable examples, CSV export, schema explorer, Power BI screenshot companion
- [x] Audit logging with sensitive-value redaction
- [x] Demo mode with honest `Demo Mode — cached result, not live API` label

## Safety and trust

- [x] Invalid DAX is validated before execution
- [x] Fake tables, columns, and measures are rejected
- [x] Unsafe DAX patterns (multi-statement, unbounded scans, `DEFINE MEASURE`) are blocked
- [x] Audit logs redact sensitive metadata
- [x] Demo mode is honestly labelled as cached

## Testing and quality gates

- [x] 100+ tests passing
- [x] Validator unit tests + adversarial cases
- [x] Generator tests including unsupported-question and glossary cases
- [x] Repair tests including LLM-mocked and deterministic-fallback cases
- [x] `/health` tests including a mocked token-acquisition path
- [x] Secret provider tests (Key Vault preference, env fallback)
- [x] UI helper tests
- [x] Phase 5 quality gate executes the live pipeline with bounded retry
- [x] Phase 8 global gate validates file presence, secret absence, and doc coverage

## Documentation

- [x] README — product-style, screenshot gallery, local-first quickstart
- [x] [docs/project_report_two_page.md](project_report_two_page.md) — two-page handoff report
- [x] [docs/architecture.md](architecture.md)
- [x] [docs/powerbi_model.md](powerbi_model.md)
- [x] [docs/powerbi_report_integration.md](powerbi_report_integration.md)
- [x] [docs/screenshots_capture_guide.md](screenshots_capture_guide.md)
- [x] [docs/demo_script.md](demo_script.md)
- [x] [docs/test_cases.md](test_cases.md)
- [x] [docs/limitations.md](limitations.md)
- [x] [docs/azure_setup.md](azure_setup.md) (optional)
- [x] [deployment/azure_iac_plan.md](../deployment/azure_iac_plan.md) (optional)
- [x] [deployment/deployment_checklist.md](../deployment/deployment_checklist.md) (optional)

## Optional production extensions

- [x] LLM generator and repair (OpenAI / Anthropic / Azure OpenAI) — enabled via env
- [x] Azure Key Vault secret resolution via `SecretProvider`
- [x] Backend / UI Dockerfiles with split-requirements build args
- [x] Bicep IaC skeleton + App Service deployment plan

These extensions are available; they are not required for the agreed
local-first handoff.
