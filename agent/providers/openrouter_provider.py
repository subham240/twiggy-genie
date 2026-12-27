"""OpenRouter Free Models adapter (Quaternary; STRICT zero-cost pricing guard)."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .base import (
    AssistantTurn,
    ChatMessage,
    ProviderError,
    ProviderHealth,
    StreamChunk,
    ToolDefinition,
)
from .remote_provider import RemoteInferenceProvider, _redact_key

DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "openrouter/free"
_PRICING_CACHE_TTL_SECONDS = 300.0


def _parse_zero_price(raw: Any) -> bool:
    """Return True strictly when `raw` parses cleanly to numeric 0.0."""
    if raw is None or isinstance(raw, bool):
        return False
    try:
        return float(str(raw).strip()) == 0.0
    except (ValueError, TypeError):
        return False


class OpenRouterFreeProvider(RemoteInferenceProvider):
    """OpenRouter provider restricted strictly to verified zero-cost free models.

    Guards enforced before EVERY inference call (cached 5 min):
    1. Rejects any paid model (prompt > 0 OR completion > 0).
    2. Rejects any model with missing or unverifiable pricing.
    3. When `free_only=True`, rejects explicit model IDs that are neither `openrouter/free`
       nor end with `:free`.
    4. Never purchases credits, never falls back to paid models.
    """

    def __init__(
        self,
        *,
        api_key: str,
        model: str = DEFAULT_OPENROUTER_MODEL,
        base_url: str = DEFAULT_OPENROUTER_BASE_URL,
        enabled: bool = True,
        free_only: bool = True,
        environment: str = "development",
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        temperature: float = 0.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._enabled = enabled
        self._free_only = free_only
        self._pricing_cache: tuple[float, dict[str, Any]] | None = None
        super().__init__(
            name="openrouter",
            base_url=base_url or DEFAULT_OPENROUTER_BASE_URL,
            model=model or DEFAULT_OPENROUTER_MODEL,
            api_key=api_key,
            environment=environment,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            temperature=temperature,
            transport=transport,
        )
        # Track last pricing verification state for /api/ai/health
        self.pricing_verified: bool | None = None
        self.pricing_detail: str = "unverified"
        self.context_length: int | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _headers(self) -> dict[str, str]:
        headers = super()._headers()
        headers["HTTP-Referer"] = "https://twiggy-genie-chi-bice.vercel.app"
        headers["X-Title"] = "Twiggy Genie"
        return headers

    def _is_explicitly_allowed_model_id(self) -> bool:
        m = self.model.strip().lower()
        return m == "openrouter/free" or m.endswith(":free")

    async def verify_free_model(self, *, force: bool = False) -> dict[str, Any]:
        """Verify model existence, zero input/output pricing, context window, and tool support."""
        if not self._enabled:
            self.pricing_verified = False
            self.pricing_detail = "OpenRouter provider disabled via OPENROUTER_ENABLED=false."
            raise ProviderError(
                "PROVIDER_DISABLED",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=False,
            )

        if self._free_only and not self._is_explicitly_allowed_model_id():
            self.pricing_verified = False
            self.pricing_detail = (
                f"Rejected model '{self.model}': OPENROUTER_FREE_ONLY=true allows only "
                "'openrouter/free' or model IDs ending in ':free'."
            )
            raise ProviderError(
                "PAID_MODEL_REJECTED",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=False,
            )

        now = time.monotonic()
        if not force and self._pricing_cache and (now - self._pricing_cache[0]) < _PRICING_CACHE_TTL_SECONDS:
            return self._pricing_cache[1]

        url = f"{self._base_url}/models"
        try:
            async with self._client(min(self._timeout_seconds, 10.0)) as client:
                resp = await client.get(url, headers=self._headers())
        except httpx.TimeoutException as exc:
            self.pricing_verified = False
            self.pricing_detail = "Pricing verification timed out."
            raise ProviderError(
                "TIMEOUT",
                "OpenRouter model catalog verification timed out.",
                provider=self.name,
                model=self.model,
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            self.pricing_verified = False
            self.pricing_detail = f"Catalog connection error: {_redact_key(str(exc), self._api_key)}"
            raise ProviderError(
                "CONNECTION_ERROR",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=True,
            ) from exc

        if resp.status_code in (401, 403):
            self.pricing_verified = False
            self.pricing_detail = f"Authentication failed (HTTP {resp.status_code})."
            raise ProviderError(
                "AUTH_ERROR",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=False,
            )
        if resp.status_code == 429:
            raise ProviderError(
                "RATE_LIMITED",
                "OpenRouter model catalog rate-limited (HTTP 429).",
                provider=self.name,
                model=self.model,
                retryable=True,
            )
        if resp.status_code >= 500:
            raise ProviderError(
                "SERVER_ERROR",
                f"OpenRouter catalog server error (HTTP {resp.status_code}).",
                provider=self.name,
                model=self.model,
                retryable=True,
            )
        if resp.status_code >= 400:
            raise ProviderError(
                "BAD_REQUEST",
                f"OpenRouter catalog error (HTTP {resp.status_code}).",
                provider=self.name,
                model=self.model,
                retryable=False,
            )

        try:
            items = (resp.json() or {}).get("data") or []
        except Exception as exc:
            self.pricing_verified = False
            self.pricing_detail = "Invalid JSON from OpenRouter /models catalog."
            raise ProviderError(
                "PRICING_UNVERIFIED",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=False,
            ) from exc

        entry = next(
            (m for m in items if isinstance(m, dict) and str(m.get("id", "")).strip() == self.model.strip()),
            None,
        )
        if entry is None:
            self.pricing_verified = False
            self.pricing_detail = f"Model '{self.model}' not found in live OpenRouter catalog."
            raise ProviderError(
                "PRICING_UNVERIFIED",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=False,
            )

        pricing = entry.get("pricing")
        if not isinstance(pricing, dict) or "prompt" not in pricing or "completion" not in pricing:
            self.pricing_verified = False
            self.pricing_detail = (
                f"Model '{self.model}' has missing or unverifiable pricing metadata; rejected."
            )
            raise ProviderError(
                "PRICING_UNVERIFIED",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=False,
            )

        prompt_ok = _parse_zero_price(pricing.get("prompt"))
        completion_ok = _parse_zero_price(pricing.get("completion"))
        if not (prompt_ok and completion_ok):
            self.pricing_verified = False
            self.pricing_detail = (
                f"Model '{self.model}' is NOT free (prompt={pricing.get('prompt')}, "
                f"completion={pricing.get('completion')}); strictly rejected."
            )
            raise ProviderError(
                "PAID_MODEL_REJECTED",
                self.pricing_detail,
                provider=self.name,
                model=self.model,
                retryable=False,
            )

        meta = {
            "id": entry.get("id"),
            "context_length": entry.get("context_length"),
            "supported_parameters": entry.get("supported_parameters") or [],
            "prompt_price": pricing.get("prompt"),
            "completion_price": pricing.get("completion"),
        }
        self.pricing_verified = True
        self.pricing_detail = "verified_zero_cost"
        self.context_length = entry.get("context_length")
        self._pricing_cache = (now, meta)
        return meta

    async def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 30.0,
    ) -> AssistantTurn:
        self._ensure_configured()
        await self.verify_free_model()
        return await super().generate_turn(
            system_prompt=system_prompt,
            messages=messages,
            tools=tools,
            max_output_tokens=max_output_tokens,
            timeout_seconds=timeout_seconds,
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
        self._ensure_configured()
        await self.verify_free_model()
        async for chunk in super().stream_turn(
            system_prompt=system_prompt,
            messages=messages,
            tools=tools,
            max_output_tokens=max_output_tokens,
            timeout_seconds=timeout_seconds,
        ):
            yield chunk

    async def health_check(self) -> ProviderHealth:
        if not self._enabled:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail="Disabled via OPENROUTER_ENABLED=false.",
                quota_remaining="disabled",
            )
        if not self._api_key:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail="OPENROUTER_API_KEY is not configured.",
                quota_remaining="unconfigured",
            )
        try:
            meta = await self.verify_free_model(force=True)
            supports_tools = (
                "tools" in (meta.get("supported_parameters") or [])
                or self.model == "openrouter/free"
            )
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=True,
                supports_tools=supports_tools,
                supports_streaming=self.supports_streaming,
                detail=(
                    f"Free pricing verified ($0/$0), context={meta.get('context_length')}."
                ),
                quota_remaining="free-tier",
            )
        except ProviderError as exc:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail=str(exc),
                quota_remaining="unavailable",
            )
