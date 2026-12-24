import logging
import random
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.core.config import get_settings

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3  # a person is waiting for the answer


class LLMError(Exception):
    """The model call failed. The message is a short reason code, never prompt text or secrets."""


@dataclass(frozen=True)
class LLMResult:
    text: str  # JSON text matching the schema we asked for
    tokens_in: int
    tokens_out: int  # includes any reasoning tokens


class LLMClient(Protocol):
    model_name: str

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        thinking_level: str | None = None,
    ) -> LLMResult: ...


class GeminiLLM:
    def __init__(
        self,
        api_key: str,
        model_name: str,
        max_output_tokens: int,
        temperature: float | None,
        thinking_level: str | None,
    ) -> None:
        self._client = genai.Client(api_key=api_key)  # the SDK sends the key in a header
        self.model_name = model_name
        self._max_output_tokens = max_output_tokens
        self._temperature = temperature
        self._thinking_level = thinking_level

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        thinking_level: str | None = None,
    ) -> LLMResult:
        level = thinking_level or self._thinking_level  # a per-call level wins
        thinking = types.ThinkingConfig(thinking_level=level) if level else None
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=self._temperature,
            max_output_tokens=self._max_output_tokens,
            thinking_config=thinking,
            response_mime_type="application/json",
            response_schema=schema,
        )
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self._client.models.generate_content(
                    model=self.model_name, contents=user_prompt, config=config
                )
                break
            except (errors.APIError, httpx.TransportError) as exc:
                status = getattr(exc, "code", None)
                retryable = isinstance(exc, httpx.TransportError) or status in RETRYABLE_STATUS
                if not retryable or attempt == MAX_ATTEMPTS:
                    # Log the status and the exception class only. Never the message.
                    logger.error("llm call failed status=%s type=%s", status, type(exc).__name__)
                    raise LLMError("llm_request_failed") from None
                delay = min(30.0, 2.0 ** (attempt - 1)) * random.uniform(0.5, 1.0)
                logger.warning("llm retry attempt=%d status=%s wait=%.1fs", attempt, status, delay)
                time.sleep(delay)

        text = getattr(response, "text", None)
        if not text:  # blocked, or cut off at the token limit
            raise LLMError("llm_empty_response")

        usage = getattr(response, "usage_metadata", None)
        tokens_in = (getattr(usage, "prompt_token_count", 0) or 0) if usage else 0
        total = (getattr(usage, "total_token_count", 0) or 0) if usage else 0
        return LLMResult(text=text, tokens_in=tokens_in, tokens_out=max(total - tokens_in, 0))


@lru_cache
def get_llm() -> LLMClient:
    """The ONLY place that decides which LLM provider is used."""
    settings = get_settings()
    if settings.llm_provider == "gemini":
        key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
        if not key:
            raise LLMError("gemini_api_key_missing")
        return GeminiLLM(
            api_key=key,
            model_name=settings.llm_model,
            max_output_tokens=settings.llm_max_output_tokens,
            temperature=settings.llm_temperature,
            thinking_level=settings.llm_thinking_level,
        )
    raise LLMError("unknown_llm_provider")