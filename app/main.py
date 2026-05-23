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
