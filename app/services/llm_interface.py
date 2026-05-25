from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Protocol

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

from app.services.prompt_builder import build_prompt_context


class LlmProvider(Protocol):
    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        """Generate text from an LLM provider."""


class LlmNotConfiguredError(RuntimeError):
    """Raised when no LLM provider has been configured."""


class LlmCallError(RuntimeError):
    """Raised when a configured LLM provider fails to produce a usable result."""


def _load_env() -> None:
    if load_dotenv is not None:
        try:
            load_dotenv()
        except Exception:  # pragma: no cover - environment specific
            pass


def is_llm_enabled() -> bool:
    _load_env()
    flag = os.getenv("USE_LLM_GENERATOR", "").strip().lower()
    if flag in {"0", "false", "no", "off"}:
        return False
    provider = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    if not provider:
        return False

    if provider == "openai":
        return bool(os.getenv("OPENAI_API_KEY"))
    if provider == "anthropic":
        return bool(os.getenv("ANTHROPIC_API_KEY"))
    if provider == "azure_openai":
        return bool(
            os.getenv("AZURE_OPENAI_API_KEY")
            and os.getenv("AZURE_OPENAI_ENDPOINT")
            and (os.getenv("AZURE_OPENAI_DEPLOYMENT") or os.getenv("LLM_MODEL"))
        )

    return False


@dataclass(frozen=True)
class LlmConfig:
    provider: str
    model: str

    @classmethod
    def from_env(cls) -> "LlmConfig":
        _load_env()
        provider = (os.getenv("LLM_PROVIDER") or "").strip().lower()
        if not provider:
            raise LlmNotConfiguredError("LLM_PROVIDER is not set.")

        if provider == "openai":
            model = os.getenv("LLM_MODEL") or "gpt-4o-mini"
        elif provider == "anthropic":
            model = os.getenv("LLM_MODEL") or "claude-3-5-sonnet-latest"
        elif provider == "azure_openai":
            model = os.getenv("AZURE_OPENAI_DEPLOYMENT") or os.getenv("LLM_MODEL") or ""
            if not model:
                raise LlmNotConfiguredError(
                    "AZURE_OPENAI_DEPLOYMENT or LLM_MODEL must be set for azure_openai."
                )
        else:
            raise LlmNotConfiguredError(
                f"Unsupported LLM_PROVIDER: {provider}. "
                "Supported values: openai, anthropic, azure_openai."
            )

        return cls(provider=provider, model=model)


class OpenAIProvider:
    def __init__(self, model: str | None = None) -> None:
        try:
            from openai import OpenAI  # type: ignore
        except ImportError as exc:
            raise LlmNotConfiguredError(
                "openai package is not installed. Add `openai` to requirements.txt."
            ) from exc

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise LlmNotConfiguredError("OPENAI_API_KEY is not set.")

        self._client = OpenAI(api_key=api_key)
        self._model = model or os.getenv("LLM_MODEL") or "gpt-4o-mini"

    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            max_tokens=600,
        )
        choice = response.choices[0]
        return (choice.message.content or "").strip()


