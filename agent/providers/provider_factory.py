"""Environment-driven provider factory for Twiggy Genie.

Supported AI_PROVIDER modes:
- `remote` (default): Cloud OpenAI-compatible inference (Google Gemini API by default).
- `mock`: Deterministic offline testing (no network or API key required).
- `local`: Optional local Ollama / OpenAI-compatible experimentation only.

Never silently falls back from `remote` or `local` to `mock`.
"""

from __future__ import annotations

import httpx

from app.core.config import Settings

from .base import LLMProvider
from .mock_provider import MockProvider
from .remote_provider import RemoteInferenceProvider


def build_provider(
    settings: Settings,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> LLMProvider:
    """Instantiate the configured LLMProvider without silent mock fallbacks."""
    provider_mode = (settings.ai_provider or "remote").strip().lower()
    if provider_mode == "remote":
        return RemoteInferenceProvider(
            name="remote",
            base_url=settings.resolved_remote_base_url,
            model=settings.resolved_remote_model,
            api_key=settings.resolved_remote_api_key,
            environment=settings.ai_environment,
            timeout_seconds=float(settings.remote_ai_timeout),
            max_retries=settings.ai_max_retries,
            temperature=settings.remote_ai_temperature,
            repetition_penalty=settings.remote_ai_repetition_penalty,
            transport=transport,
        )
    if provider_mode == "local":
        return RemoteInferenceProvider(
            name="local",
            base_url=settings.local_ai_base_url,
            model=settings.local_ai_model,
            api_key="",
            environment="development",
            timeout_seconds=float(settings.remote_ai_timeout),
            max_retries=settings.ai_max_retries,
            temperature=settings.remote_ai_temperature,
            repetition_penalty=settings.remote_ai_repetition_penalty,
            transport=transport,
        )
    if provider_mode == "mock":
        return MockProvider()
    raise ValueError(
        f"Unsupported AI_PROVIDER='{settings.ai_provider}'. Expected 'remote', 'mock', or 'local'."
    )
