"""Deterministic mock LLM provider for Stage 6A development and automated tests.

Requires zero external API keys, zero GPU, zero local LLM weights, and zero quota.
Supports scripted turns, tool-call simulation, and streaming deltas cleanly.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from .base import (
    AssistantTurn,
    ChatMessage,
    ProviderHealth,
    StreamChunk,
    ToolDefinition,
    UsageMetadata,
)

ScriptedHandler = Callable[[str, list[ChatMessage], list[ToolDefinition]], AssistantTurn]


class MockProvider:
    """In-memory deterministic LLMProvider used for Stage 6A foundation and unit tests."""

    def __init__(
        self,
        *,
        name: str = "mock",
        model: str = "mock-deterministic-v1",
        supports_tools: bool = True,
        supports_streaming: bool = True,
        scripted_turns: list[AssistantTurn] | None = None,
        handler: ScriptedHandler | None = None,
    ) -> None:
        self.name = name
        self.model = model
        self.supports_tools = supports_tools
        self.supports_streaming = supports_streaming
        self._scripted_turns = list(scripted_turns or [])
        self._handler = handler
        self.calls: list[dict[str, object]] = []

    async def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
    ) -> AssistantTurn:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "messages": list(messages),
                "tools": [t.name for t in tools],
                "max_output_tokens": max_output_tokens,
                "timeout_seconds": timeout_seconds,
            }
        )
        if self._handler is not None:
            return self._handler(system_prompt, messages, tools)
        if self._scripted_turns:
            return self._scripted_turns.pop(0)

        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        return AssistantTurn(
            text=(
                "I am running on the Stage 6A deterministic mock provider (no external LLM "
                "provider is configured yet). "
                f"You said: {last_user[:200]}"
            ),
            provider=self.name,
            model=self.model,
            usage=UsageMetadata(prompt_tokens=0, completion_tokens=0, total_tokens=0),
            finish_reason="stop",
        )

    async def stream_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
    ) -> AsyncIterator[StreamChunk]:
        turn = await self.generate_turn(
            system_prompt=system_prompt,
            messages=messages,
            tools=tools,
            max_output_tokens=max_output_tokens,
            timeout_seconds=timeout_seconds,
        )
        for tc in turn.tool_calls:
            yield StreamChunk(kind="tool_call", tool_call=tc)
        if turn.text:
            for word in turn.text.split(" "):
                yield StreamChunk(kind="text_delta", text=word + " ")
        yield StreamChunk(kind="done", usage=turn.usage)

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider=self.name,
            model=self.model,
            available=True,
            supports_tools=self.supports_tools,
            supports_streaming=self.supports_streaming,
            detail="Deterministic mock provider ready (zero external API cost).",
            quota_remaining="unlimited (local mock)",
        )
