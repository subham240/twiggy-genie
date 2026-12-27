"""Environment-driven multi-provider factory for Twiggy Genie.

Priority chain:
    Gemini -> NVIDIA NIM -> Groq -> OpenRouter Free

Supported AI_PROVIDER modes:
- `gemini` (default) / `remote` (backward-compatible alias)
- `nvidia` (starts chain at NVIDIA NIM)
- `groq` (starts chain at Groq)
- `openrouter` (starts chain at OpenRouter Free)
- `mock` (deterministic offline testing; no network or API key required)
- `local` (optional local Ollama experimentation only)

Never silently falls back from remote providers to `mock`.
"""

from __future__ import annotations

import httpx

from agent.core.cache import AIResponseCache
from app.core.config import Settings

from .base import LLMProvider
from .fallback_manager import FallbackManager
from .gemini_provider import GeminiProvider
from .groq_provider import GroqProvider
from .mock_provider import MockProvider
from .nvidia_provider import NvidiaNimProvider
from .openrouter_provider import OpenRouterFreeProvider
from .remote_provider import RemoteInferenceProvider

# Singleton cache keyed by config fingerprint so metrics, circuit breakers, and response cache
# persist across requests inside the same worker process.
_CACHED_MANAGER: tuple[tuple[object, ...], FallbackManager] | None = None


def _settings_fingerprint(settings: Settings) -> tuple[object, ...]:
    return (
        settings.ai_provider,
        settings.ai_environment,
        settings.ai_fallback_enabled,
        settings.gemini_model,
        settings.gemini_base_url,
        bool(settings.resolved_gemini_api_key),
        settings.nvidia_model,
        settings.nvidia_base_url,
        bool(settings.nvidia_api_key),
        settings.nvidia_production_licensed,
        settings.groq_model,
        settings.groq_base_url,
        bool(settings.groq_api_key),
        settings.openrouter_model,
        settings.openrouter_base_url,
        bool(settings.openrouter_api_key),
        settings.openrouter_enabled,
        settings.openrouter_free_only,
        settings.ai_cache_enabled,
        settings.ai_cache_ttl,
        settings.ai_request_timeout,
        settings.ai_max_retries,
    )


def reset_provider_cache() -> None:
    """Clear the cached singleton FallbackManager (useful in tests)."""
    global _CACHED_MANAGER
    _CACHED_MANAGER = None


def build_provider_chain(
    settings: Settings,
    *,
    primary: str = "gemini",
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[LLMProvider]:
    """Build ordered provider chain starting at `primary` (default Gemini->NVIDIA->Groq->OpenRouter)."""
    timeout = float(settings.ai_request_timeout)
    temp = settings.remote_ai_temperature
    retries = settings.ai_max_retries
    env = settings.ai_environment

    gemini = GeminiProvider(
        api_key=settings.resolved_gemini_api_key,
        model=settings.resolved_remote_model,
        base_url=settings.resolved_remote_base_url,
        environment=env,
        timeout_seconds=timeout,
        max_retries=retries,
        temperature=temp,
        transport=transport,
    )
    nvidia = NvidiaNimProvider(
        api_key=settings.nvidia_api_key.strip(),
        model=settings.nvidia_model.strip(),
        base_url=settings.nvidia_base_url.strip(),
        environment=env,
        production_licensed=settings.nvidia_production_licensed,
        timeout_seconds=timeout,
        max_retries=retries,
        temperature=temp,
        transport=transport,
    )
    groq = GroqProvider(
        api_key=settings.groq_api_key.strip(),
        model=settings.groq_model.strip(),
        base_url=settings.groq_base_url.strip(),
        environment=env,
        timeout_seconds=timeout,
        max_retries=retries,
        temperature=temp,
        transport=transport,
    )
    openrouter = OpenRouterFreeProvider(
        api_key=settings.openrouter_api_key.strip(),
        model=settings.openrouter_model.strip(),
        base_url=settings.openrouter_base_url.strip(),
        enabled=settings.openrouter_enabled,
        free_only=settings.openrouter_free_only,
        environment=env,
        timeout_seconds=timeout,
        max_retries=retries,
        temperature=temp,
        transport=transport,
    )

    ordered: dict[str, LLMProvider] = {
        "gemini": gemini,
        "nvidia": nvidia,
        "groq": groq,
        "openrouter": openrouter,
    }
    base_order = ["gemini", "nvidia", "groq", "openrouter"]
    if primary in ordered and primary != "gemini":
        start_idx = base_order.index(primary)
        base_order = base_order[start_idx:] + base_order[:start_idx]
    return [ordered[name] for name in base_order]


def build_provider(
    settings: Settings,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    use_cache: bool = True,
) -> LLMProvider:
    """Instantiate the configured LLMProvider (or singleton FallbackManager)."""
    global _CACHED_MANAGER

    provider_mode = (settings.ai_provider or "gemini").strip().lower()
    if provider_mode == "remote":
        provider_mode = "gemini"

    if provider_mode == "mock":
        return MockProvider()

    if provider_mode == "local":
        return RemoteInferenceProvider(
            name="local",
            base_url=settings.local_ai_base_url,
            model=settings.local_ai_model,
            api_key="",
            environment="development",
            timeout_seconds=float(settings.ai_request_timeout),
            max_retries=settings.ai_max_retries,
            temperature=settings.remote_ai_temperature,
            repetition_penalty=settings.remote_ai_repetition_penalty,
            transport=transport,
        )

    if provider_mode in ("gemini", "nvidia", "groq", "openrouter"):
        if transport is None and use_cache:
            fp = _settings_fingerprint(settings)
            if _CACHED_MANAGER is not None and _CACHED_MANAGER[0] == fp:
                return _CACHED_MANAGER[1]
        chain = build_provider_chain(settings, primary=provider_mode, transport=transport)
        cache = AIResponseCache(
            enabled=settings.ai_cache_enabled,
            ttl_seconds=float(settings.ai_cache_ttl),
        )
        manager = FallbackManager(
            chain,
            fallback_enabled=settings.ai_fallback_enabled,
            circuit_breaker_threshold=settings.ai_circuit_breaker_threshold,
            circuit_breaker_cooldown_seconds=float(settings.ai_circuit_breaker_cooldown),
            cache=cache,
            environment=settings.ai_environment,
        )
        if transport is None and use_cache:
            _CACHED_MANAGER = (_settings_fingerprint(settings), manager)
        return manager

    raise ValueError(
        f"Unsupported AI_PROVIDER='{settings.ai_provider}'. Expected 'gemini', 'remote', "
        "'nvidia', 'groq', 'openrouter', 'mock', or 'local'."
    )
