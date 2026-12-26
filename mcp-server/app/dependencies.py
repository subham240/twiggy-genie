"""Database session and authenticated principal dependencies for MCP tools."""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory

from .context import AuthenticatedPrincipal, get_authenticated_principal
from .utils.errors import raise_tool_error

# Optional session factory override for isolated Pytest runs
_session_factory_override: Callable[[], Session] | None = None


def set_session_factory_override(factory: Callable[[], Session] | None) -> None:
    """Allow isolated tests to supply a transaction-scoped PostgreSQL session factory."""
    global _session_factory_override
    _session_factory_override = factory


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session with guaranteed cleanup (reusing backend engine)."""
    if _session_factory_override is not None:
        session = _session_factory_override()
        try:
            yield session
        finally:
            session.close()
        return

    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def require_authenticated_principal() -> AuthenticatedPrincipal:
    """Return the verified Bearer-JWT principal or fail closed with UNAUTHORIZED."""
    principal = get_authenticated_principal()
    if principal is None:
        raise_tool_error(
            "UNAUTHORIZED",
            "Authentication required. Supply a valid Authorization: Bearer <JWT> header.",
            status_code=401,
        )
    return principal


def get_backend_settings() -> Settings:
    return get_settings()
