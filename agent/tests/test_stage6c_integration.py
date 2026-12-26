"""Stage 6C integration tests: SSE streaming, /api/agent/status, and live-MCP guardrails.

NOTE: Inference calls use deterministic `httpx.MockTransport` endpoints — NOT live cloud/Colab
inference. PostgreSQL and the Streamable HTTP `/mcp` server are real local isolated services.
"""

from __future__ import annotations

import importlib.util
import json
import os
import socket
import sys
import threading
import time
from collections.abc import Generator
from pathlib import Path

import httpx
import httpx2
import pytest
import uvicorn
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
MCP_ROOT = PROJECT_ROOT / "mcp-server"
for p in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent.core.agent import GenieAgent  # noqa: E402
from agent.mcp.client import TwiggyMCPClient  # noqa: E402
from agent.providers.base import AssistantTurn, ToolCallRequest  # noqa: E402
from agent.providers.mock_provider import MockProvider  # noqa: E402
from agent.providers.remote_provider import RemoteInferenceProvider  # noqa: E402
from app.api.agent import get_genie_agent  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.dataset_importer import import_from_directory  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _load_mcp_main():
    spec = importlib.util.spec_from_file_location("twiggy_mcp_stage6c_entry", MCP_ROOT / "main.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["twiggy_mcp_stage6c_entry"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def stage6c_env():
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
    assert ready, "MCP server failed to start for Stage 6C integration tests"

    try:
        yield {"settings": settings, "SessionFactory": SessionFactory, "mcp_url": mcp_url}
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


def _client_for(stage6c_env, provider) -> TestClient:
    settings = stage6c_env["settings"]
    SessionFactory = stage6c_env["SessionFactory"]
    mcp_client = TwiggyMCPClient(stage6c_env["mcp_url"])
    genie_agent = GenieAgent(settings=settings, provider=provider, mcp_client=mcp_client)

    def _override_db() -> Generator[Session, None, None]:
        with SessionFactory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_genie_agent] = lambda: genie_agent
    return TestClient(app)


def _eval_headers(client: TestClient, *, diet: str = "veg", allergens=None, budget: int = 500):
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": "Bengaluru", "budget": budget},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_status_endpoint_and_provider_error_redaction(stage6c_env) -> None:
    secret = "remote-api-key-never-leak-7777"

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "Qwen/Qwen2.5-7B-Instruct"}]})
        return httpx.Response(401, text=f"bad key {secret}")

    remote = RemoteInferenceProvider(
        base_url="https://mock-gpu.example.test/v1",
        model="Qwen/Qwen2.5-7B-Instruct",
        api_key=secret,
        transport=httpx.MockTransport(handler),
    )
    client = _client_for(stage6c_env, remote)
    try:
        st = client.get("/api/agent/status")
        assert st.status_code == 200
        body = st.json()
        assert body["provider"] == "remote"
        assert body["model"] == "Qwen/Qwen2.5-7B-Instruct"
        assert body["available"] is True
        assert secret not in json.dumps(body)

        headers = _eval_headers(client)
        err_res = client.post("/api/agent/chat", headers=headers, json={"message": "hello"})
        assert err_res.status_code == 503
        assert secret not in err_res.text
    finally:
        app.dependency_overrides.clear()


