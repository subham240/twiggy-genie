"""Policy-enforced, idempotent MCP tool executor with PostgreSQL invocation audit logging."""

from __future__ import annotations

import time
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agent.mcp.client import MCPToolResult, TwiggyMCPClient
from agent.safety.tool_policy import (
    ToolPolicyError,
    build_invocation_key,
    validate_tool_call,
)
from app.models.agent import AgentToolInvocation


class ToolExecutor:
    """Validates tool policies, prevents duplicate execution on retries/fallbacks, and audits."""

    def __init__(self, mcp_client: TwiggyMCPClient) -> None:
        self._mcp = mcp_client

    async def execute(
        self,
        *,
        session: Session,
        conversation_id: uuid.UUID,
        turn_id: str,
        tool_call_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        bearer_token: str,
        provider: str,
        model: str,
    ) -> MCPToolResult:
        try:
            validated_args = validate_tool_call(tool_name, arguments)
        except ToolPolicyError as exc:
            return MCPToolResult(
                tool_name=tool_name,
                is_error=True,
                payload={"error": {"code": exc.code, "message": str(exc)}},
                error_code=exc.code,
                error_message=str(exc),
            )

        invocation_key = build_invocation_key(
            conversation_id=str(conversation_id),
            turn_id=turn_id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            arguments=validated_args,
        )

        # Idempotency check: never re-execute a completed tool call with same invocation_key
        existing = session.execute(
            select(AgentToolInvocation).where(
                AgentToolInvocation.invocation_key == invocation_key
            )
        ).scalar_one_or_none()
        if existing is not None:
            return MCPToolResult(
                tool_name=existing.tool_name,
                is_error=existing.is_error,
                payload=dict(existing.result_json or {}),
                error_code=existing.error_code,
                error_message=(
                    (existing.result_json or {}).get("error", {}).get("message")
                    if existing.is_error
                    else None
                ),
            )

        started = time.perf_counter()
        try:
            result = await self._mcp.call_tool(
                bearer_token=bearer_token,
                tool_name=tool_name,
                arguments=validated_args,
            )
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            err_payload = {
                "error": {
                    "code": "MCP_TRANSPORT_ERROR",
                    "message": "Failed to reach the Twiggy MCP server.",
                }
            }
            record = AgentToolInvocation(
                conversation_id=conversation_id,
                invocation_key=invocation_key,
                tool_name=tool_name,
                arguments_json=validated_args,
                result_json=err_payload,
                is_error=True,
                error_code="MCP_TRANSPORT_ERROR",
                provider=provider,
                model=model,
                duration_ms=duration_ms,
            )
            session.add(record)
            session.commit()
            return MCPToolResult(
                tool_name=tool_name,
                is_error=True,
                payload=err_payload,
                error_code="MCP_TRANSPORT_ERROR",
                error_message=err_payload["error"]["message"],
            )

        duration_ms = int((time.perf_counter() - started) * 1000)
        record = AgentToolInvocation(
            conversation_id=conversation_id,
            invocation_key=invocation_key,
            tool_name=tool_name,
            arguments_json=validated_args,
            result_json=result.payload,
            is_error=result.is_error,
            error_code=result.error_code,
            provider=provider,
            model=model,
            duration_ms=duration_ms,
        )
        session.add(record)
        session.commit()
        return result
