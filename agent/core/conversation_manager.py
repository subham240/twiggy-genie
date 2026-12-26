"""PostgreSQL-backed conversation persistence strictly scoped to the authenticated user."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from agent.safety.input_validation import redact_secrets
from app.models.agent import AgentConversation, AgentMessage


class ConversationNotFoundError(Exception):
    """Raised when a conversation does not exist or belongs to another user."""


class ConversationManager:
    """CRUD and message persistence for user-owned multi-turn conversations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, user_id: uuid.UUID, *, title: str = "New conversation") -> AgentConversation:
        conv = AgentConversation(
            user_id=user_id,
            title=redact_secrets(title.strip())[:200] or "New conversation",
        )
        self._session.add(conv)
        self._session.commit()
        self._session.refresh(conv)
        return conv

    def list_for_user(self, user_id: uuid.UUID) -> list[AgentConversation]:
        stmt = (
            select(AgentConversation)
            .where(AgentConversation.user_id == user_id)
            .order_by(AgentConversation.updated_at.desc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_for_user(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> AgentConversation:
        stmt = (
            select(AgentConversation)
            .where(
                AgentConversation.id == conversation_id,
                AgentConversation.user_id == user_id,
            )
            .options(
                selectinload(AgentConversation.messages),
                selectinload(AgentConversation.tool_invocations),
            )
            .execution_options(populate_existing=True)
        )
        conv = self._session.execute(stmt).scalar_one_or_none()
        if conv is None:
            raise ConversationNotFoundError("Conversation not found.")
        return conv

    def delete_for_user(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
        conv = self.get_for_user(user_id, conversation_id)
        self._session.delete(conv)
        self._session.commit()

    def add_message(
        self,
        conversation_id: uuid.UUID,
        *,
        role: str,
        content: str,
        provider: str | None = None,
        model: str | None = None,
        task_category: str | None = None,
        metadata_json: dict[str, Any] | None = None,
    ) -> AgentMessage:
        msg = AgentMessage(
            conversation_id=conversation_id,
            role=role,
            content=redact_secrets(content),
            provider=provider,
            model=model,
            task_category=task_category,
            metadata_json=metadata_json,
        )
        self._session.add(msg)
        self._session.commit()
        self._session.refresh(msg)
        return msg

    def update_summary(self, conversation: AgentConversation, summary: str | None) -> None:
        conversation.summary = redact_secrets(summary) if summary else None
        self._session.commit()
