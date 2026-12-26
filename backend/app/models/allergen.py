"""SQLAlchemy ORM models for normalized allergens (ADR-005)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.dish import Dish


class Allergen(Base):
    """Canonical allergen reference table."""

    __tablename__ = "allergens"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DishAllergen(Base):
    """Join table linking dishes to normalized allergen codes."""

    __tablename__ = "dish_allergens"
    __table_args__ = (
        Index("ix_dish_allergens_allergen_dish", "allergen_id", "dish_id"),
    )

    dish_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("dishes.id", ondelete="CASCADE"),
        primary_key=True,
    )
    allergen_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("allergens.id", ondelete="RESTRICT"),
        primary_key=True,
    )

    dish: Mapped[Dish] = relationship(back_populates="allergen_links")
    allergen: Mapped[Allergen] = relationship()
