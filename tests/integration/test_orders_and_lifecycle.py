"""Integration & concurrency tests for preview, confirmation protocol, placement, and lifecycle."""

from __future__ import annotations

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app
from app.models import Dish, Order, OrderConfirmation, Restaurant
from app.services.dataset_importer import import_from_directory
from app.services.order_service import OrderError, OrderService


@pytest.fixture()
def order_client(clean_db_session: Session) -> Generator[TestClient, None, None]:
    import_from_directory(clean_db_session, get_settings().raw_dataset_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield clean_db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _setup_user_with_address(
    client: TestClient, *, diet: str = "veg", budget: int = 1000
) -> tuple[dict[str, str], dict]:
    tok = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": [], "city": "Bengaluru", "budget": budget},
    ).json()["token"]
    headers = {"Authorization": f"Bearer {tok}"}
    addr = client.post(
        "/api/users/me/addresses",
        headers=headers,
        json={
            "label": "Home",
            "recipient_name": "Test User",
            "phone_number": "9876543210",
            "address_line": "100 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560001",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    ).json()
    return headers, addr


@pytest.mark.postgres
def test_preview_place_snapshots_and_single_use_confirmation(
    order_client: TestClient, clean_db_session: Session
) -> None:
    headers, _addr = _setup_user_with_address(order_client, diet="veg")
    order_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})

    preview_res = order_client.post("/api/orders/preview", headers=headers, json={})
    assert preview_res.status_code == 200, preview_res.text
    preview = preview_res.json()
    cid = preview["confirmation_id"]
    assert len(cid) >= 32
    assert preview["subtotal_inr"] == 343
    assert preview["delivery_fee_inr"] == 39
    assert preview["total_inr"] == 382
    assert preview["eta"]["method"] == "haversine_estimate"

    # Preview MUST NOT place an order or empty cart
    assert order_client.get("/api/orders", headers=headers).json() == []
    assert len(order_client.get("/api/cart", headers=headers).json()["items"]) == 1

    # Simple {"confirmed": true} MUST be rejected
    assert (
        order_client.post("/api/orders/place", headers=headers, json={"confirmed": True}).status_code
        == 422
    )

    # Valid placement
    placed_res = order_client.post("/api/orders/place", headers=headers, json={"confirmation_id": cid})
    assert placed_res.status_code == 201, placed_res.text
    order = placed_res.json()
    assert order["status"] == "PLACED"
    assert order["order_number"].startswith("TWG-")
    assert order["total_inr"] == 382

    # Cart is now checked out -> new active cart is empty
    assert order_client.get("/api/cart", headers=headers).json()["items"] == []

    # Reusing same confirmation MUST fail
    assert (
        order_client.post("/api/orders/place", headers=headers, json={"confirmation_id": cid}).status_code
        == 409
    )

    # Mutate catalog dish name & price -> historical snapshot remains immutable!
    dish = clean_db_session.execute(select(Dish).where(Dish.dish_code == "D0001")).scalar_one()
    dish.name = "Renamed Dosa"
    dish.price_inr = 999
    clean_db_session.flush()

    fetched = order_client.get(f"/api/orders/{order['order_number']}", headers=headers).json()
    assert fetched["items"][0]["dish_name"] == "Mysore Masala Dosa"
    assert fetched["items"][0]["unit_price_inr"] == 343


