"""Provider-independent LLM adapter protocol and normalized message/tool DTOs."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

MessageRole = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True)
class ChatMessage:
    role: MessageRole
    content: str
    tool_call_id: str | None = None
    tool_name: str | None = None
    tool_calls: list[ToolCallRequest] = field(default_factory=list)


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCallRequest:
    id: str
    name: str
    arguments: dict[str, Any]
    extra_content: dict[str, Any] | None = None


@dataclass(frozen=True)
class UsageMetadata:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True)
class ProviderHealth:
    provider: str
    model: str
    available: bool
    supports_tools: bool
    supports_streaming: bool
    detail: str | None = None
    quota_remaining: str = "unknown"


@dataclass(frozen=True)
class AssistantTurn:
    text: str
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    provider: str = "mock"
    model: str = "mock-v1"
    usage: UsageMetadata | None = None
    finish_reason: str | None = None


@dataclass(frozen=True)
class StreamChunk:
    kind: Literal["text_delta", "tool_call", "done"]
    text: str = ""
    tool_call: ToolCallRequest | None = None
    usage: UsageMetadata | None = None


class ProviderError(Exception):
    """Normalized provider failure supporting future Stage 6B routing/fallback."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        provider: str,
        model: str,
        retryable: bool = False,
        retry_after_seconds: float | None = None,
    ) -> None:
        self.code = code
        self.provider = provider
        self.model = model
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        super().__init__(message)


class LLMProvider(Protocol):
    """Normalized provider adapter contract shared across Mock, Gemini, Groq, and OpenRouter."""

    name: str
    model: str
    supports_tools: bool
    supports_streaming: bool

    async def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
    ) -> AssistantTurn:
        ...

    def stream_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
    ) -> AsyncIterator[StreamChunk]:
        ...

    async def health_check(self) -> ProviderHealth:
        ...
