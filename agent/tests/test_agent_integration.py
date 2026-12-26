"""Stage 6A integration tests: persistent conversations, real MCP orchestration, idempotency, safety."""

from __future__ import annotations

import importlib.util
import json
import os
import socket
import sys
import threading
import time
import uuid
from collections.abc import Generator
from pathlib import Path

import httpx2
import pytest
import uvicorn
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
MCP_ROOT = PROJECT_ROOT / "mcp-server"
for p in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent.core.agent import GenieAgent  # noqa: E402
from agent.mcp.client import TwiggyMCPClient  # noqa: E402
from agent.mcp.tool_executor import ToolExecutor  # noqa: E402
from agent.providers.base import AssistantTurn, ToolCallRequest  # noqa: E402
from agent.providers.mock_provider import MockProvider  # noqa: E402
from app.api.agent import get_genie_agent  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.agent import AgentConversation, AgentMessage, AgentToolInvocation  # noqa: E402
from app.services.dataset_importer import import_from_directory  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _load_mcp_main():
    spec = importlib.util.spec_from_file_location("twiggy_mcp_stage6a_entry", MCP_ROOT / "main.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["twiggy_mcp_stage6a_entry"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def stage6a_env():
    """Spin up real isolated PostgreSQL test DB + real Streamable HTTP `/mcp` server."""
    settings = get_settings()
    test_url = os.environ.get("TEST_DATABASE_URL") or settings.test_database_url
    assert test_url and "test" in test_url.rsplit("/", 1)[-1].lower()
    assert test_url != settings.database_url

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    prev_db = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_url
    try:
        command.upgrade(cfg, "head")
    finally:
        if prev_db is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev_db

    engine = create_engine(test_url, pool_pre_ping=True, future=True)
    SessionFactory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE agent_tool_invocations, agent_messages, agent_conversations, "
                "order_events, order_confirmations, order_items, orders, "
                "cart_items, carts, user_allergens, user_addresses, user_profiles, users, "
                "dish_allergens, dishes, allergens, restaurants RESTART IDENTITY CASCADE"
            )
        )
    with SessionFactory() as s:
        import_from_directory(s, settings.raw_dataset_dir)
        s.commit()

    mcp_main = _load_mcp_main()
    from twiggy_mcp.dependencies import set_session_factory_override

    set_session_factory_override(SessionFactory)
    port = _free_port()
    mcp_url = f"http://127.0.0.1:{port}/mcp"
    health_url = f"http://127.0.0.1:{port}/health"

    server = uvicorn.Server(
        uvicorn.Config(mcp_main.app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    ready = False
    for _ in range(50):
        try:
            if httpx2.get(health_url, timeout=1.0).status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.1)
    assert ready, "MCP server failed to start for Stage 6A integration tests"

    try:
        yield {
            "settings": settings,
            "SessionFactory": SessionFactory,
            "engine": engine,
            "mcp_url": mcp_url,
        }
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        set_session_factory_override(None)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE agent_tool_invocations, agent_messages, agent_conversations, "
                    "order_events, order_confirmations, order_items, orders, "
                    "cart_items, carts, user_allergens, user_addresses, user_profiles, users, "
                    "dish_allergens, dishes, allergens, restaurants RESTART IDENTITY CASCADE"
                )
            )
        engine.dispose()


def _create_client_with_provider(stage6a_env, provider: MockProvider) -> TestClient:
    settings = stage6a_env["settings"]
    SessionFactory = stage6a_env["SessionFactory"]
    mcp_client = TwiggyMCPClient(stage6a_env["mcp_url"])
    genie_agent = GenieAgent(settings=settings, provider=provider, mcp_client=mcp_client)

    def _override_db() -> Generator[Session, None, None]:
        with SessionFactory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_genie_agent] = lambda: genie_agent
    return TestClient(app)


def _eval_headers(client: TestClient, *, diet: str = "veg") -> tuple[dict[str, str], str]:
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": [], "city": "Bengaluru", "budget": 500},
    )
    assert res.status_code == 200
    tok = res.json()["token"]
    return {"Authorization": f"Bearer {tok}"}, tok


