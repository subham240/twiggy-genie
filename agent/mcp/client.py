"""Real MCP Streamable HTTP client wrapping official `mcp 2.4.1` SDK.

Forwards the authenticated user's Bearer JWT in-memory per call (never persisted or logged).
Parses `mcp 2.4.1` snake_case fields (`is_error`, `structured_content`, `input_schema`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from agent.providers.base import ToolDefinition


@dataclass(frozen=True)
class MCPToolResult:
    tool_name: str
    is_error: bool
    payload: dict[str, Any]
    error_code: str | None = None
    error_message: str | None = None


def _extract_error_dict(raw_text: str) -> tuple[str, str]:
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        brace = raw_text.find("{")
        if brace != -1:
            try:
                parsed = json.loads(raw_text[brace:])
            except json.JSONDecodeError:
                return "MCP_TOOL_ERROR", raw_text
        else:
            return "MCP_TOOL_ERROR", raw_text

    err = parsed.get("error") if isinstance(parsed, dict) else None
    if isinstance(err, dict):
        return str(err.get("code", "MCP_TOOL_ERROR")), str(err.get("message", raw_text))
    return "MCP_TOOL_ERROR", raw_text


class TwiggyMCPClient:
    """Async client communicating exclusively with Twiggy Genie's `/mcp` Streamable HTTP endpoint."""

    def __init__(self, mcp_url: str, *, timeout_seconds: float = 30.0) -> None:
        self._mcp_url = mcp_url
        self._timeout_seconds = timeout_seconds

    async def list_tools(self, *, bearer_token: str) -> list[ToolDefinition]:
        headers = {"Authorization": f"Bearer {bearer_token}"}
        async with httpx2.AsyncClient(headers=headers, timeout=self._timeout_seconds) as http_client:
            async with streamable_http_client(self._mcp_url, http_client=http_client) as (r, w):
                async with ClientSession(r, w) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    return [
                        ToolDefinition(
                            name=t.name,
                            description=t.description or "",
                            input_schema=dict(t.input_schema or {}),
                        )
                        for t in listed.tools
                    ]

    async def call_tool(
        self,
        *,
        bearer_token: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> MCPToolResult:
        headers = {"Authorization": f"Bearer {bearer_token}"}
        async with httpx2.AsyncClient(headers=headers, timeout=self._timeout_seconds) as http_client:
            async with streamable_http_client(self._mcp_url, http_client=http_client) as (r, w):
                async with ClientSession(r, w) as session:
                    await session.initialize()
                    res = await session.call_tool(tool_name, arguments)

                    if res.is_error:
                        raw = res.content[0].text if res.content else "MCP tool call failed."
                        code, message = _extract_error_dict(raw)
                        return MCPToolResult(
                            tool_name=tool_name,
                            is_error=True,
                            payload={"error": {"code": code, "message": message}},
                            error_code=code,
                            error_message=message,
                        )

                    if res.structured_content is not None:
                        payload = dict(res.structured_content)
                    elif res.content:
                        payload = json.loads(res.content[0].text)
                    else:
                        payload = {}
                    return MCPToolResult(
                        tool_name=tool_name,
                        is_error=False,
                        payload=payload,
                    )