@pytest.mark.postgres
def test_confirmation_invalidation_expiry_and_cross_user_rejection(
    order_client: TestClient, clean_db_session: Session
) -> None:
    headers_a, addr_a = _setup_user_with_address(order_client, diet="veg")
    headers_b, _addr_b = _setup_user_with_address(order_client, diet="veg")

    # 1. Cross-user confirmation rejected
    added = order_client.post("/api/cart/items", headers=headers_a, json={"dish_id": "D0001", "quantity": 1}).json()
    item_id = added["items"][0]["id"]
    cid = order_client.post("/api/orders/preview", headers=headers_a, json={}).json()["confirmation_id"]
    assert (
        order_client.post("/api/orders/place", headers=headers_b, json={"confirmation_id": cid}).status_code
        == 404
    )

    # 2. Invalid/unknown confirmation rejected
    assert (
        order_client.post(
            "/api/orders/place", headers=headers_a, json={"confirmation_id": "x" * 32}
        ).status_code
        == 404
    )

    # 3. Quantity changed after preview invalidates confirmation
    order_client.patch(f"/api/cart/items/{item_id}", headers=headers_a, json={"quantity": 2})
    assert (
        order_client.post("/api/orders/place", headers=headers_a, json={"confirmation_id": cid}).status_code
        == 409
    )

    # 4. Price changed after preview invalidates confirmation
    cid2 = order_client.post("/api/orders/preview", headers=headers_a, json={}).json()["confirmation_id"]
    dish = clean_db_session.execute(select(Dish).where(Dish.dish_code == "D0001")).scalar_one()
    orig_price = dish.price_inr
    dish.price_inr = orig_price + 20
    clean_db_session.flush()
    assert (
        order_client.post("/api/orders/place", headers=headers_a, json={"confirmation_id": cid2}).status_code
        == 409
    )
    dish.price_inr = orig_price
    clean_db_session.flush()

    # 5. Address edited after preview invalidates confirmation
    cid3 = order_client.post("/api/orders/preview", headers=headers_a, json={}).json()["confirmation_id"]
    order_client.put(
        f"/api/users/me/addresses/{addr_a['id']}",
        headers=headers_a,
        json={
            "label": "Home",
            "recipient_name": "Test User",
            "phone_number": "9876543210",
            "address_line": "221B Different Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560001",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    )
    assert (
        order_client.post("/api/orders/place", headers=headers_a, json={"confirmation_id": cid3}).status_code
        == 409
    )

    # 6. Expired confirmation rejected
    cid4 = order_client.post("/api/orders/preview", headers=headers_a, json={}).json()["confirmation_id"]
    conf = clean_db_session.execute(
        select(OrderConfirmation).where(OrderConfirmation.confirmation_id == cid4)
    ).scalar_one()
    conf.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    clean_db_session.flush()
    assert (
        order_client.post("/api/orders/place", headers=headers_a, json={"confirmation_id": cid4}).status_code
        == 409
    )


@pytest.mark.postgres
def test_high_value_order_requires_additional_confirmation(order_client: TestClient) -> None:
    headers, _addr = _setup_user_with_address(order_client, diet="veg", budget=500)
    order_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 6})
    preview = order_client.post("/api/orders/preview", headers=headers, json={}).json()
    assert preview["total_inr"] == 2058
    assert preview["requires_high_value_confirmation"] is True
    cid = preview["confirmation_id"]

    # Blocked without explicit high_value_confirmed=true (confirmation NOT consumed!)
    blocked = order_client.post("/api/orders/place", headers=headers, json={"confirmation_id": cid})
    assert blocked.status_code == 409
    assert "2,000" in blocked.json()["error"]["message"] or "2000" in blocked.json()["error"]["message"]

    # Succeeds once explicitly confirmed
    ok = order_client.post(
        "/api/orders/place",
        headers=headers,
        json={"confirmation_id": cid, "high_value_confirmed": True},
    )
    assert ok.status_code == 201