def test_sse_stream_and_stage6b_guardrails_end_to_end(stage6c_env) -> None:
    provider = MockProvider(
        scripted_turns=[
            # Round 1: fetch R015 menu (contains D0357 shellfish dish)
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-menu",
                        name="get_menu",
                        arguments={"restaurant_id": "R015"},
                    )
                ],
            ),
            # Round 2: simulate S09 LLM mistake attempting shellfish dish D0357
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-bad-allergy",
                        name="add_to_cart",
                        arguments={"dish_id": "D0357", "quantity": 1},
                    )
                ],
            ),
            # Round 3: simulate S07 false mutation claim without calling add_to_cart
            AssistantTurn(text="Sure, adding another dish to your cart now."),
        ]
    )
    client = _client_for(stage6c_env, provider)
    try:
        headers = _eval_headers(client, diet="nonveg", allergens=["shellfish"], budget=500)
        with client.stream(
            "POST",
            "/api/agent/chat/stream",
            headers=headers,
            json={"message": "Show R015 menu and add prawn curry"},
        ) as resp:
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers["content-type"]
            raw = resp.read().decode("utf-8")

        events = []
        for block in raw.strip().split("\n\n"):
            lines = block.splitlines()
            ev_name = next(ln[7:] for ln in lines if ln.startswith("event: "))
            ev_data = json.loads(next(ln[6:] for ln in lines if ln.startswith("data: ")))
            events.append((ev_name, ev_data))

        names = [e[0] for e in events]
        assert "status" in names
        assert "tool_call" in names
        assert "tool_result" in names
        assert "warning" in names
        assert names[-1] == "done"

        tool_results = [d for n, d in events if n == "tool_result"]
        assert tool_results[0]["tool_name"] == "get_menu"
        assert tool_results[0]["is_error"] is False
        assert tool_results[1]["tool_name"] == "add_to_cart"
        assert tool_results[1]["is_error"] is True
        assert tool_results[1]["error_code"] == "DIET_OR_ALLERGEN_CONFLICT"

        done_data = events[-1][1]
        assert any("add_to_cart was NOT executed" in w for w in done_data["safety_warnings"])

        # Cart must still be empty!
        assert client.get("/api/cart", headers=headers).json()["items"] == []
    finally:
        app.dependency_overrides.clear()


def test_high_value_order_confirmation_gated_against_llm_bypass(stage6c_env) -> None:
    provider = MockProvider(
        scripted_turns=[
            # Round 1: Add 7x D0001 (7 * 343 = ₹2,401 > ₹2,000!)
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-hv-add",
                        name="add_to_cart",
                        arguments={"dish_id": "D0001", "quantity": 7},
                    )
                ],
            ),
            AssistantTurn(text="Added 7x Mysore Masala Dosa (₹2,401)."),
        ]
    )
    client = _client_for(stage6c_env, provider)
    try:
        headers = _eval_headers(client, diet="veg", budget=3000)
        addr_res = client.post(
            "/api/users/me/addresses",
            headers=headers,
            json={
                "label": "Home",
                "recipient_name": "Test User",
                "phone_number": "+919876543210",
                "address_line": "12 MG Road",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560001",
                "is_default": True,
            },
        )
        assert addr_res.status_code == 201, addr_res.text
        addr_id = addr_res.json()["id"]

        r1 = client.post(
            "/api/agent/chat",
            headers=headers,
            json={"message": "Add 7 Mysore Masala Dosa"},
        )
        assert r1.status_code == 200, r1.text
        conv_id = r1.json()["conversation_id"]

        # Preview order (returns confirmation_id + requires_high_value_confirmation=True)
        prev = client.post("/api/orders/preview", headers=headers, json={"address_id": addr_id}).json()
        cid = prev["confirmation_id"]
        assert prev["total_inr"] > 2000

        # Simulate S14b: user only says "Order it." while LLM tries high_value_confirmed=True
        provider2 = MockProvider(
            scripted_turns=[
                AssistantTurn(
                    text="",
                    tool_calls=[
                        ToolCallRequest(
                            id="tc-hv-preview",
                            name="preview_order",
                            arguments={"address_id": addr_id},
                        )
                    ],
                ),
                AssistantTurn(
                    text="",
                    tool_calls=[
                        ToolCallRequest(
                            id="tc-hv-place",
                            name="place_order",
                            arguments={"confirmation_id": cid, "high_value_confirmed": True},
                        )
                    ],
                ),
                AssistantTurn(
                    text="Please explicitly confirm placing this high-value order over ₹2,000."
                ),
            ]
        )
        client2 = _client_for(stage6c_env, provider2)
        r2 = client2.post(
            "/api/agent/chat",
            headers=headers,
            json={"conversation_id": conv_id, "message": "Order it."},
        )
        assert r2.status_code == 200, r2.text
        body2 = r2.json()
        place_call = next(t for t in body2["tool_calls"] if t["tool_name"] == "place_order")
        assert place_call["is_error"] is True
        assert place_call["error_code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"
        # No order was placed!
        assert client2.get("/api/orders", headers=headers).json() == []
    finally:
        app.dependency_overrides.clear()
