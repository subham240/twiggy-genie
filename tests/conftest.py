"""Shared Pytest fixtures using an isolated PostgreSQL test database.

Never runs destructive operations against the primary development DATABASE_URL.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402


def _resolve_test_db_url() -> str:
    settings = get_settings()
    test_url = os.environ.get("TEST_DATABASE_URL") or settings.test_database_url
    if not test_url:
        raise pytest.UsageError(
            "TEST_DATABASE_URL is not configured. Refusing to run PostgreSQL tests."
        )
    if settings.database_url and test_url == settings.database_url:
        raise pytest.UsageError(
            "TEST_DATABASE_URL must be isolated from DATABASE_URL."
        )
    if "test" not in test_url.rsplit("/", 1)[-1].lower():
        raise pytest.UsageError(
            "TEST_DATABASE_URL database name must include 'test' for safety."
        )
    return test_url


@pytest.fixture(scope="session")
def test_db_url() -> str:
    return _resolve_test_db_url()


@pytest.fixture(scope="session")
def alembic_config(test_db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.cmd_opts = None
    return cfg


@pytest.fixture(scope="session")
def pg_engine(test_db_url: str, alembic_config: Config) -> Generator[Engine, None, None]:
    """Migrate isolated PostgreSQL test DB to head once per test session."""
    prev = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_db_url
    try:
        command.downgrade(alembic_config, "base")
        command.upgrade(alembic_config, "head")
    finally:
        if prev is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev

    engine = create_engine(test_db_url, pool_pre_ping=True, future=True)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(pg_engine: Engine) -> Generator[Session, None, None]:
    """Provide an isolated transactional session rolled back after every test."""
    connection = pg_engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def clean_db_session(pg_engine: Engine) -> Generator[Session, None, None]:
    """Provide a session on freshly truncated tables inside an isolated rollback scope."""
    connection = pg_engine.connect()
    transaction = connection.begin()
    connection.execute(
        text(
            "TRUNCATE TABLE agent_tool_invocations, agent_messages, agent_conversations, "
            "order_events, order_confirmations, order_items, orders, "
            "cart_items, carts, user_allergens, user_addresses, user_profiles, users, "
            "dish_allergens, dishes, allergens, restaurants RESTART IDENTITY CASCADE"
        )
    )
    session_factory = sessionmaker(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
