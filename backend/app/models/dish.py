"""SQLAlchemy ORM model for dishes."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.allergen import Allergen, DishAllergen
    from app.models.restaurant import Restaurant


class Dish(Base):
    """Menu dish entity.

    - `id` is an internal surrogate key never exposed in public API payloads.
    - `dish_code` stores the stable source identifier (e.g. 'D0001'..'D3000').
    - Deliberately NO unique constraint on `(restaurant_id, name)` because the v1 dataset
      contains 739 legitimate duplicate (restaurant, name) pairs differentiated by `dish_code`.
    - `spice_level` allows 0 (non-spicy; 430 source dishes have value 0).
    - `allergens_known` distinguishes verified empty allergen lists from missing data.
    """

    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("price_inr > 0", name="ck_dishes_price_positive"),
        CheckConstraint(
            "veg_type IN ('veg', 'egg', 'nonveg', 'unknown')",
            name="ck_dishes_veg_type_enum",
        ),
        CheckConstraint(
            "spice_level IS NULL OR spice_level BETWEEN 0 AND 5",
            name="ck_dishes_spice_level_range",
        ),
        CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_minutes_positive"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="ck_dishes_rating_range"),
        Index("ix_dishes_rest_avail_diet", "restaurant_id", "is_available", "veg_type"),
        Index("ix_dishes_price_spice", "price_inr", "spice_level"),
        Index("ix_dishes_cuisine_jain_veg", "cuisine", "jain_friendly", "is_vegetarian"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    restaurant_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dish_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_inr: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    cuisine: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    veg_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    is_vegetarian: Mapped[bool | None] = mapped_column(Boolean, nullable=True, index=True)
    jain_friendly: Mapped[bool | None] = mapped_column(Boolean, nullable=True, index=True)
    spice_level: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, index=True)
    prep_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)
    allergens_known: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    is_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")
    allergen_links: Mapped[list[DishAllergen]] = relationship(
        back_populates="dish",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    allergens: Mapped[list[Allergen]] = relationship(
        secondary="dish_allergens",
        viewonly=True,
        order_by="Allergen.code",
    )