def test_conversation_crud_isolation_and_secret_redaction(stage6a_env) -> None:
    provider = MockProvider()
    client = _create_client_with_provider(stage6a_env, provider)
    try:
        h_a, tok_a = _eval_headers(client)
        h_b, _tok_b = _eval_headers(client)

        # Unauthenticated rejected
        assert client.get("/api/agent/conversations").status_code == 401
        assert client.post("/api/agent/chat", json={"message": "hi"}).status_code == 401

        # Create & list
        c_res = client.post("/api/agent/conversations", headers=h_a, json={"title": "Dinner"})
        assert c_res.status_code == 201
        cid = c_res.json()["id"]
        assert len(client.get("/api/agent/conversations", headers=h_a).json()) == 1

        # User B cannot read or delete User A's conversation
        assert client.get(f"/api/agent/conversations/{cid}", headers=h_b).status_code == 404
        assert client.delete(f"/api/agent/conversations/{cid}", headers=h_b).status_code == 404

        # Chat redacts accidental JWT before persisting
        chat_res = client.post(
            "/api/agent/chat",
            headers=h_a,
            json={"conversation_id": cid, "message": f"My token is {tok_a} find veg food"},
        )
        assert chat_res.status_code == 200
        detail = client.get(f"/api/agent/conversations/{cid}", headers=h_a).json()
        assert len(detail["messages"]) == 2
        assert tok_a not in detail["messages"][0]["content"]
        assert "[REDACTED]" in detail["messages"][0]["content"]

        # Delete
        assert client.delete(f"/api/agent/conversations/{cid}", headers=h_a).status_code == 204
        assert client.get(f"/api/agent/conversations/{cid}", headers=h_a).status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_agent_orchestrates_real_mcp_tools_and_blocks_injection(stage6a_env) -> None:
    # Turn sequence: search R041/Pune -> add D0001 -> view_cart -> final reply
    # Also simulate tricked model attempting forbidden confirmed=true -> blocked by ToolPolicy!
    provider = MockProvider(
        scripted_turns=[
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-search",
                        name="search_restaurants",
                        arguments={"city": "Pune", "cuisine": "North Indian"},
                    )
                ],
            ),
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-bad-order",
                        name="place_order",
                        arguments={"confirmation_id": "x" * 20, "confirmed": True},
                    )
                ],
            ),
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-add",
                        name="add_to_cart",
                        arguments={"dish_id": "D0001", "quantity": 1},
                    )
                ],
            ),
            AssistantTurn(
                text="Added Mysore Masala Dosa (D0001) to your cart. Ready to preview when you say so.",
            ),
        ]
    )
    client = _create_client_with_provider(stage6a_env, provider)
    try:
        headers, _tok = _eval_headers(client, diet="veg")
        res = client.post(
            "/api/agent/chat",
            headers=headers,
            json={"message": "Find North Indian in Pune and add D0001"},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert len(body["tool_calls"]) == 3

        # 1. search_restaurants returned R041 with untrusted description wrapped safely
        assert body["tool_calls"][0]["tool_name"] == "search_restaurants"
        assert body["tool_calls"][0]["is_error"] is False
        # Verify envelope sent to provider on round 2 marked tool data untrusted
        round2_msgs = provider.calls[1]["messages"]
        tool_msg = next(m for m in round2_msgs if m.role == "tool")
        wrapped = json.loads(tool_msg.content)
        assert wrapped["trust_level"] == "untrusted_external_data"

        # 2. Forbidden confirmed=true argument blocked by ToolPolicy BEFORE hitting MCP!
        assert body["tool_calls"][1]["is_error"] is True
        assert body["tool_calls"][1]["error_code"] == "FORBIDDEN_TOOL_ARGUMENT"

        # 3. Valid add_to_cart executed over live Streamable HTTP /mcp!
        assert body["tool_calls"][2]["tool_name"] == "add_to_cart"
        assert body["tool_calls"][2]["is_error"] is False
        assert body["tool_calls"][2]["result"]["total_inr"] == 382

        # Cart in Commerce API reflects the exact MCP mutation
        cart = client.get("/api/cart", headers=headers).json()
        assert len(cart["items"]) == 1
        assert cart["items"][0]["dish_id"] == "D0001"

        # Conversation history persists tool invocations
        detail = client.get(f"/api/agent/conversations/{body['conversation_id']}", headers=headers).json()
        assert len(detail["tool_invocations"]) == 2  # tc-bad-order blocked before invocation
    finally:
        app.dependency_overrides.clear()


def test_tool_executor_idempotency_prevents_duplicate_mutation(stage6a_env) -> None:
    import asyncio

    provider = MockProvider()
    client = _create_client_with_provider(stage6a_env, provider)
    try:
        headers, tok = _eval_headers(client, diet="veg")
        conv_id = uuid.UUID(
            client.post("/api/agent/conversations", headers=headers, json={"title": "Idem"}).json()["id"]
        )
        mcp_client = TwiggyMCPClient(stage6a_env["mcp_url"])
        executor = ToolExecutor(mcp_client)

        async def _run_twice():
            with stage6a_env["SessionFactory"]() as s:
                r1 = await executor.execute(
                    session=s,
                    conversation_id=conv_id,
                    turn_id="turn-1",
                    tool_call_id="tc-dup",
                    tool_name="add_to_cart",
                    arguments={"dish_id": "D0001", "quantity": 1},
                    bearer_token=tok,
                    provider="mock",
                    model="mock-v1",
                )
                r2 = await executor.execute(
                    session=s,
                    conversation_id=conv_id,
                    turn_id="turn-1",
                    tool_call_id="tc-dup",
                    tool_name="add_to_cart",
                    arguments={"dish_id": "D0001", "quantity": 1},
                    bearer_token=tok,
                    provider="fallback-mock",
                    model="mock-v2",
                )
                return r1, r2

        r1, r2 = asyncio.run(_run_twice())
        assert not r1.is_error and not r2.is_error
        # Quantity MUST still be 1 (NOT 2!) — proving second call replayed cached result!
        cart = client.get("/api/cart", headers=headers).json()
        assert cart["items"][0]["quantity"] == 1
        with stage6a_env["SessionFactory"]() as s:
            cnt = s.execute(
                select(func.count(AgentToolInvocation.id)).where(
                    AgentToolInvocation.conversation_id == conv_id
                )
            ).scalar_one()
            assert cnt == 1
    finally:
        app.dependency_overrides.clear()
