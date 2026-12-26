"""Per-request authenticated user context (strictly independent of MCP session IDs)."""

from __future__ import annotations

import uuid
from contextvars import ContextVar, Token
from dataclasses import dataclass


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Verified user identity resolved from the HTTP Bearer JWT against PostgreSQL."""

    user_id: uuid.UUID
    email: str


_current_principal: ContextVar[AuthenticatedPrincipal | None] = ContextVar(
    "twiggy_mcp_authenticated_principal",
    default=None,
)


def set_authenticated_principal(principal: AuthenticatedPrincipal) -> Token[AuthenticatedPrincipal | None]:
    """Bind verified identity for the duration of a single HTTP request."""
    return _current_principal.set(principal)


def reset_authenticated_principal(token: Token[AuthenticatedPrincipal | None]) -> None:
    """Restore context variable after request finishes."""
    _current_principal.reset(token)


def get_authenticated_principal() -> AuthenticatedPrincipal | None:
    """Return the verified user bound to the current request, or None."""
    return _current_principal.get()
