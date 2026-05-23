from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
main_path = PROJECT_ROOT / "app" / "main.py"
text = main_path.read_text(encoding="utf-8-sig")


def add_import(source: str, import_line: str) -> str:
    if import_line in source:
        return source

    lines = source.splitlines()
    insert_at = 0

    for index, line in enumerate(lines):
        if line.startswith("from __future__"):
            insert_at = index + 1
            break

    lines.insert(insert_at, import_line)
    return "\n".join(lines) + "\n"


text = add_import(text, "from pydantic import BaseModel")
text = add_import(text, "from app.services.generator import generate_dax")

if '@app.post("/generate-dax"' not in text:
    text = text.rstrip() + '''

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
''' + "\n"

main_path.write_text(text, encoding="utf-8")
print("Patched app/main.py with /generate-dax endpoint.")
