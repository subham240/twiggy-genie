"""Integration tests for cart CRUD, dietary/allergen safety, budget, and cross-user isolation."""

from __future__ import annotations

from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app
from app.models import Dish, Restaurant
from app.services.dataset_importer import import_from_directory


@pytest.fixture()
def cart_client(clean_db_session: Session) -> Generator[TestClient, None, None]:
    import_from_directory(clean_db_session, get_settings().raw_dataset_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield clean_db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _eval_headers(
    client: TestClient, *, diet: str = "nonveg", allergens: list[str] | None = None, budget: int = 500
) -> dict[str, str]:
    res = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": "Bengaluru",
            "budget": budget,
        },
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.mark.postgres
def test_cart_crud_lifecycle_and_budget_warning(cart_client: TestClient) -> None:
    headers = _eval_headers(cart_client, diet="veg", allergens=[], budget=400)

    # Empty cart
    empty = cart_client.get("/api/cart", headers=headers)
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["subtotal_inr"] == 0
    assert empty.json()["delivery_fee_inr"] == 0

    # Add D0001 (R001, Mysore Masala Dosa, veg, price 343, no allergens)
    add1 = cart_client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert add1.status_code == 200, add1.text
    c1 = add1.json()
    assert len(c1["items"]) == 1
    assert c1["subtotal_inr"] == 343
    assert c1["delivery_fee_inr"] == 39  # < 499 threshold
    assert c1["total_inr"] == 382
    assert c1["budget"]["within_budget"] is True
    item_id = c1["items"][0]["id"]

    # Update quantity to 2 -> exceeds budget 400 (warning, NOT silently removed!), free delivery >= 499
    upd = cart_client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 2},
    )
    assert upd.status_code == 200
    c2 = upd.json()
    assert c2["items"][0]["quantity"] == 2
    assert c2["subtotal_inr"] == 686
    assert c2["delivery_fee_inr"] == 0
    assert c2["total_inr"] == 686
    assert c2["budget"]["within_budget"] is False
    assert c2["budget"]["budget_difference_inr"] == 286
    assert c2["budget"]["budget_warning"] is not None

    # Update to 6 -> exceeds ₹2,000 high-value threshold
    hv = cart_client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 6},
    )
    assert hv.status_code == 200
    assert hv.json()["total_inr"] == 2058
    assert hv.json()["budget"]["requires_high_value_confirmation"] is True

    # Remove item
    rem = cart_client.delete(f"/api/cart/items/{item_id}", headers=headers)
    assert rem.status_code == 200
    assert rem.json()["items"] == []

    # Re-add and clear cart
    cart_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    clr = cart_client.delete("/api/cart", headers=headers)
    assert clr.status_code == 200
    assert clr.json()["items"] == []


@pytest.mark.postgres
def test_cart_blocks_invalid_closed_unavailable_and_cross_restaurant(
    cart_client: TestClient, clean_db_session: Session
) -> None:
    headers = _eval_headers(cart_client, diet="nonveg")

    # Missing dish
    assert (
        cart_client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D9999", "quantity": 1}
        ).status_code
        == 404
    )

    # Invalid quantity
    assert (
        cart_client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 0}
        ).status_code
        == 422
    )
    assert (
        cart_client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 51}
        ).status_code
        == 422
    )

    # Closed restaurant R013
    closed_dish = clean_db_session.execute(
        select(Dish).join(Restaurant).where(Restaurant.restaurant_code == "R013")
    ).scalars().first()
    assert closed_dish is not None
    res_closed = cart_client.post(
        "/api/cart/items", headers=headers, json={"dish_id": closed_dish.dish_code, "quantity": 1}
    )
    assert res_closed.status_code == 409

    # Mark a dish unavailable
    d_unavail = clean_db_session.execute(select(Dish).where(Dish.dish_code == "D0002")).scalar_one()
    d_unavail.is_available = False
    clean_db_session.flush()
    assert (
        cart_client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0002", "quantity": 1}
        ).status_code
        == 409
    )

    # Single-restaurant cart enforcement
    assert (
        cart_client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1}
        ).status_code
        == 200
    )
    other_rest_dish = clean_db_session.execute(
        select(Dish).join(Restaurant).where(Restaurant.restaurant_code == "R002")
    ).scalars().first()
    assert other_rest_dish is not None
    assert (
        cart_client.post(
            "/api/cart/items",
            headers=headers,
            json={"dish_id": other_rest_dish.dish_code, "quantity": 1},
        ).status_code
        == 409
    )


