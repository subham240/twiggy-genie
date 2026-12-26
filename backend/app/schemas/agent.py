"""Pydantic schemas for /api/agent/* conversation and chat endpoints (Stage 6A)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=200)


class ConversationSummaryResponse(BaseModel):
    id: uuid.UUID
    title: str
    summary: str | None = None
    created_at: datetime
    updated_at: datetime


class AgentMessageResponse(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    provider: str | None = None
    model: str | None = None
    task_category: str | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class AgentToolInvocationResponse(BaseModel):
    id: uuid.UUID
    tool_name: str
    arguments_json: dict[str, Any]
    result_json: dict[str, Any] | None = None
    is_error: bool
    error_code: str | None = None
    duration_ms: int | None = None
    created_at: datetime


class ConversationDetailResponse(ConversationSummaryResponse):
    messages: list[AgentMessageResponse]
    tool_invocations: list[AgentToolInvocationResponse]


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: uuid.UUID | None = None


class ToolCallSummaryDTO(BaseModel):
    tool_name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    is_error: bool
    error_code: str | None = None


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    reply: str
    provider: str
    model: str
    tool_calls: list[ToolCallSummaryDTO]
    safety_warnings: list[str]


class InferenceStatusResponse(BaseModel):
    provider: str
    model: str
    environment: str
    available: bool
    supports_tools: bool
    supports_streaming: bool
    detail: str | None = None
    quota_remaining: str = "unknown"
