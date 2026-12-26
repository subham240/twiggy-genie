"""Authenticated agent conversation and chat routes (Stage 6A foundation)."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.core.agent import GenieAgent  # noqa: E402
from agent.core.conversation_manager import (  # noqa: E402
    ConversationManager,
    ConversationNotFoundError,
)
from agent.core.orchestrator import format_sse_event  # noqa: E402
from agent.providers.base import ProviderError  # noqa: E402
from agent.safety.input_validation import InputValidationError, redact_secrets  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.core.security import get_current_user  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.agent import (  # noqa: E402
    AgentMessageResponse,
    AgentToolInvocationResponse,
    ChatRequest,
    ChatResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    InferenceStatusResponse,
    ToolCallSummaryDTO,
)

router = APIRouter(prefix="/api/agent", tags=["agent"])
_bearer_scheme = HTTPBearer(auto_error=False)


def get_genie_agent(settings: Settings = Depends(get_settings)) -> GenieAgent:
    """Dependency factory returning GenieAgent (overridable in tests)."""
    return GenieAgent(settings=settings)


@router.post(
    "/conversations",
    response_model=ConversationSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new persistent conversation",
)
def create_conversation(
    payload: ConversationCreateRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> ConversationSummaryResponse:
    conv = ConversationManager(session).create(current_user.id, title=payload.title)
    return ConversationSummaryResponse(
        id=conv.id,
        title=conv.title,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.get(
    "/conversations",
    response_model=list[ConversationSummaryResponse],
    summary="List authenticated user's conversations",
)
def list_conversations(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> list[ConversationSummaryResponse]:
    rows = ConversationManager(session).list_for_user(current_user.id)
    return [
        ConversationSummaryResponse(
            id=c.id,
            title=c.title,
            summary=c.summary,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in rows
    ]


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Get an owned conversation with messages and tool invocations",
)
def get_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> ConversationDetailResponse:
    try:
        conv = ConversationManager(session).get_for_user(current_user.id, conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[
            AgentMessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                provider=m.provider,
                model=m.model,
                task_category=m.task_category,
                metadata_json=m.metadata_json,
                created_at=m.created_at,
            )
            for m in conv.messages
        ],
        tool_invocations=[
            AgentToolInvocationResponse(
                id=t.id,
                tool_name=t.tool_name,
                arguments_json=t.arguments_json,
                result_json=t.result_json,
                is_error=t.is_error,
                error_code=t.error_code,
                duration_ms=t.duration_ms,
                created_at=t.created_at,
            )
            for t in conv.tool_invocations
        ],
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned conversation",
)
def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    try:
        ConversationManager(session).delete_for_user(current_user.id, conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/status",
    response_model=InferenceStatusResponse,
    summary="Check active AI inference provider status (never exposes secrets)",
)
async def inference_status(
    settings: Settings = Depends(get_settings),
    agent: GenieAgent = Depends(get_genie_agent),
) -> InferenceStatusResponse:
    health = await agent.get_status()
    return InferenceStatusResponse(
        provider=health.provider,
        model=health.model,
        environment=settings.ai_environment,
        available=health.available,
        supports_tools=health.supports_tools,
        supports_streaming=health.supports_streaming,
        detail=redact_secrets(health.detail) if health.detail else None,
        quota_remaining=health.quota_remaining,
    )


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Send a message to the Genie AI Agent",
)
async def chat(
    payload: ChatRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    agent: GenieAgent = Depends(get_genie_agent),
) -> ChatResponse:
    raw_token = credentials.credentials if credentials else ""
    try:
        turn = await agent.chat(
            session=session,
            user_id=current_user.id,
            bearer_token=raw_token,
            message=payload.message,
            conversation_id=payload.conversation_id,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InputValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except ProviderError as exc:
        if exc.code == "RATE_LIMITED":
            http_status = status.HTTP_429_TOO_MANY_REQUESTS
        elif exc.code == "TIMEOUT":
            http_status = status.HTTP_504_GATEWAY_TIMEOUT
        else:
            http_status = status.HTTP_503_SERVICE_UNAVAILABLE
        headers = {}
        if exc.retry_after_seconds is not None:
            headers["Retry-After"] = str(int(max(1, exc.retry_after_seconds)))
        raise HTTPException(
            status_code=http_status,
            detail=redact_secrets(str(exc)),
            headers=headers or None,
        ) from exc

    return ChatResponse(
        conversation_id=turn.conversation_id,
        message_id=turn.message_id,
        reply=turn.reply,
        provider=turn.provider,
        model=turn.model,
        tool_calls=[
            ToolCallSummaryDTO(
                tool_name=t.tool_name,
                arguments=t.arguments,
                result=t.result,
                is_error=t.is_error,
                error_code=t.error_code,
            )
            for t in turn.tool_calls
        ],
        safety_warnings=turn.safety_warnings,
    )


@router.post(
    "/chat/stream",
    summary="Stream a Genie AI Agent turn as Server-Sent Events (SSE)",
)
async def chat_stream(
    payload: ChatRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    agent: GenieAgent = Depends(get_genie_agent),
) -> StreamingResponse:
    raw_token = credentials.credentials if credentials else ""

    async def _event_gen():
        try:
            async for event in agent.stream_chat(
                session=session,
                user_id=current_user.id,
                bearer_token=raw_token,
                message=payload.message,
                conversation_id=payload.conversation_id,
            ):
                yield format_sse_event(event["event"], event["data"])
        except ConversationNotFoundError as exc:
            yield format_sse_event("error", {"code": "NOT_FOUND", "message": str(exc)})
        except InputValidationError as exc:
            yield format_sse_event("error", {"code": "VALIDATION_ERROR", "message": str(exc)})

    return StreamingResponse(
        _event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