@pytest.mark.postgres
def test_dietary_allergen_and_fail_closed_unknown_rules(
    cart_client: TestClient, clean_db_session: Session
) -> None:
    veg_dish = "D0001"  # veg, jain=False, allergens=[]
    nonveg_dish = "D0002"  # nonveg, allergens=[]
    jain_dish = clean_db_session.execute(
        select(Dish).where(Dish.jain_friendly.is_(True), Dish.veg_type == "veg")
    ).scalars().first()
    egg_dish = clean_db_session.execute(
        select(Dish).where(Dish.veg_type == "egg")
    ).scalars().first()
    assert jain_dish is not None and egg_dish is not None

    # Veg user: allowed veg, blocked nonveg & egg
    h_veg = _eval_headers(cart_client, diet="veg")
    assert cart_client.post("/api/cart/items", headers=h_veg, json={"dish_id": veg_dish, "quantity": 1}).status_code == 200
    assert cart_client.post("/api/cart/items", headers=h_veg, json={"dish_id": nonveg_dish, "quantity": 1}).status_code == 422
    assert cart_client.post("/api/cart/items", headers=h_veg, json={"dish_id": egg_dish.dish_code, "quantity": 1}).status_code == 422

    # Jain user: blocked non-jain veg dish, allowed jain dish
    h_jain = _eval_headers(cart_client, diet="jain")
    assert cart_client.post("/api/cart/items", headers=h_jain, json={"dish_id": veg_dish, "quantity": 1}).status_code == 422
    assert cart_client.post("/api/cart/items", headers=h_jain, json={"dish_id": jain_dish.dish_code, "quantity": 1}).status_code == 200

    # Eggetarian user: allowed egg, blocked nonveg
    h_egg = _eval_headers(cart_client, diet="eggetarian")
    assert cart_client.post("/api/cart/items", headers=h_egg, json={"dish_id": egg_dish.dish_code, "quantity": 1}).status_code == 200
    assert cart_client.post("/api/cart/items", headers=h_egg, json={"dish_id": nonveg_dish, "quantity": 1}).status_code == 422

    # Allergen conflict blocked (D0003 has gluten + tree_nut)
    h_alg = _eval_headers(cart_client, diet="veg", allergens=["gluten"])
    assert cart_client.post("/api/cart/items", headers=h_alg, json={"dish_id": "D0003", "quantity": 1}).status_code == 422

    # Unknown dietary and unknown allergen FAIL CLOSED
    r001 = clean_db_session.execute(
        select(Restaurant).where(Restaurant.restaurant_code == "R001")
    ).scalar_one()
    unknown_dish = Dish(
        restaurant_id=r001.id,
        dish_code="DUNK1",
        name="Mystery Dish",
        price_inr=200,
        cuisine="South Indian",
        veg_type="unknown",
        is_vegetarian=None,
        jain_friendly=None,
        spice_level=None,
        prep_minutes=15,
        rating=Decimal("4.0"),
        allergens_known=False,
        is_available=True,
    )
    clean_db_session.add(unknown_dish)
    clean_db_session.flush()

    assert cart_client.post("/api/cart/items", headers=h_veg, json={"dish_id": "DUNK1", "quantity": 1}).status_code == 422
    h_nv = _eval_headers(cart_client, diet="nonveg", allergens=["peanut"])
    assert cart_client.post("/api/cart/items", headers=h_nv, json={"dish_id": "DUNK1", "quantity": 1}).status_code == 422


@pytest.mark.postgres
def test_cross_user_cart_isolation(cart_client: TestClient) -> None:
    h_a = _eval_headers(cart_client, diet="veg")
    h_b = _eval_headers(cart_client, diet="veg")

    added = cart_client.post("/api/cart/items", headers=h_a, json={"dish_id": "D0001", "quantity": 1}).json()
    item_id = added["items"][0]["id"]

    # User B cannot update or remove User A's cart item
    assert cart_client.patch(f"/api/cart/items/{item_id}", headers=h_b, json={"quantity": 2}).status_code == 404
    assert cart_client.delete(f"/api/cart/items/{item_id}", headers=h_b).status_code == 404
    assert cart_client.get("/api/cart", headers=h_b).json()["items"] == []
