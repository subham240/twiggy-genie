"""Structured agent turn response DTOs."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolExecutionSummary:
    tool_name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    is_error: bool
    error_code: str | None = None


@dataclass(frozen=True)
class AgentTurnResponse:
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    reply: str
    provider: str
    model: str
    tool_calls: list[ToolExecutionSummary] = field(default_factory=list)
    safety_warnings: list[str] = field(default_factory=list)
