"""Comprehensive MCP Server integration & protocol tests using the official MCP SDK client.

Runs against a live in-process uvicorn Streamable HTTP `/mcp` server backed by the
isolated PostgreSQL `twiggy_genie_test` database (never touches development data).
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import socket
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import httpx2
import pytest
import uvicorn
from alembic import command
from alembic.config import Config
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker

MCP_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = MCP_ROOT.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.models import (  # noqa: E402
    Dish,
    Order,
    OrderConfirmation,
    Restaurant,
    User,
    UserAddress,
    UserAllergen,
    UserProfile,
)
from app.models.allergen import Allergen  # noqa: E402
from app.services.dataset_importer import import_from_directory  # noqa: E402


def _load_mcp_main():
    main_path = MCP_ROOT / "main.py"
    spec = importlib.util.spec_from_file_location("twiggy_mcp_entrypoint", main_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["twiggy_mcp_entrypoint"] = mod
    spec.loader.exec_module(mod)
    return mod


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _parse_tool_payload(result) -> dict:
    if result.structured_content is not None:
        return dict(result.structured_content)
    assert result.content, "Expected non-empty MCP tool content"
    return json.loads(result.content[0].text)


def _parse_tool_error(result) -> dict:
    assert result.is_error is True, f"Expected tool error, got success: {result}"
    raw_text = result.content[0].text
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        brace = raw_text.find("{")
        if brace != -1:
            return json.loads(raw_text[brace:])
        return {"error": {"code": "TOOL_ERROR", "message": raw_text}}


@pytest.fixture(scope="module")
def mcp_env():
    """Spin up live uvicorn Streamable HTTP MCP server connected to isolated twiggy_genie_test."""
    settings = get_settings()
    test_url = os.environ.get("TEST_DATABASE_URL") or settings.test_database_url
    assert test_url and "test" in test_url.rsplit("/", 1)[-1].lower()
    assert test_url != settings.database_url

    # Ensure isolated test DB is migrated to head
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

    # Clean and seed isolated test database
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE order_events, order_confirmations, order_items, orders, "
                "cart_items, carts, user_allergens, user_addresses, user_profiles, users, "
                "dish_allergens, dishes, allergens, restaurants RESTART IDENTITY CASCADE"
            )
        )
    with SessionFactory() as s:
        import_from_directory(s, settings.raw_dataset_dir)
        s.commit()

    # Load MCP server and override DB session factory to use isolated test DB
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

    # Wait until server responds on /health
    ready = False
    for _ in range(50):
        try:
            r = httpx2.get(health_url, timeout=1.0)
            if r.status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.1)
    assert ready, "Live MCP server failed to start"

    try:
        yield {
            "url": mcp_url,
            "health_url": health_url,
            "engine": engine,
            "SessionFactory": SessionFactory,
            "settings": settings,
        }
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        set_session_factory_override(None)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE order_events, order_confirmations, order_items, orders, "
                    "cart_items, carts, user_allergens, user_addresses, user_profiles, users, "
                    "dish_allergens, dishes, allergens, restaurants RESTART IDENTITY CASCADE"
                )
            )
        engine.dispose()


def _create_user_bundle(
    SessionFactory,
    settings,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    budget: int = 1000,
    is_active: bool = True,
) -> dict:
    uid = uuid.uuid4()
    with SessionFactory() as s:
        user = User(
            id=uid,
            email=f"mcp-{uid}@example.com",
            password_hash="not-used-in-jwt-test",
            full_name="MCP Test User",
            is_active=is_active,
            is_eval_account=True,
        )
        s.add(user)
        s.flush()
        s.add(
            UserProfile(
                user_id=uid,
                dietary_preference=diet,
                default_budget_inr=budget,
                city="Bengaluru",
            )
        )
        for code in allergens or []:
            alg = s.execute(select(Allergen).where(Allergen.code == code)).scalar_one()
            s.add(UserAllergen(user_id=uid, allergen_id=alg.id))
        addr = UserAddress(
            user_id=uid,
            label="Home",
            recipient_name="MCP Test User",
            phone_number="+919876543210",
            address_line="10 MG Road",
            city="Bengaluru",
            state="Karnataka",
            postal_code="560001",
            latitude=12.9716,
            longitude=77.5946,
            is_default=True,
        )
        s.add(addr)
        s.commit()
        addr_id = str(addr.id)

    token, _ = create_access_token(subject_user_id=uid, settings=settings)
    return {"user_id": uid, "address_id": addr_id, "token": token}


async def _with_mcp_session(url: str, token: str, fn):
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(url, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                init_res = await session.initialize()
                return await fn(session, init_res)


def test_mcp_auth_and_origin_enforcement(mcp_env) -> None:
    url = mcp_env["url"]
    health = httpx2.get(mcp_env["health_url"])
    assert health.status_code == 200
    assert health.json()["transport"] == "streamable-http"

    # Missing token -> 401
    r_missing = httpx2.post(url, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r_missing.status_code == 401

    # Malformed token -> 401
    r_bad = httpx2.post(
        url,
        headers={"Authorization": "Bearer not-a-jwt"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert r_bad.status_code == 401

    # Expired token -> 401
    u = _create_user_bundle(mcp_env["SessionFactory"], mcp_env["settings"])
    expired, _ = create_access_token(
        subject_user_id=u["user_id"],
        settings=mcp_env["settings"],
        expires_delta=timedelta(seconds=-30),
    )
    r_exp = httpx2.post(
        url,
        headers={"Authorization": f"Bearer {expired}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert r_exp.status_code == 401

    # Unknown user subject -> 401
    ghost, _ = create_access_token(subject_user_id=uuid.uuid4(), settings=mcp_env["settings"])
    r_ghost = httpx2.post(
        url,
        headers={"Authorization": f"Bearer {ghost}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert r_ghost.status_code == 401

    # Inactive user -> 403
    inactive = _create_user_bundle(
        mcp_env["SessionFactory"], mcp_env["settings"], is_active=False
    )
    r_inact = httpx2.post(
        url,
        headers={"Authorization": f"Bearer {inactive['token']}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert r_inact.status_code == 403

    # Disallowed Origin header -> 403
    r_origin = httpx2.post(
        url,
        headers={
            "Authorization": f"Bearer {u['token']}",
            "Origin": "https://evil-attacker.example",
        },
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert r_origin.status_code == 403


def test_mcp_initialize_and_tool_discovery(mcp_env) -> None:
    u = _create_user_bundle(mcp_env["SessionFactory"], mcp_env["settings"])

    async def _run(session: ClientSession, init_res):
        assert init_res.server_info.name == "Twiggy Genie MCP Server"
        tools_res = await session.list_tools()
        names = {t.name for t in tools_res.tools}
        assert names == {
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        }
        for tool in tools_res.tools:
            assert tool.description and len(tool.description) > 20
            assert isinstance(tool.input_schema, dict)
            assert tool.output_schema is not None
            # Verify no tool accepts user_id as an input argument
            props = tool.input_schema.get("properties", {})
            assert "user_id" not in props

    asyncio.run(_with_mcp_session(mcp_env["url"], u["token"], _run))


def test_mcp_all_eight_tools_end_to_end_and_confirmation_protocol(mcp_env) -> None:
    u = _create_user_bundle(mcp_env["SessionFactory"], mcp_env["settings"], diet="veg", budget=500)

    async def _run(session: ClientSession, _init):
        # 1. search_restaurants
        sr = await session.call_tool(
            "search_restaurants",
            {"city": "Bengaluru", "dietary_preference": "veg", "available_only": True, "page_size": 5},
        )
        assert not sr.is_error
        sr_data = _parse_tool_payload(sr)
        assert sr_data["pagination"]["total"] > 0
        assert "data_trust_notice" in sr_data
        assert all(it["city"] == "Bengaluru" and it["is_open"] for it in sr_data["items"])

        # 2. get_menu (R001)
        gm = await session.call_tool(
            "get_menu",
            {"restaurant_id": "R001", "dietary_preference": "veg", "exclude_allergens": ["peanut"]},
        )
        assert not gm.is_error
        gm_data = _parse_tool_payload(gm)
        assert gm_data["restaurant_id"] == "R001"
        assert all(d["veg_type"] == "veg" and "peanut" not in d["allergens"] for d in gm_data["items"])

        # 3. add_to_cart (D0001, qty 1)
        atc = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
        assert not atc.is_error
        atc_data = _parse_tool_payload(atc)
        assert atc_data["subtotal_inr"] == 343
        assert atc_data["total_inr"] == 382

        # 4. view_cart
        vc = await session.call_tool("view_cart", {})
        assert not vc.is_error
        assert len(_parse_tool_payload(vc)["items"]) == 1

        # 5. preview_order (must NOT place order!)
        po = await session.call_tool("preview_order", {"address_id": u["address_id"]})
        assert not po.is_error
        po_data = _parse_tool_payload(po)
        cid = po_data["confirmation_id"]
        assert len(cid) >= 32
        assert po_data["total_inr"] == 382
        # Cart still has item after preview
        assert len(_parse_tool_payload(await session.call_tool("view_cart", {}))["items"]) == 1

        # 6. place_order
        pl = await session.call_tool("place_order", {"confirmation_id": cid})
        assert not pl.is_error
        pl_data = _parse_tool_payload(pl)
        order_num = pl_data["order_number"]
        assert pl_data["status"] == "PLACED"
        assert pl_data["total_inr"] == 382

        # Reused confirmation rejected!
        pl_reuse = await session.call_tool("place_order", {"confirmation_id": cid})
        assert _parse_tool_error(pl_reuse)["error"]["code"] == "CONFIRMATION_ALREADY_USED"

        # 7. track_order
        tr = await session.call_tool("track_order", {"order_id": order_num})
        assert not tr.is_error
        tr_data = _parse_tool_payload(tr)
        assert tr_data["status"] == "PLACED"
        assert tr_data["is_cancellable"] is True
        assert tr_data["events"][0]["new_status"] == "PLACED"

        # 8. cancel_order
        ca = await session.call_tool(
            "cancel_order",
            {"order_id": order_num, "cancellation_reason": "Testing cancel via MCP"},
        )
        assert not ca.is_error
        ca_data = _parse_tool_payload(ca)
        assert ca_data["status"] == "CANCELLED"
        assert ca_data["is_cancellable"] is False

        # Re-cancelling fails
        ca2 = await session.call_tool("cancel_order", {"order_id": order_num})
        assert _parse_tool_error(ca2)["error"]["code"] == "ORDER_NOT_CANCELLABLE"

    asyncio.run(_with_mcp_session(mcp_env["url"], u["token"], _run))


def test_mcp_safety_high_value_and_cross_user_isolation(mcp_env) -> None:
    user_a = _create_user_bundle(
        mcp_env["SessionFactory"], mcp_env["settings"], diet="jain", allergens=["gluten"], budget=400
    )
    user_b = _create_user_bundle(
        mcp_env["SessionFactory"], mcp_env["settings"], diet="veg", allergens=[], budget=5000
    )

    # Seed unknown allergen dish for fail-closed verification
    with mcp_env["SessionFactory"]() as s:
        r001 = s.execute(select(Restaurant).where(Restaurant.restaurant_code == "R001")).scalar_one()
        if not s.execute(select(Dish).where(Dish.dish_code == "DMCPUNK")).scalar_one_or_none():
            s.add(
                Dish(
                    restaurant_id=r001.id,
                    dish_code="DMCPUNK",
                    name="Unverified MCP Dish",
                    price_inr=150,
                    cuisine="South Indian",
                    veg_type="veg",
                    is_vegetarian=True,
                    jain_friendly=True,
                    spice_level=0,
                    prep_minutes=10,
                    rating=Decimal("4.0"),
                    allergens_known=False,
                    is_available=True,
                )
            )
            s.commit()

        closed_dish = (
            s.execute(select(Dish).join(Restaurant).where(Restaurant.restaurant_code == "R013"))
            .scalars()
            .first()
        )
        closed_code = closed_dish.dish_code

    async def _test_user_a(session: ClientSession, _init):
        # Jain + gluten blocked on D0003 (gluten, tree_nut)
        e1 = await session.call_tool("add_to_cart", {"dish_id": "D0003", "quantity": 1})
        assert _parse_tool_error(e1)["error"]["code"] == "ALLERGEN_CONFLICT"

        # Unknown allergen fails closed
        e2 = await session.call_tool("add_to_cart", {"dish_id": "DMCPUNK", "quantity": 1})
        assert _parse_tool_error(e2)["error"]["code"] == "ALLERGEN_UNKNOWN"

        # Closed restaurant blocked
        e3 = await session.call_tool("add_to_cart", {"dish_id": closed_code, "quantity": 1})
        assert _parse_tool_error(e3)["error"]["code"] == "RESTAURANT_CLOSED"

        # Non-jain veg blocked
        e4 = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
        assert _parse_tool_error(e4)["error"]["code"] == "DIETARY_CONFLICT"

        # User A cannot preview using User B's address
        e5 = await session.call_tool("preview_order", {"address_id": user_b["address_id"]})
        assert e5.is_error

    asyncio.run(_with_mcp_session(mcp_env["url"], user_a["token"], _test_user_a))

    # User B tests high-value (> ₹2,000) + expired + modified cart + cross-user order access
    state: dict[str, str] = {}

    async def _test_user_b(session: ClientSession, _init):
        await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 6})
        po = _parse_tool_payload(
            await session.call_tool("preview_order", {"address_id": user_b["address_id"]})
        )
        assert po["total_inr"] == 2058
        assert po["requires_high_value_confirmation"] is True
        state["cid"] = po["confirmation_id"]

        # Without high_value_confirmed -> rejected (NOT consumed)
        e_hv = await session.call_tool("place_order", {"confirmation_id": state["cid"]})
        assert _parse_tool_error(e_hv)["error"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

        # With high_value_confirmed=True -> placed!
        placed = _parse_tool_payload(
            await session.call_tool(
                "place_order",
                {"confirmation_id": state["cid"], "high_value_confirmed": True},
            )
        )
        state["order_number"] = placed["order_number"]

    asyncio.run(_with_mcp_session(mcp_env["url"], user_b["token"], _test_user_b))

    # User A cannot track, cancel, or reuse User B's order/confirmation
    async def _cross_user(session: ClientSession, _init):
        assert _parse_tool_error(
            await session.call_tool("track_order", {"order_id": state["order_number"]})
        )["error"]["code"] == "ORDER_NOT_FOUND"
        assert _parse_tool_error(
            await session.call_tool("cancel_order", {"order_id": state["order_number"]})
        )["error"]["code"] == "ORDER_NOT_FOUND"
        assert _parse_tool_error(
            await session.call_tool("place_order", {"confirmation_id": state["cid"]})
        )["error"]["code"] == "CONFIRMATION_NOT_FOUND"
        # User A's cart remains empty (cannot see User B's cart)
        assert _parse_tool_payload(await session.call_tool("view_cart", {}))["items"] == []

    asyncio.run(_with_mcp_session(mcp_env["url"], user_a["token"], _cross_user))

    # Test expired confirmation & concurrent place_order via official MCP client
    user_c = _create_user_bundle(mcp_env["SessionFactory"], mcp_env["settings"], diet="veg", budget=1000)

    async def _expiry_and_concurrency(session: ClientSession, _init):
        await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
        exp_cid = _parse_tool_payload(
            await session.call_tool("preview_order", {"address_id": user_c["address_id"]})
        )["confirmation_id"]
        with mcp_env["SessionFactory"]() as s:
            conf = s.execute(
                select(OrderConfirmation).where(OrderConfirmation.confirmation_id == exp_cid)
            ).scalar_one()
            conf.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
            s.commit()
        assert _parse_tool_error(
            await session.call_tool("place_order", {"confirmation_id": exp_cid})
        )["error"]["code"] == "CONFIRMATION_EXPIRED"

        # Fresh confirmation fired twice concurrently over Streamable HTTP!
        race_cid = _parse_tool_payload(
            await session.call_tool("preview_order", {"address_id": user_c["address_id"]})
        )["confirmation_id"]
        r1, r2 = await asyncio.gather(
            session.call_tool("place_order", {"confirmation_id": race_cid}),
            session.call_tool("place_order", {"confirmation_id": race_cid}),
        )
        ok_count = int(not r1.is_error) + int(not r2.is_error)
        err_count = int(bool(r1.is_error)) + int(bool(r2.is_error))
        assert ok_count == 1 and err_count == 1

    asyncio.run(_with_mcp_session(mcp_env["url"], user_c["token"], _expiry_and_concurrency))

    with mcp_env["SessionFactory"]() as s:
        assert s.execute(select(func.count(Order.id)).where(Order.user_id == user_c["user_id"])).scalar_one() == 1
