"""SQLAlchemy ORM models for shared Group Orders (Bonus feature)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.dish import Dish
    from app.models.restaurant import Restaurant
    from app.models.user import User


class GroupOrder(Base):
    """Shared group order session created by an authenticated host."""

    __tablename__ = "group_orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('OPEN', 'LOCKED', 'CLOSED')",
            name="ck_group_orders_status",
        ),
        Index("ix_group_orders_host_created", "host_user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    share_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    host_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    restaurant_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("restaurants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="Group Order")
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="OPEN", server_default="OPEN"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    host: Mapped[User] = relationship()
    restaurant: Mapped[Restaurant | None] = relationship()
    items: Mapped[list[GroupOrderItem]] = relationship(
        back_populates="group_order",
        cascade="all, delete-orphan",
        order_by="GroupOrderItem.created_at",
    )


class GroupOrderItem(Base):
    """An item added by a friend (or host) to a shared group order."""

    __tablename__ = "group_order_items"
    __table_args__ = (
        CheckConstraint("quantity BETWEEN 1 AND 50", name="ck_group_order_items_qty_range"),
        CheckConstraint("unit_price_inr > 0", name="ck_group_order_items_price_positive"),
        Index("ix_group_order_items_group_created", "group_order_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    group_order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("group_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    participant_name: Mapped[str] = mapped_column(String(80), nullable=False)
    dish_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    unit_price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    group_order: Mapped[GroupOrder] = relationship(back_populates="items")
    dish: Mapped[Dish] = relationship()
