"""SQLAlchemy 2.x PostgreSQL engine and session lifecycle management."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


class DatabaseConfigError(RuntimeError):
    """Raised when DATABASE_URL is missing or invalid for database operations."""


def build_engine(database_url: str, *, echo: bool = False) -> Engine:
    """Create a PostgreSQL SQLAlchemy engine from an explicit URL."""
    if not database_url:
        raise DatabaseConfigError("DATABASE_URL is not configured.")
    settings = get_settings()
    return create_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        future=True,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the lazily initialized application database engine."""
    settings = get_settings()
    return build_engine(settings.database_url, echo=settings.db_echo)


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the lazily initialized SQLAlchemy session factory."""
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session with guaranteed cleanup."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def check_database_connectivity(session: Session) -> bool:
    """Execute a lightweight SELECT 1 health check against PostgreSQL."""
    result = session.execute(text("SELECT 1")).scalar_one()
    return result == 1