class AnthropicProvider:
    def __init__(self, model: str | None = None) -> None:
        try:
            from anthropic import Anthropic  # type: ignore
        except ImportError as exc:
            raise LlmNotConfiguredError(
                "anthropic package is not installed. Add `anthropic` to requirements.txt."
            ) from exc

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise LlmNotConfiguredError("ANTHROPIC_API_KEY is not set.")

        self._client = Anthropic(api_key=api_key)
        self._model = model or os.getenv("LLM_MODEL") or "claude-3-5-sonnet-latest"

    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        message = self._client.messages.create(
            model=self._model,
            max_tokens=600,
            temperature=0.0,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        parts = []
        for block in message.content:
            text = getattr(block, "text", None)
            if text:
                parts.append(text)
        return "".join(parts).strip()


class AzureOpenAIProvider:
    def __init__(self, deployment: str | None = None) -> None:
        try:
            from openai import AzureOpenAI  # type: ignore
        except ImportError as exc:
            raise LlmNotConfiguredError(
                "openai package is not installed. Add `openai` to requirements.txt."
            ) from exc

        api_key = os.getenv("AZURE_OPENAI_API_KEY")
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-06-01")
        if not api_key or not endpoint:
            raise LlmNotConfiguredError(
                "AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT must be set."
            )

        self._client = AzureOpenAI(
            api_key=api_key,
            azure_endpoint=endpoint,
            api_version=api_version,
        )
        self._deployment = (
            deployment
            or os.getenv("AZURE_OPENAI_DEPLOYMENT")
            or os.getenv("LLM_MODEL")
            or ""
        )
        if not self._deployment:
            raise LlmNotConfiguredError(
                "AZURE_OPENAI_DEPLOYMENT or LLM_MODEL must be set for azure_openai."
            )

    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        response = self._client.chat.completions.create(
            model=self._deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            max_tokens=600,
        )
        choice = response.choices[0]
        return (choice.message.content or "").strip()


def build_provider(config: LlmConfig | None = None) -> LlmProvider:
    cfg = config or LlmConfig.from_env()
    if cfg.provider == "openai":
        return OpenAIProvider(model=cfg.model)
    if cfg.provider == "anthropic":
        return AnthropicProvider(model=cfg.model)
    if cfg.provider == "azure_openai":
        return AzureOpenAIProvider(deployment=cfg.model)
    raise LlmNotConfiguredError(f"Unsupported provider: {cfg.provider}")


def build_llm_request(question: str, candidate_dax: str | None = None) -> dict[str, Any]:
    return build_prompt_context(question=question, candidate_dax=candidate_dax)


def extract_dax_from_llm_text(text: str) -> str:
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("LLM returned empty output.")

    cleaned = re.sub(r"^```(?:dax|DAX|sql|SQL)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    match = re.search(r"\bEVALUATE\b", cleaned, flags=re.IGNORECASE)
    if not match:
        raise ValueError("LLM output did not contain an EVALUATE query.")

    dax = cleaned[match.start():].strip()

    if "```" in dax:
        dax = dax.split("```", 1)[0].strip()

    return dax


def generate_dax_via_llm(
    question: str,
    *,
    provider: LlmProvider | None = None,
    candidate_dax: str | None = None,
) -> str:
    """Generate a single EVALUATE DAX query for a question using the configured LLM."""
    active_provider = provider or build_provider()
    context = build_llm_request(question=question, candidate_dax=candidate_dax)

    try:
        raw_text = active_provider.generate_text(
            system_prompt=context["system_prompt"],
            user_prompt=context["user_prompt"],
        )
    except LlmNotConfiguredError:
        raise
    except Exception as exc:  # pragma: no cover - provider-specific failures
        raise LlmCallError(f"LLM provider call failed: {exc}") from exc

    try:
        return extract_dax_from_llm_text(raw_text)
    except ValueError as exc:
        raise LlmCallError(f"LLM output could not be parsed as DAX: {exc}") from exc


def repair_dax_via_llm(
    *,
    question: str,
    bad_dax: str,
    validation: dict[str, Any],
    provider: LlmProvider | None = None,
) -> str:
    """Ask the LLM to repair a DAX query given the validator errors."""
    active_provider = provider or build_provider()
    context = build_llm_request(question=question, candidate_dax=bad_dax)

    errors = validation.get("errors") or []
    warnings = validation.get("warnings") or []
    references = validation.get("references") or {}

    error_lines = []
    for item in errors:
        if isinstance(item, dict):
            code = item.get("code", "ERROR")
            message = item.get("message", "")
            suggestion = item.get("suggestion")
            line = f"- [{code}] {message}"
            if suggestion:
                line += f" (suggested: {suggestion})"
            error_lines.append(line)

    warning_lines = []
    for item in warnings:
        if isinstance(item, dict):
            warning_lines.append(f"- [{item.get('code', 'WARN')}] {item.get('message', '')}")

    repair_instructions = [
        "REPAIR INSTRUCTIONS:",
        "The previous DAX failed validation against the real Power BI semantic model.",
        "Produce a corrected single EVALUATE query that:",
        "1. Uses only tables, columns and measures from the provided schema.",
        "2. Stays bounded (use TOPN or SUMMARIZECOLUMNS, no full-table EVALUATE).",
        "3. Returns one DAX query only, with no markdown fences, no comments, no explanation.",
        "",
        "VALIDATOR ERRORS:",
        "\n".join(error_lines) if error_lines else "(none reported)",
        "",
        "VALIDATOR WARNINGS:",
        "\n".join(warning_lines) if warning_lines else "(none)",
        "",
        "REFERENCES DETECTED IN PREVIOUS DAX:",
        f"{references}",
        "",
        "PREVIOUS DAX (to be replaced, not improved in place):",
        bad_dax.strip(),
        "",
        "Return only the corrected DAX query.",
    ]

    user_prompt = context["user_prompt"] + "\n\n" + "\n".join(repair_instructions)

    try:
        raw_text = active_provider.generate_text(
            system_prompt=context["system_prompt"],
            user_prompt=user_prompt,
        )
    except LlmNotConfiguredError:
        raise
    except Exception as exc:  # pragma: no cover - provider-specific failures
        raise LlmCallError(f"LLM repair call failed: {exc}") from exc

    try:
        return extract_dax_from_llm_text(raw_text)
    except ValueError as exc:
        raise LlmCallError(f"LLM repair output could not be parsed: {exc}") from exc
