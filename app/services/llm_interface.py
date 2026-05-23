from __future__ import annotations

import re
from typing import Any, Protocol

from app.services.prompt_builder import build_prompt_context


class LlmProvider(Protocol):
    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        """Generate text from an LLM provider."""


class LlmNotConfiguredError(RuntimeError):
    """Raised when no LLM provider has been configured."""


def build_llm_request(question: str, candidate_dax: str | None = None) -> dict[str, Any]:
    return build_prompt_context(question=question, candidate_dax=candidate_dax)


def extract_dax_from_llm_text(text: str) -> str:
    cleaned = text.strip()

    cleaned = re.sub(r"^```(?:dax|DAX)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    match = re.search(r"\bEVALUATE\b", cleaned, flags=re.IGNORECASE)
    if not match:
        raise ValueError("LLM output did not contain an EVALUATE query.")

    dax = cleaned[match.start() :].strip()

    if "```" in dax:
        dax = dax.split("```", 1)[0].strip()

    return dax
