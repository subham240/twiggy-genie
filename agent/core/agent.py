"""High-level GenieAgent facade wiring ProviderRegistry, TwiggyMCPClient, and Orchestrator."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.orm import Session

from agent.core.orchestrator import AgentOrchestrator
from agent.core.response_builder import AgentTurnResponse
from agent.mcp.client import TwiggyMCPClient
from agent.providers.base import LLMProvider, ProviderHealth
from agent.providers.provider_factory import build_provider
from agent.providers.registry import ProviderRegistry
from app.core.config import Settings


class GenieAgent:
    """Entry point for executing authenticated Twiggy Genie conversational turns."""

    def __init__(
        self,
        *,
        settings: Settings,
        provider: LLMProvider | None = None,
        mcp_client: TwiggyMCPClient | None = None,
    ) -> None:
        self.registry = ProviderRegistry()
        active_provider = provider if provider is not None else build_provider(settings)
        self.registry.register(active_provider, make_default=True)
        self._mcp_client = mcp_client or TwiggyMCPClient(
            settings.mcp_server_url,
            timeout_seconds=float(settings.ai_request_timeout),
        )
        self._settings = settings

    def _build_orchestrator(self) -> AgentOrchestrator:
        return AgentOrchestrator(
            provider=self.registry.get_default(),
            mcp_client=self._mcp_client,
            max_tool_rounds=self._settings.ai_max_tool_rounds,
            max_output_tokens=self._settings.ai_max_output_tokens,
            timeout_seconds=float(
                self._settings.remote_ai_timeout
                if self._settings.ai_provider in ("remote", "local")
                else self._settings.ai_request_timeout
            ),
            max_context_messages=self._settings.ai_context_max_messages,
            high_value_threshold_inr=self._settings.high_value_order_threshold_inr,
        )

    async def get_status(self) -> ProviderHealth:
        return await self.registry.get_default().health_check()

    async def chat(
        self,
        *,
        session: Session,
        user_id: uuid.UUID,
        bearer_token: str,
        message: str,
        conversation_id: uuid.UUID | None = None,
    ) -> AgentTurnResponse:
        return await self._build_orchestrator().handle_turn(
            session=session,
            user_id=user_id,
            bearer_token=bearer_token,
            user_message=message,
            conversation_id=conversation_id,
        )

    def stream_chat(
        self,
        *,
        session: Session,
        user_id: uuid.UUID,
        bearer_token: str,
        message: str,
        conversation_id: uuid.UUID | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        return self._build_orchestrator().stream_turn(
            session=session,
            user_id=user_id,
            bearer_token=bearer_token,
            user_message=message,
            conversation_id=conversation_id,
            environment=self._settings.ai_environment,
        )
