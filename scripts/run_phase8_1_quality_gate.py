from __future__ import annotations

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    checks: dict[str, bool] = {}

    audit_service = PROJECT_ROOT / "app" / "services" / "audit.py"
    demo_service = PROJECT_ROOT / "app" / "services" / "demo_mode.py"
    demo_cache = PROJECT_ROOT / "schema" / "demo_cache.json"
    demo_builder = PROJECT_ROOT / "scripts" / "build_phase8_demo_cache.py"

    checks["audit_service_exists"] = audit_service.exists()
    checks["demo_service_exists"] = demo_service.exists()
    checks["demo_cache_exists"] = demo_cache.exists()
    checks["demo_builder_exists"] = demo_builder.exists()

    if demo_cache.exists():
        cache = _read_json(demo_cache)
        examples = cache.get("examples", [])
        checks["demo_cache_has_examples"] = isinstance(examples, list) and len(examples) >= 3
        checks["demo_cache_has_honest_label"] = (
            cache.get("mode_label") == "Demo Mode — cached result, not live API"
        )
        checks["demo_cache_has_evaluate_dax"] = all(
            str(example.get("dax", "")).strip().upper().startswith("EVALUATE")
            for example in examples[:3]
        )
    else:
        checks["demo_cache_has_examples"] = False
        checks["demo_cache_has_honest_label"] = False
        checks["demo_cache_has_evaluate_dax"] = False

    passed = all(checks.values())

    result = {
        "phase": "8.1",
        "status": "passed" if passed else "failed",
        "checks": checks,
    }

    print(json.dumps(result, indent=2))

    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
