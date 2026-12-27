"""Groq provider adapter (Tertiary; OpenAI-compatible fast free-tier fallback)."""

from __future__ import annotations

import httpx

from .remote_provider import RemoteInferenceProvider

DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"


class GroqProvider(RemoteInferenceProvider):
    """Tertiary AI provider targeting Groq's OpenAI-compatible API."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = DEFAULT_GROQ_MODEL,
        base_url: str = DEFAULT_GROQ_BASE_URL,
        environment: str = "development",
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        temperature: float = 0.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(
            name="groq",
            base_url=base_url or DEFAULT_GROQ_BASE_URL,
            model=model or DEFAULT_GROQ_MODEL,
            api_key=api_key,
            environment=environment,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            temperature=temperature,
            transport=transport,
        )