@pytest.mark.postgres
def test_order_lifecycle_simulator_cancellation_and_closed_guard(
    order_client: TestClient, clean_db_session: Session
) -> None:
    headers_a, _addr_a = _setup_user_with_address(order_client, diet="veg")
    headers_b, _addr_b = _setup_user_with_address(order_client, diet="veg")

    order_client.post("/api/cart/items", headers=headers_a, json={"dish_id": "D0001", "quantity": 1})
    cid = order_client.post("/api/orders/preview", headers=headers_a, json={}).json()["confirmation_id"]
    order_num = order_client.post(
        "/api/orders/place", headers=headers_a, json={"confirmation_id": cid}
    ).json()["order_number"]

    # Cross-user order access blocked
    assert order_client.get(f"/api/orders/{order_num}", headers=headers_b).status_code == 404
    assert order_client.get(f"/api/orders/{order_num}/track", headers=headers_b).status_code == 404
    assert order_client.post(f"/api/orders/{order_num}/cancel", headers=headers_b).status_code == 404
    assert order_client.post(f"/api/orders/{order_num}/advance", headers=headers_b).status_code == 404

    # Closed restaurant cannot accept order
    rest = clean_db_session.execute(select(Restaurant).where(Restaurant.restaurant_code == "R001")).scalar_one()
    rest.is_open = False
    clean_db_session.flush()
    assert order_client.post(f"/api/orders/{order_num}/advance", headers=headers_a).status_code == 409
    rest.is_open = True
    clean_db_session.flush()

    # Full valid progression: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    for expected in ("ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"):
        adv = order_client.post(f"/api/orders/{order_num}/advance", headers=headers_a)
        assert adv.status_code == 200
        assert adv.json()["status"] == expected
        if expected == "PREPARING":
            # Cannot cancel once preparing
            assert order_client.post(f"/api/orders/{order_num}/cancel", headers=headers_a).status_code == 409

    # Delivered order cannot advance further or cancel
    assert order_client.post(f"/api/orders/{order_num}/advance", headers=headers_a).status_code == 409
    assert order_client.post(f"/api/orders/{order_num}/cancel", headers=headers_a).status_code == 409

    track = order_client.get(f"/api/orders/{order_num}/track", headers=headers_a).json()
    statuses = [ev["new_status"] for ev in track["events"]]
    assert statuses == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

    # Second order cancelled from PLACED
    order_client.post("/api/cart/items", headers=headers_a, json={"dish_id": "D0001", "quantity": 1})
    cid2 = order_client.post("/api/orders/preview", headers=headers_a, json={}).json()["confirmation_id"]
    order_num2 = order_client.post(
        "/api/orders/place", headers=headers_a, json={"confirmation_id": cid2}
    ).json()["order_number"]
    cancelled = order_client.post(
        f"/api/orders/{order_num2}/cancel", headers=headers_a, json={"reason": "Changed mind"}
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert order_client.post(f"/api/orders/{order_num2}/advance", headers=headers_a).status_code == 409


@pytest.mark.postgres
def test_concurrent_order_placement_prevents_double_order(pg_engine: Engine) -> None:
    """Two simultaneous PostgreSQL sessions racing with one confirmation_id create EXACTLY 1 order."""
    settings = get_settings()
    SessionFactory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)

    # Seed committed rows on isolated twiggy_genie_test DB (cleaned up in finally)
    with SessionFactory() as setup_session:
        import_from_directory(setup_session, settings.raw_dataset_dir)
        setup_session.commit()

    def _override() -> Generator[Session, None, None]:
        with SessionFactory() as s:
            yield s

    app.dependency_overrides[get_db] = _override
    try:
        client = TestClient(app)
        headers, _addr = _setup_user_with_address(client, diet="veg")
        client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
        preview = client.post("/api/orders/preview", headers=headers, json={}).json()
        cid = preview["confirmation_id"]
        user_id_str = client.get("/api/auth/me", headers=headers).json()["id"]
    finally:
        app.dependency_overrides.clear()

    import uuid

    user_uuid = uuid.UUID(user_id_str)

    def _attempt_place(_idx: int) -> str:
        with SessionFactory() as s:
            svc = OrderService(s, settings)
            try:
                order = svc.place_order(user_uuid, confirmation_id=cid, high_value_confirmed=False)
                return f"CREATED:{order.order_number}"
            except OrderError as exc:
                return f"ERROR:{exc.code}"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(_attempt_place, [1, 2]))

        created = [r for r in results if r.startswith("CREATED:")]
        errors = [r for r in results if r.startswith("ERROR:")]
        assert len(created) == 1, f"Expected exactly 1 order, got {results}"
        assert len(errors) == 1, f"Expected exactly 1 rejection, got {results}"
        assert errors[0] in ("ERROR:CONFIRMATION_ALREADY_USED", "ERROR:CONFIRMATION_INVALIDATED")

        with SessionFactory() as verify_s:
            order_count = verify_s.execute(
                select(func.count(Order.id)).where(Order.user_id == user_uuid)
            ).scalar_one()
            assert order_count == 1
    finally:
        # Clean isolated test database completely
        with pg_engine.begin() as conn:
            from sqlalchemy import text

            conn.execute(
                text(
                    "TRUNCATE TABLE order_events, order_confirmations, order_items, orders, "
                    "cart_items, carts, user_allergens, user_addresses, user_profiles, users, "
                    "dish_allergens, dishes, allergens, restaurants RESTART IDENTITY CASCADE"
                )
            )
