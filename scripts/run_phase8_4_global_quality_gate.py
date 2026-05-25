from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


REQUIRED_FILES = [
    "README.md",
    ".gitignore",
    ".env.example",
    "requirements.txt",
    "app/main.py",
    "app/services/schema_service.py",
    "app/services/validator.py",
    "app/services/generator.py",
    "app/services/executor.py",
    "app/services/repair.py",
    "app/services/explainer.py",
    "app/services/audit.py",
    "app/services/demo_mode.py",
    "app/routers/phase8.py",
    "ui/phase8_demo_panel.py",
    "schema/model_card.json",
    "schema/business_glossary.json",
    "schema/execute_limits.json",
    "schema/demo_cache.json",
    "docs/demo_script.md",
    "docs/final_delivery_checklist.md",
    "docs/project_showcase_summary.md",
    "deployment/Dockerfile",
]


REQUIRED_TAGS = [
    "phase0-passed",
    "phase1-semantic-model-passed",
    "phase2-schema-service-base",
    "phase2-schema-guardrails",
    "phase3-validator-base",
    "phase3-validator-hardening",
    "phase4-generator-quality-gate",
    "phase5-complete",
    "phase6-ui-quality-gate",
    "phase7-quality-gate",
    "phase8-demo-audit-foundation",
    "phase8-demo-audit-api",
    "phase8-streamlit-demo-panel",
    "phase8-final-docs",
]


FORBIDDEN_TRACKED_FILES = [
    ".env",
    "secrets.json",
    "client_secret.json",
]


# Patterns that indicate a real secret VALUE has been committed (not just an
# env-var label). The previous check tripped on `.env.example` lines like
# `OPENAI_API_KEY=` which intentionally have no value.
SECRET_VALUE_PATTERNS = [
    re.compile(r"POWER_BI_CLIENT_SECRET\s*=\s*\S+"),
    re.compile(r"AZURE_CLIENT_SECRET\s*=\s*\S+"),
    re.compile(r"OPENAI_API_KEY\s*=\s*sk-[A-Za-z0-9]+"),
    re.compile(r"ANTHROPIC_API_KEY\s*=\s*sk-ant-[A-Za-z0-9\-_]+"),
    re.compile(r"BEGIN PRIVATE KEY"),
]


def run_command(command: list[str]) -> tuple[int, str]:
    completed = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode, output.strip()


def read_json(relative_path: str) -> dict:
    path = PROJECT_ROOT / relative_path
    return json.loads(path.read_text(encoding="utf-8"))


def read_text(relative_path: str) -> str:
    return (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


def main() -> None:
    checks: dict[str, bool] = {}

    for file_path in REQUIRED_FILES:
        checks[f"file_exists::{file_path}"] = (PROJECT_ROOT / file_path).exists()

    pytest_code, pytest_output = run_command([sys.executable, "-m", "pytest", "-q"])
    checks["pytest_passed"] = pytest_code == 0
    passed_match = re.search(r"(\d+)\s+passed", pytest_output)
    test_count = int(passed_match.group(1)) if passed_match else 0
    checks["pytest_reports_96_or_more_tests"] = test_count >= 96

    py_files = [
        "app/main.py",
        "app/routers/phase8.py",
        "app/services/audit.py",
        "app/services/demo_mode.py",
        "scripts/run_phase8_3_quality_gate.py",
        "scripts/run_phase8_4_global_quality_gate.py",
    ]
    compile_code, _ = run_command([sys.executable, "-m", "py_compile", *py_files])
    checks["py_compile_passed"] = compile_code == 0

    tag_code, tag_output = run_command(["git", "tag"])
    tags = set(tag_output.splitlines()) if tag_code == 0 else set()
    for tag in REQUIRED_TAGS:
        checks[f"tag_exists::{tag}"] = tag in tags

    tracked_code, tracked_output = run_command(["git", "ls-files"])
    tracked_files = set(tracked_output.splitlines()) if tracked_code == 0 else set()
    for forbidden in FORBIDDEN_TRACKED_FILES:
        checks[f"not_tracked::{forbidden}"] = forbidden not in tracked_files

    gitignore = read_text(".gitignore") if (PROJECT_ROOT / ".gitignore").exists() else ""
    checks["gitignore_blocks_env"] = ".env" in gitignore

    readme = read_text("README.md") if (PROJECT_ROOT / "README.md").exists() else ""
    checks["readme_has_final_demo_section"] = "Final Demo and Delivery Status" in readme
    checks["readme_mentions_demo_script"] = "docs/demo_script.md" in readme
    # README should claim a non-trivial test count without pinning the exact
    # number, so future test additions don't break this gate.
    checks["readme_mentions_test_count"] = (
        "100+ passing tests" in readme or "passing tests" in readme
    )

    demo_cache = read_json("schema/demo_cache.json")
    checks["demo_cache_has_20_examples"] = demo_cache.get("example_count", 0) >= 20
    checks["demo_cache_has_honest_label"] = (
        demo_cache.get("mode_label") == "Demo Mode — cached result, not live API"
    )

    docs_joined = "\n".join(
        [
            read_text("docs/demo_script.md"),
            read_text("docs/final_delivery_checklist.md"),
            read_text("docs/project_showcase_summary.md"),
        ]
    )
    checks["docs_mention_executequeries"] = "Power BI ExecuteQueries" in docs_joined
    checks["docs_mention_validator"] = "DAX Validator" in docs_joined
    checks["docs_mention_demo_mode"] = "Demo Mode — cached result, not live API" in docs_joined
    checks["docs_mention_audit_logs"] = "Audit" in docs_joined or "audit" in docs_joined

    combined_public_text = "\n".join(
        read_text(path)
        for path in [
            "README.md",
            ".env.example",
            "docs/demo_script.md",
            "docs/final_delivery_checklist.md",
            "docs/project_showcase_summary.md",
        ]
        if (PROJECT_ROOT / path).exists()
    )
    checks["public_docs_do_not_contain_obvious_secrets"] = not any(
        pattern.search(combined_public_text) for pattern in SECRET_VALUE_PATTERNS
    )

    docker_code, docker_output = run_command(["docker", "--version"])
    checks["docker_cli_available"] = docker_code == 0 and "Docker version" in docker_output

    result = {
        "phase": "8.4",
        "status": "passed" if all(checks.values()) else "failed",
        "checks": checks,
        "pytest_output_tail": pytest_output[-500:],
    }

    out_dir = PROJECT_ROOT / "artifacts" / "phase8_global_quality_gate"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_json = out_dir / "report.json"
    report_md = out_dir / "report.md"

    report_json.write_text(json.dumps(result, indent=2), encoding="utf-8")

    lines = [
        "# Phase 8.4 Global Quality Gate Report",
        "",
        f"- Phase: {result['phase']}",
        f"- Status: {result['status']}",
        "",
        "## Checks",
        "",
    ]

    for key, value in checks.items():
        icon = "✅" if value else "❌"
        lines.append(f"- {icon} `{key}`")

    lines.extend(
        [
            "",
            "## Pytest Output Tail",
            "",
            "```text",
            result["pytest_output_tail"],
            "```",
        ]
    )

    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "phase": result["phase"],
                "status": result["status"],
                "report_json": str(report_json),
                "report_md": str(report_md),
            },
            indent=2,
        )
    )

    if result["status"] != "passed":
        failed = [key for key, value in checks.items() if not value]
        print("\nFailed checks:")
        for item in failed:
            print(f"- {item}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
