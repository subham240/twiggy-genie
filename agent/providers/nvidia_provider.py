"""NVIDIA NIM provider adapter (Secondary; dev/test gated unless commercially licensed)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from .base import (
    AssistantTurn,
    ChatMessage,
    ProviderError,
    ProviderHealth,
    StreamChunk,
    ToolDefinition,
)
from .remote_provider import RemoteInferenceProvider

DEFAULT_NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"


class NvidiaNimProvider(RemoteInferenceProvider):
    """Secondary provider targeting NVIDIA-hosted NIM OpenAI-compatible endpoints.

    IMPORTANT: NVIDIA free Developer Program endpoints are restricted to prototyping,
    research, development, and testing. In production (`environment="production"`),
    this provider is disabled unless `production_licensed=True`.
    """

    def __init__(
        self,
        *,
        api_key: str,
        model: str = DEFAULT_NVIDIA_MODEL,
        base_url: str = DEFAULT_NVIDIA_BASE_URL,
        environment: str = "development",
        production_licensed: bool = False,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        temperature: float = 0.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._production_licensed = production_licensed
        self._environment_name = (environment or "development").strip().lower()
        super().__init__(
            name="nvidia",
            base_url=base_url or DEFAULT_NVIDIA_BASE_URL,
            model=model or DEFAULT_NVIDIA_MODEL,
            api_key=api_key,
            environment=environment,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            temperature=temperature,
            transport=transport,
        )
        if self._environment_name == "production" and not self._production_licensed:
            self._license_error: str | None = (
                "NVIDIA free Developer Program endpoints are disabled for end-user production "
                "traffic. Set NVIDIA_PRODUCTION_LICENSED=true only with a commercial license."
            )
        else:
            self._license_error = None

    @property
    def is_eligible(self) -> bool:
        return self._license_error is None and bool(self._api_key)

    @property
    def license_blocked(self) -> bool:
        return self._license_error is not None

    def _check_license(self) -> None:
        if self._license_error is not None:
            raise ProviderError(
                "LICENSE_RESTRICTED",
                self._license_error,
                provider=self.name,
                model=self.model,
                retryable=False,
            )

    async def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 30.0,
    ) -> AssistantTurn:
        self._check_license()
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
        self._check_license()
        async for chunk in super().stream_turn(
            system_prompt=system_prompt,
            messages=messages,
            tools=tools,
            max_output_tokens=max_output_tokens,
            timeout_seconds=timeout_seconds,
        ):
            yield chunk

    async def health_check(self) -> ProviderHealth:
        if self._license_error is not None:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail=self._license_error,
                quota_remaining="restricted",
            )
        return await super().health_check()
