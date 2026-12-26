"""PostgreSQL database connectivity, schema constraint, and Alembic migration tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Allergen, Dish, DishAllergen, Restaurant


@pytest.mark.postgres
def test_database_connection_select_one(pg_engine: Engine) -> None:
    with pg_engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar_one() == 1


@pytest.mark.postgres
def test_migration_downgrade_and_upgrade_cycle(
    test_db_url: str, alembic_config: Config, pg_engine: Engine
) -> None:
    prev = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_db_url
    try:
        command.downgrade(alembic_config, "base")
        inspector = inspect(pg_engine)
        assert "restaurants" not in inspector.get_table_names()

        command.upgrade(alembic_config, "head")
        inspector = inspect(pg_engine)
        tables = set(inspector.get_table_names())
        assert {
            "restaurants",
            "dishes",
            "allergens",
            "dish_allergens",
            "users",
            "user_profiles",
            "user_addresses",
            "user_allergens",
            "carts",
            "cart_items",
            "order_confirmations",
            "orders",
            "order_items",
            "order_events",
            "agent_conversations",
            "agent_messages",
            "agent_tool_invocations",
        }.issubset(tables)
    finally:
        if prev is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev


@pytest.mark.postgres
def test_relationships_and_duplicate_dish_names_allowed(clean_db_session: Session) -> None:
    rest = Restaurant(
        restaurant_code="RT01",
        name="Test Kitchen",
        description="Untrusted text",
        city="Bengaluru",
        cuisine="South Indian",
        lat=12.97,
        lng=77.59,
        rating=Decimal("4.5"),
        open_hours="10:00-23:00",
        is_open=True,
        price_band=2,
    )
    allergen = Allergen(code="peanut", display_name="Peanut")
    clean_db_session.add_all([rest, allergen])
    clean_db_session.flush()

    d1 = Dish(
        restaurant_id=rest.id,
        dish_code="DT001",
        name="Rava Upma",
        price_inr=150,
        cuisine="South Indian",
        veg_type="veg",
        is_vegetarian=True,
        jain_friendly=True,
        spice_level=0,  # Zero spice must be allowed!
        prep_minutes=12,
        rating=Decimal("4.2"),
        allergens_known=True,
        is_available=True,
    )
    d2 = Dish(
        restaurant_id=rest.id,
        dish_code="DT002",
        name="Rava Upma",  # Duplicate name in same restaurant must be allowed!
        price_inr=190,
        cuisine="South Indian",
        veg_type="veg",
        is_vegetarian=True,
        jain_friendly=False,
        spice_level=2,
        prep_minutes=15,
        rating=Decimal("4.6"),
        allergens_known=True,
        is_available=True,
    )
    clean_db_session.add_all([d1, d2])
    clean_db_session.flush()

    clean_db_session.add(DishAllergen(dish_id=d1.id, allergen_id=allergen.id))
    clean_db_session.flush()

    assert len(rest.dishes) == 2
    assert [a.code for a in d1.allergens] == ["peanut"]


@pytest.mark.postgres
def test_unique_and_check_constraints_enforced(clean_db_session: Session) -> None:
    r1 = Restaurant(
        restaurant_code="RU01",
        name="One",
        city="Pune",
        cuisine="Chinese",
        rating=Decimal("4.0"),
        price_band=2,
    )
    clean_db_session.add(r1)
    clean_db_session.flush()

    # Duplicate restaurant_code rejected
    dup_r = Restaurant(
        restaurant_code="RU01",
        name="Two",
        city="Pune",
        cuisine="Chinese",
        rating=Decimal("4.0"),
        price_band=2,
    )
    clean_db_session.add(dup_r)
    with pytest.raises(IntegrityError):
        clean_db_session.flush()
    clean_db_session.rollback()

    # Re-create parent after rollback
    r1 = Restaurant(
        restaurant_code="RU02",
        name="One",
        city="Pune",
        cuisine="Chinese",
        rating=Decimal("4.0"),
        price_band=2,
    )
    clean_db_session.add(r1)
    clean_db_session.flush()

    # Invalid spice_level = 6 rejected
    bad_spice = Dish(
        restaurant_id=r1.id,
        dish_code="DB001",
        name="Spicy",
        price_inr=100,
        cuisine="Chinese",
        veg_type="veg",
        spice_level=6,
        prep_minutes=10,
        rating=Decimal("4.0"),
    )
    clean_db_session.add(bad_spice)
    with pytest.raises(IntegrityError):
        clean_db_session.flush()
    clean_db_session.rollback()


@pytest.mark.postgres
def test_foreign_key_cascade_delete(clean_db_session: Session) -> None:
    rest = Restaurant(
        restaurant_code="RC01",
        name="Cascade Rest",
        city="Delhi",
        cuisine="North Indian",
        rating=Decimal("4.1"),
        price_band=1,
    )
    clean_db_session.add(rest)
    clean_db_session.flush()
    clean_db_session.add(
        Dish(
            restaurant_id=rest.id,
            dish_code="DC001",
            name="Dal",
            price_inr=180,
            cuisine="North Indian",
            veg_type="veg",
            is_vegetarian=True,
            spice_level=1,
            prep_minutes=15,
            rating=Decimal("4.0"),
        )
    )
    clean_db_session.flush()
    clean_db_session.delete(rest)
    clean_db_session.flush()

    remaining = clean_db_session.execute(
        text("SELECT COUNT(*) FROM dishes WHERE dish_code = 'DC001'")
    ).scalar_one()
    assert remaining == 0
