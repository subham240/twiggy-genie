"""Initial commerce schema: restaurants, dishes, allergens, and dish_allergens.

Revision ID: 0001_initial_commerce_schema
Revises: None
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_commerce_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "restaurants",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("restaurant_code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("city", sa.String(length=64), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("cuisine", sa.String(length=64), nullable=False),
        sa.Column("lat", sa.Double(), nullable=True),
        sa.Column("lng", sa.Double(), nullable=True),
        sa.Column("rating", sa.Numeric(precision=2, scale=1), nullable=False),
        sa.Column("open_hours", sa.String(length=32), nullable=True),
        sa.Column("opening_time", sa.Time(), nullable=True),
        sa.Column("closing_time", sa.Time(), nullable=True),
        sa.Column("closes_next_day", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_open", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("price_band", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("lat BETWEEN -90 AND 90", name="ck_restaurants_lat_range"),
        sa.CheckConstraint("lng BETWEEN -180 AND 180", name="ck_restaurants_lng_range"),
        sa.CheckConstraint("rating BETWEEN 0 AND 5", name="ck_restaurants_rating_range"),
        sa.CheckConstraint("price_band BETWEEN 1 AND 4", name="ck_restaurants_price_band_range"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_code"),
    )
    op.create_index("ix_restaurants_restaurant_code", "restaurants", ["restaurant_code"], unique=True)
    op.create_index("ix_restaurants_city", "restaurants", ["city"])
    op.create_index("ix_restaurants_cuisine", "restaurants", ["cuisine"])
    op.create_index("ix_restaurants_is_open", "restaurants", ["is_open"])
    op.create_index("ix_restaurants_rating", "restaurants", ["rating"])
    op.create_index(
        "ix_restaurants_city_open_cuisine", "restaurants", ["city", "is_open", "cuisine"]
    )

    op.create_table(
        "allergens",
        sa.Column("id", sa.SmallInteger(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_allergens_code", "allergens", ["code"], unique=True)

    op.create_table(
        "dishes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("restaurant_id", sa.BigInteger(), nullable=False),
        sa.Column("dish_code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price_inr", sa.Integer(), nullable=False),
        sa.Column("cuisine", sa.String(length=64), nullable=False),
        sa.Column("veg_type", sa.String(length=16), nullable=False),
        sa.Column("is_vegetarian", sa.Boolean(), nullable=True),
        sa.Column("jain_friendly", sa.Boolean(), nullable=True),
        sa.Column("spice_level", sa.SmallInteger(), nullable=True),
        sa.Column("prep_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("rating", sa.Numeric(precision=2, scale=1), nullable=False),
        sa.Column("allergens_known", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("price_inr > 0", name="ck_dishes_price_positive"),
        sa.CheckConstraint(
            "veg_type IN ('veg', 'egg', 'nonveg', 'unknown')",
            name="ck_dishes_veg_type_enum",
        ),
        sa.CheckConstraint(
            "spice_level IS NULL OR spice_level BETWEEN 0 AND 5",
            name="ck_dishes_spice_level_range",
        ),
        sa.CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_minutes_positive"),
        sa.CheckConstraint("rating BETWEEN 0 AND 5", name="ck_dishes_rating_range"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dish_code"),
    )
    op.create_index("ix_dishes_restaurant_id", "dishes", ["restaurant_id"])
    op.create_index("ix_dishes_dish_code", "dishes", ["dish_code"], unique=True)
    op.create_index("ix_dishes_name", "dishes", ["name"])
    op.create_index("ix_dishes_price_inr", "dishes", ["price_inr"])
    op.create_index("ix_dishes_cuisine", "dishes", ["cuisine"])
    op.create_index("ix_dishes_veg_type", "dishes", ["veg_type"])
    op.create_index("ix_dishes_is_vegetarian", "dishes", ["is_vegetarian"])
    op.create_index("ix_dishes_jain_friendly", "dishes", ["jain_friendly"])
    op.create_index("ix_dishes_spice_level", "dishes", ["spice_level"])
    op.create_index("ix_dishes_is_available", "dishes", ["is_available"])
    op.create_index(
        "ix_dishes_rest_avail_diet", "dishes", ["restaurant_id", "is_available", "veg_type"]
    )
    op.create_index("ix_dishes_price_spice", "dishes", ["price_inr", "spice_level"])
    op.create_index(
        "ix_dishes_cuisine_jain_veg", "dishes", ["cuisine", "jain_friendly", "is_vegetarian"]
    )

    op.create_table(
        "dish_allergens",
        sa.Column("dish_id", sa.BigInteger(), nullable=False),
        sa.Column("allergen_id", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(["allergen_id"], ["allergens.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["dish_id"], ["dishes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("dish_id", "allergen_id"),
    )
    op.create_index(
        "ix_dish_allergens_allergen_dish", "dish_allergens", ["allergen_id", "dish_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_dish_allergens_allergen_dish", table_name="dish_allergens")
    op.drop_table("dish_allergens")

    op.drop_index("ix_dishes_cuisine_jain_veg", table_name="dishes")
    op.drop_index("ix_dishes_price_spice", table_name="dishes")
    op.drop_index("ix_dishes_rest_avail_diet", table_name="dishes")
    op.drop_index("ix_dishes_is_available", table_name="dishes")
    op.drop_index("ix_dishes_spice_level", table_name="dishes")
    op.drop_index("ix_dishes_jain_friendly", table_name="dishes")
    op.drop_index("ix_dishes_is_vegetarian", table_name="dishes")
    op.drop_index("ix_dishes_veg_type", table_name="dishes")
    op.drop_index("ix_dishes_cuisine", table_name="dishes")
    op.drop_index("ix_dishes_price_inr", table_name="dishes")
    op.drop_index("ix_dishes_name", table_name="dishes")
    op.drop_index("ix_dishes_dish_code", table_name="dishes")
    op.drop_index("ix_dishes_restaurant_id", table_name="dishes")
    op.drop_table("dishes")

    op.drop_index("ix_allergens_code", table_name="allergens")
    op.drop_table("allergens")

    op.drop_index("ix_restaurants_city_open_cuisine", table_name="restaurants")
    op.drop_index("ix_restaurants_rating", table_name="restaurants")
    op.drop_index("ix_restaurants_is_open", table_name="restaurants")
    op.drop_index("ix_restaurants_cuisine", table_name="restaurants")
    op.drop_index("ix_restaurants_city", table_name="restaurants")
    op.drop_index("ix_restaurants_restaurant_code", table_name="restaurants")
    op.drop_table("restaurants")
