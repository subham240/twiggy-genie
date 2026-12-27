"""Multi-provider FallbackManager with circuit breaker, quota telemetry, and safe caching.

Default priority chain:
    Gemini -> NVIDIA NIM -> Groq -> OpenRouter Free

Key guarantees:
- Falls back ONLY on transient/capacity errors (`RATE_LIMITED`, `SERVER_ERROR`, `TIMEOUT`,
  `CONNECTION_ERROR`, `CIRCUIT_OPEN`).
- Does NOT mask configuration/request errors on the primary provider (`AUTH_ERROR`,
  `BAD_REQUEST`, `PAID_MODEL_REJECTED`, `PRICING_UNVERIFIED`, `INVALID_REQUEST`).
- Automatically skips backup providers that are unconfigured, disabled, or license-restricted
  in production (e.g., NVIDIA free Developer Program endpoints without a commercial license).
- Prevents duplicate output during streaming fallback by failing over ONLY before any output
  chunk has been emitted.
- Never fabricates mock responses when all providers fail.
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from agent.core.cache import AIResponseCache, build_cache_key, is_cacheable_request

from .base import (
    AssistantTurn,
    ChatMessage,
    LLMProvider,
    ProviderError,
    ProviderHealth,
    StreamChunk,
    ToolDefinition,
    UsageMetadata,
)

logger = logging.getLogger("twiggy.ai.fallback")

# Error codes eligible for automatic failover to the next provider
TRANSIENT_FALLBACK_CODES = frozenset(
    {
        "RATE_LIMITED",
        "SERVER_ERROR",
        "TIMEOUT",
        "CONNECTION_ERROR",
        "CIRCUIT_OPEN",
    }
)

# Error codes that must NOT trigger failover when raised by the active primary
NON_FALLBACK_PRIMARY_CODES = frozenset(
    {
        "AUTH_ERROR",
        "BAD_REQUEST",
        "INVALID_REQUEST",
        "PAID_MODEL_REJECTED",
        "PRICING_UNVERIFIED",
    }
)


@dataclass
class ProviderStats:
    """In-memory per-provider operational metrics and circuit breaker state."""

    requests: int = 0
    successes: int = 0
    failures: int = 0
    rate_limits_429: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    fallback_out: int = 0
    fallback_in: int = 0
    total_latency_ms: float = 0.0
    latency_samples: int = 0
    consecutive_failures: int = 0
    circuit_state: str = "closed"  # "closed" | "open" | "half_open"
    circuit_opened_at: float | None = None
    last_error_code: str | None = None
    last_error: str | None = None
    last_success_at: str | None = None
    last_failure_at: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def avg_latency_ms(self) -> float:
        if self.latency_samples == 0:
            return 0.0
        return round(self.total_latency_ms / self.latency_samples, 1)


class FallbackManager:
    """Implements `LLMProvider` across an ordered priority list of providers."""

    def __init__(
        self,
        providers: list[LLMProvider],
        *,
        fallback_enabled: bool = True,
        circuit_breaker_threshold: int = 3,
        circuit_breaker_cooldown_seconds: float = 60.0,
        cache: AIResponseCache | None = None,
        environment: str = "development",
    ) -> None:
        if not providers:
            raise ValueError("FallbackManager requires at least one provider.")
        self._providers = list(providers)
        self._fallback_enabled = fallback_enabled
        self._cb_threshold = max(1, int(circuit_breaker_threshold))
        self._cb_cooldown = max(0.05, float(circuit_breaker_cooldown_seconds))
        self._cache = cache or AIResponseCache(enabled=False)
        self._environment = (environment or "development").strip().lower()
        self._stats: dict[str, ProviderStats] = {
            p.name: ProviderStats() for p in self._providers
        }
        self._active_provider_name: str = self._providers[0].name
        self._total_fallbacks: int = 0
        self._total_requests: int = 0

    @property
    def name(self) -> str:
        return self._active_provider_name

    @property
    def model(self) -> str:
        active = next((p for p in self._providers if p.name == self._active_provider_name), self._providers[0])
        return active.model

    @property
    def supports_tools(self) -> bool:
        return any(p.supports_tools for p in self._providers)

    @property
    def supports_streaming(self) -> bool:
        return any(p.supports_streaming for p in self._providers)

    @property
    def cache(self) -> AIResponseCache:
        return self._cache

    def _get_stats(self, provider_name: str) -> ProviderStats:
        return self._stats.setdefault(provider_name, ProviderStats())

    def _circuit_allows(self, provider_name: str) -> bool:
        st = self._get_stats(provider_name)
        if st.circuit_state == "closed":
            return True
        if st.circuit_state == "open":
            if st.circuit_opened_at is not None and (time.monotonic() - st.circuit_opened_at) >= self._cb_cooldown:
                st.circuit_state = "half_open"
                return True
            return False
        # half_open allows a single probe
        return True

    def _record_success(
        self,
        provider_name: str,
        latency_ms: float,
        usage: UsageMetadata | None,
    ) -> None:
        st = self._get_stats(provider_name)
        st.successes += 1
        st.total_latency_ms += latency_ms
        st.latency_samples += 1
        st.consecutive_failures = 0
        st.circuit_state = "closed"
        st.circuit_opened_at = None
        st.last_error = None
        st.last_error_code = None
        st.last_success_at = datetime.now(timezone.utc).isoformat()
        if usage is not None:
            if usage.prompt_tokens:
                st.total_prompt_tokens += int(usage.prompt_tokens)
            if usage.completion_tokens:
                st.total_completion_tokens += int(usage.completion_tokens)
            if usage.total_tokens:
                st.total_tokens += int(usage.total_tokens)
        self._active_provider_name = provider_name

    def _record_failure(self, provider_name: str, exc: ProviderError, latency_ms: float) -> None:
        st = self._get_stats(provider_name)
        st.failures += 1
        st.total_latency_ms += latency_ms
        st.latency_samples += 1
        st.last_error_code = exc.code
        st.last_error = str(exc)[:300]
        st.last_failure_at = datetime.now(timezone.utc).isoformat()
        if exc.code == "RATE_LIMITED":
            st.rate_limits_429 += 1
        if exc.code in TRANSIENT_FALLBACK_CODES and exc.code != "CIRCUIT_OPEN":
            st.consecutive_failures += 1
            if st.consecutive_failures >= self._cb_threshold:
                st.circuit_state = "open"
                st.circuit_opened_at = time.monotonic()
                logger.warning(
                    "ai_circuit_opened provider=%s consecutive_failures=%d cooldown_s=%.1f",
                    provider_name,
                    st.consecutive_failures,
                    self._cb_cooldown,
                )

    def _is_backup_ineligible(self, provider: LLMProvider) -> str | None:
        """Return a skip reason if a non-primary provider is unconfigured, disabled, or unlicensed."""
        if getattr(provider, "license_blocked", False):
            return "license_restricted_in_production"
        if hasattr(provider, "enabled") and not getattr(provider, "enabled"):
            return "disabled"
        cfg_err = getattr(provider, "_config_error", None)
        if cfg_err:
            return "not_configured"
        return None

    async def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 30.0,
    ) -> AssistantTurn:
        self._total_requests += 1

        cache_eligible = self._cache.enabled and is_cacheable_request(messages)
        cache_key = (
            build_cache_key(
                system_prompt=system_prompt,
                messages=messages,
                tools=tools,
                max_output_tokens=max_output_tokens,
            )
            if cache_eligible
            else None
        )
        if cache_key is not None:
            cached = self._cache.get(cache_key)
            if cached is not None:
                logger.info("ai_cache_hit provider=%s model=%s", cached.provider, cached.model)
                return cached

        candidates = self._providers if self._fallback_enabled else self._providers[:1]
        errors: list[ProviderError] = []
        used_fallback = False

        for idx, provider in enumerate(candidates):
            is_primary = idx == 0
            st = self._get_stats(provider.name)

            if not is_primary:
                skip_reason = self._is_backup_ineligible(provider)
                if skip_reason is not None:
                    logger.info("ai_backup_skipped provider=%s reason=%s", provider.name, skip_reason)
                    continue

            if not self._circuit_allows(provider.name):
                cb_err = ProviderError(
                    "CIRCUIT_OPEN",
                    f"Circuit breaker open for provider '{provider.name}' (cooling down).",
                    provider=provider.name,
                    model=provider.model,
                    retryable=True,
                )
                errors.append(cb_err)
                st.fallback_out += 1
                used_fallback = True
                continue

            if used_fallback:
                st.fallback_in += 1

            st.requests += 1
            started = time.perf_counter()
            try:
                turn = await provider.generate_turn(
                    system_prompt=system_prompt,
                    messages=messages,
                    tools=tools,
                    max_output_tokens=max_output_tokens,
                    timeout_seconds=timeout_seconds,
                )
                latency_ms = (time.perf_counter() - started) * 1000.0
                self._record_success(provider.name, latency_ms, turn.usage)
                if cache_key is not None and not turn.tool_calls:
                    self._cache.set(cache_key, turn)
                if used_fallback:
                    self._total_fallbacks += 1
                    logger.info(
                        "ai_fallback_succeeded provider=%s model=%s latency_ms=%.0f",
                        provider.name,
                        provider.model,
                        latency_ms,
                    )
                return turn
            except ProviderError as exc:
                latency_ms = (time.perf_counter() - started) * 1000.0
                self._record_failure(provider.name, exc, latency_ms)
                errors.append(exc)

                # Never hide invalid API keys, bad requests, or paid-model rejections on primary!
                if is_primary and exc.code in NON_FALLBACK_PRIMARY_CODES:
                    raise
                if not is_primary and exc.code in NON_FALLBACK_PRIMARY_CODES:
                    # Only skip non-primary if it's misconfigured/paid/unverified; still raise auth?
                    # Per spec: do not switch providers for invalid auth/payload/unsupported config.
                    raise
                if not self._fallback_enabled or exc.code not in TRANSIENT_FALLBACK_CODES:
                    # Also allow skipping primary if primary is NVIDIA license-blocked in prod
                    if exc.code == "LICENSE_RESTRICTED" and self._fallback_enabled:
                        st.fallback_out += 1
                        used_fallback = True
                        continue
                    raise

                st.fallback_out += 1
                used_fallback = True
                logger.warning(
                    "ai_provider_failover from=%s code=%s latency_ms=%.0f",
                    provider.name,
                    exc.code,
                    latency_ms,
                )

        summary = "; ".join(f"{e.provider}:{e.code}" for e in errors) or "no eligible providers"
        raise ProviderError(
            "ALL_PROVIDERS_UNAVAILABLE",
            f"All configured AI providers are temporarily unavailable ({summary}).",
            provider="fallback_manager",
            model="none",
            retryable=True,
        )

    async def stream_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 30.0,
    ) -> AsyncIterator[StreamChunk]:
        self._total_requests += 1
        candidates = self._providers if self._fallback_enabled else self._providers[:1]
        errors: list[ProviderError] = []
        used_fallback = False

        for idx, provider in enumerate(candidates):
            is_primary = idx == 0
            st = self._get_stats(provider.name)

            if not is_primary:
                skip_reason = self._is_backup_ineligible(provider)
                if skip_reason is not None:
                    continue

            if not self._circuit_allows(provider.name):
                errors.append(
                    ProviderError(
                        "CIRCUIT_OPEN",
                        f"Circuit breaker open for '{provider.name}'.",
                        provider=provider.name,
                        model=provider.model,
                        retryable=True,
                    )
                )
                st.fallback_out += 1
                used_fallback = True
                continue

            if used_fallback:
                st.fallback_in += 1

            st.requests += 1
            started = time.perf_counter()
            emitted_any_output = False
            final_usage: UsageMetadata | None = None
            try:
                async for chunk in provider.stream_turn(
                    system_prompt=system_prompt,
                    messages=messages,
                    tools=tools,
                    max_output_tokens=max_output_tokens,
                    timeout_seconds=timeout_seconds,
                ):
                    if chunk.kind in ("text_delta", "tool_call"):
                        emitted_any_output = True
                    if chunk.kind == "done" and chunk.usage is not None:
                        final_usage = chunk.usage
                    yield chunk
                latency_ms = (time.perf_counter() - started) * 1000.0
                self._record_success(provider.name, latency_ms, final_usage)
                if used_fallback:
                    self._total_fallbacks += 1
                return
            except ProviderError as exc:
                latency_ms = (time.perf_counter() - started) * 1000.0
                self._record_failure(provider.name, exc, latency_ms)
                errors.append(exc)

                # CRITICAL: never duplicate output mid-stream after emitting chunks!
                if emitted_any_output:
                    raise
                if exc.code in NON_FALLBACK_PRIMARY_CODES:
                    raise
                if not self._fallback_enabled or (
                    exc.code not in TRANSIENT_FALLBACK_CODES and exc.code != "LICENSE_RESTRICTED"
                ):
                    raise

                st.fallback_out += 1
                used_fallback = True
                logger.warning(
                    "ai_stream_failover from=%s code=%s",
                    provider.name,
                    exc.code,
                )

        summary = "; ".join(f"{e.provider}:{e.code}" for e in errors) or "no eligible providers"
        raise ProviderError(
            "ALL_PROVIDERS_UNAVAILABLE",
            f"All configured AI providers are temporarily unavailable ({summary}).",
            provider="fallback_manager",
            model="none",
            retryable=True,
        )

    async def health_check(self) -> ProviderHealth:
        """Probe the active primary (or first available eligible provider) without leaking secrets."""
        for idx, provider in enumerate(self._providers):
            if idx > 0 and self._is_backup_ineligible(provider) is not None:
                continue
            health = await provider.health_check()
            if health.available:
                self._active_provider_name = provider.name
                return health
        first = self._providers[0]
        return await first.health_check()

    async def get_health_snapshot(self, *, probe_remote: bool = True) -> dict[str, Any]:
        """Return full non-secret monitoring telemetry for `GET /api/ai/health`."""
        provider_reports: list[dict[str, Any]] = []
        any_available = False
        first_available: str | None = None

        for idx, provider in enumerate(self._providers):
            st = self._get_stats(provider.name)
            if probe_remote:
                h = await provider.health_check()
                available = h.available
                detail = h.detail
                quota = h.quota_remaining
                supports_tools = h.supports_tools
                supports_streaming = h.supports_streaming
            else:
                skip_reason = self._is_backup_ineligible(provider) if idx > 0 else None
                cfg_err = getattr(provider, "_config_error", None)
                license_blocked = bool(getattr(provider, "license_blocked", False))
                available = not cfg_err and not license_blocked and skip_reason is None and self._circuit_allows(provider.name)
                detail = skip_reason or cfg_err or ("ready" if available else "unavailable")
                quota = "unknown"
                supports_tools = provider.supports_tools
                supports_streaming = provider.supports_streaming

            if available and not any_available:
                any_available = True
                first_available = provider.name

            report: dict[str, Any] = {
                "provider": provider.name,
                "priority": idx + 1,
                "model": provider.model,
                "available": available,
                "supports_tools": supports_tools,
                "supports_streaming": supports_streaming,
                "detail": detail,
                "quota_status": quota,
                "circuit_breaker": {
                    "state": st.circuit_state,
                    "consecutive_failures": st.consecutive_failures,
                    "threshold": self._cb_threshold,
                    "cooldown_seconds": self._cb_cooldown,
                },
                "metrics": {
                    "requests": st.requests,
                    "successes": st.successes,
                    "failures": st.failures,
                    "rate_limits_429": st.rate_limits_429,
                    "avg_latency_ms": st.avg_latency_ms,
                    "prompt_tokens": st.total_prompt_tokens,
                    "completion_tokens": st.total_completion_tokens,
                    "total_tokens": st.total_tokens,
                    "fallback_out": st.fallback_out,
                    "fallback_in": st.fallback_in,
                    "last_error_code": st.last_error_code,
                    "last_success_at": st.last_success_at,
                    "last_failure_at": st.last_failure_at,
                },
            }
            if provider.name == "nvidia":
                report["production_licensed"] = bool(getattr(provider, "_production_licensed", False))
                report["license_blocked_in_production"] = bool(getattr(provider, "license_blocked", False))
            if provider.name == "openrouter":
                report["free_only"] = bool(getattr(provider, "_free_only", True))
                report["enabled"] = bool(getattr(provider, "enabled", True))
                report["pricing_verified"] = getattr(provider, "pricing_verified", None)
                report["pricing_detail"] = getattr(provider, "pricing_detail", "unverified")
                report["context_length"] = getattr(provider, "context_length", None)

            provider_reports.append(report)

        return {
            "status": "ok" if any_available else "degraded",
            "environment": self._environment,
            "fallback_enabled": self._fallback_enabled,
            "priority_chain": [p.name for p in self._providers],
            "active_provider": first_available or self._active_provider_name,
            "total_requests": self._total_requests,
            "total_fallbacks": self._total_fallbacks,
            "cache": self._cache.snapshot(),
            "providers": provider_reports,
        }
