from __future__ import annotations
from app.services.prompt_builder import build_prompt_context
from app.services.generator import generate_dax

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.services.schema_service import SchemaServiceError, get_schema_response, load_model_card
from app.services.validator import validate_dax


class ValidateDaxRequest(BaseModel):
    dax: str = Field(..., min_length=1)


from app.routers.phase8 import router as phase8_router
app = FastAPI(
    title="Power BI DAX Assistant API",
    version="0.3.0",
    description="Backend API for schema-grounded natural language to DAX assistant.",
)

app.include_router(phase8_router)



def _check_llm_status() -> dict[str, object]:
    try:
        from app.services.llm_interface import is_llm_enabled
    except Exception as exc:  # pragma: no cover
        return {"configured": False, "mode": "deterministic_fallback", "error": str(exc)}

    if is_llm_enabled():
        import os
        return {
            "configured": True,
            "mode": "llm",
            "provider": (os.getenv("LLM_PROVIDER") or "").lower() or None,
        }
    return {"configured": False, "mode": "deterministic_fallback"}


def _check_powerbi_env() -> dict[str, object]:
    import os

    required = {
        "tenant_id": ["POWERBI_TENANT_ID", "PBI_TENANT_ID", "AZURE_TENANT_ID", "TENANT_ID"],
        "client_id": ["POWERBI_CLIENT_ID", "PBI_CLIENT_ID", "AZURE_CLIENT_ID", "CLIENT_ID"],
        "client_secret": [
            "POWERBI_CLIENT_SECRET",
            "PBI_CLIENT_SECRET",
            "AZURE_CLIENT_SECRET",
            "CLIENT_SECRET",
        ],
        "group_id": [
            "POWERBI_GROUP_ID",
            "POWERBI_WORKSPACE_ID",
            "PBI_GROUP_ID",
            "PBI_WORKSPACE_ID",
            "GROUP_ID",
            "WORKSPACE_ID",
        ],
        "dataset_id": ["POWERBI_DATASET_ID", "PBI_DATASET_ID", "DATASET_ID"],
    }

    present = {key: any(os.getenv(name) for name in names) for key, names in required.items()}
    missing = [k for k, ok in present.items() if not ok]
    return {
        "all_present": not missing,
        "present": present,
        "missing": missing,
    }


def _check_key_vault() -> dict[str, object]:
    try:
        from app.auth.secrets import is_key_vault_configured, resolve_key_vault_url
    except Exception as exc:  # pragma: no cover
        return {"configured": False, "mode": "env_fallback", "error": str(exc)}

    if is_key_vault_configured():
        return {
            "configured": True,
            "mode": "key_vault",
            "vault_url_present": bool(resolve_key_vault_url()),
        }
    return {"configured": False, "mode": "env_fallback"}


def _check_demo_mode() -> dict[str, object]:
    try:
        from app.services.demo_mode import list_demo_examples
        examples = list_demo_examples()
        return {"available": True, "example_count": len(examples)}
    except Exception as exc:  # pragma: no cover
        return {"available": False, "error": str(exc)}


def _check_token_acquisition(enabled: bool) -> dict[str, object]:
    if not enabled:
        return {"checked": False, "reason": "disabled (HEALTH_CHECK_TOKEN=false)"}
    try:
        from app.auth.entra import (
            EntraClientCredentials,
            EntraConfigError,
            get_powerbi_access_token,
        )
        creds = EntraClientCredentials.from_env()
        get_powerbi_access_token(credentials=creds)
        return {"checked": True, "acquired": True}
    except Exception as exc:
        return {"checked": True, "acquired": False, "error": str(exc)[:200]}


@app.get("/health")
def health() -> dict[str, object]:
    import os

    schema_loaded = False
    model_name: object = None
    schema_error: object = None

    try:
        card = load_model_card()
        schema_loaded = True
        model_name = card["model_name"]
    except SchemaServiceError as exc:
        schema_error = str(exc)

    llm = _check_llm_status()
    powerbi_env = _check_powerbi_env()
    key_vault = _check_key_vault()
    demo_mode = _check_demo_mode()

    check_token = (os.getenv("HEALTH_CHECK_TOKEN") or "").lower() in {"1", "true", "yes"}
    token = _check_token_acquisition(enabled=check_token and powerbi_env["all_present"])

    generator_mode = llm.get("mode", "deterministic_fallback")
    overall_ok = schema_loaded
    status = "ok" if overall_ok else "degraded"

    return {
        "status": status,
        "alive": True,
        "schema_loaded": schema_loaded,
        "model_name": model_name,
        "schema_error": schema_error,
        "generator": {
            "mode": generator_mode,
            "llm_configured": llm.get("configured", False),
            "llm_provider": llm.get("provider"),
        },
        "powerbi": powerbi_env,
        "key_vault": key_vault,
        "demo_mode": demo_mode,
        "token_check": token,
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


@app.post("/validate-dax")
def validate_dax_endpoint(payload: ValidateDaxRequest) -> dict[str, object]:
    result = validate_dax(payload.dax)
    return result.to_dict()

class GenerateDaxRequest(BaseModel):
    question: str


class GenerateDaxResponse(BaseModel):
    question: str
    dax: str
    intent: str
    confidence: float
    matched_terms: list[str]
    warnings: list[str]


@app.post("/generate-dax", response_model=GenerateDaxResponse)
def generate_dax_endpoint(payload: GenerateDaxRequest) -> dict[str, object]:
    return generate_dax(payload.question)

class PromptContextRequest(BaseModel):
    question: str
    candidate_dax: str | None = None


@app.post("/generate-dax/prompt-context")
def generate_dax_prompt_context_endpoint(payload: PromptContextRequest) -> dict[str, object]:
    return build_prompt_context(
        question=payload.question,
        candidate_dax=payload.candidate_dax,
    )



from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)


@app.post("/ask")
def ask(request: AskRequest) -> dict:
    from app.services.ask_pipeline import answer_question

    return answer_question(request.question)
