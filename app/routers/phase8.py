from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.audit import append_audit_event, build_audit_event, read_recent_audit_events
from app.services.demo_mode import find_demo_example, list_demo_examples


router = APIRouter(tags=["phase8"])


class DemoAskRequest(BaseModel):
    question: str


@router.get("/audit/recent")
def get_recent_audit_events(limit: int = 20) -> dict[str, Any]:
    safe_limit = max(1, min(limit, 100))
    events = read_recent_audit_events(limit=safe_limit)

    return {
        "status": "ok",
        "count": len(events),
        "events": events,
    }


@router.get("/demo/examples")
def get_demo_examples(limit: int = 20) -> dict[str, Any]:
    safe_limit = max(1, min(limit, 100))
    examples = list_demo_examples()[:safe_limit]

    return {
        "status": "ok",
        "mode": "demo",
        "mode_label": "Demo Mode — cached result, not live API",
        "count": len(examples),
        "examples": examples,
    }


@router.post("/demo/ask")
def ask_demo(request: DemoAskRequest, log: bool = True) -> dict[str, Any]:
    question = request.question.strip()

    if not question:
        raise HTTPException(status_code=400, detail="Question must not be empty.")

    example = find_demo_example(question)

    if example is None:
        available = [
            {"question": item.get("question")}
            for item in list_demo_examples()[:10]
        ]
        raise HTTPException(
            status_code=404,
            detail={
                "message": "No cached demo result found for this exact question.",
                "mode_label": "Demo Mode — cached result, not live API",
                "available_examples": available,
            },
        )

    result = example.get("result", {})
    rows = result.get("rows", []) if isinstance(result, dict) else []
    columns = result.get("columns", []) if isinstance(result, dict) else []

    if log:
        event = build_audit_event(
            question=question,
            dax=str(example.get("dax", "")),
            validation_status=str(example.get("validation_status", "passed")),
            repaired=False,
            elapsed_ms=0,
            result_shape={
                "rows": len(rows) if isinstance(rows, list) else 0,
                "columns": len(columns) if isinstance(columns, list) else 0,
            },
            mode="demo",
            metadata={
                "source": "schema/demo_cache.json",
                "mode_label": "Demo Mode — cached result, not live API",
            },
        )
        append_audit_event(event)

    return {
        "question": question,
        "mode": "demo",
        "mode_label": "Demo Mode — cached result, not live API",
        "dax": example.get("dax"),
        "validation": {
            "status": example.get("validation_status", "passed"),
            "repaired": False,
        },
        "result": result,
        "explanation": example.get("explanation"),
        "confidence": 1.0,
        "elapsed_ms": 0,
    }
