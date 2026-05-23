from __future__ import annotations

from fastapi import FastAPI, HTTPException

from app.services.schema_service import SchemaServiceError, get_schema_response, load_model_card


app = FastAPI(
    title="Power BI DAX Assistant API",
    version="0.2.0",
    description="Backend API for schema-grounded natural language to DAX assistant.",
)


@app.get("/health")
def health() -> dict[str, object]:
    try:
        card = load_model_card()
        return {
            "status": "ok",
            "schema_loaded": True,
            "model_name": card["model_name"],
            "version": card["version"],
        }
    except SchemaServiceError as exc:
        return {
            "status": "degraded",
            "schema_loaded": False,
            "error": str(exc),
        }


@app.get("/schema")
def schema() -> dict[str, object]:
    try:
        return get_schema_response()
    except SchemaServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/schema/allow-list")
def schema_allow_list() -> dict[str, object]:
    try:
        return get_schema_response()["allow_list"]
    except SchemaServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
