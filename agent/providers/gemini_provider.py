"""Google Gemini provider adapter (Primary; OpenAI-compatible endpoint)."""

from __future__ import annotations

import httpx

from .remote_provider import RemoteInferenceProvider

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


class GeminiProvider(RemoteInferenceProvider):
    """Primary AI provider using Google Gemini's OpenAI-compatible endpoint."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = DEFAULT_GEMINI_MODEL,
        base_url: str = DEFAULT_GEMINI_BASE_URL,
        environment: str = "development",
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        temperature: float = 0.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(
            name="gemini",
            base_url=base_url or DEFAULT_GEMINI_BASE_URL,
            model=model or DEFAULT_GEMINI_MODEL,
            api_key=api_key,
            environment=environment,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            temperature=temperature,
            transport=transport,
        )
