"""SQLAlchemy ORM models for carts, cart items, orders, order items, confirmations, and events."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.dish import Dish
    from app.models.restaurant import Restaurant


class Cart(Base):
    """User shopping cart with DB-enforced single active cart per user."""

    __tablename__ = "carts"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'CHECKED_OUT', 'ABANDONED')",
            name="ck_carts_status",
        ),
        Index(
            "uq_carts_one_active_per_user",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE", server_default="ACTIVE"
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

    items: Mapped[list[CartItem]] = relationship(
        back_populates="cart",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="CartItem.created_at.asc()",
    )


class CartItem(Base):
    """Line item inside a user cart; unit_price_inr is a display/audit snapshot."""

    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint("quantity > 0 AND quantity <= 50", name="ck_cart_items_quantity_range"),
        CheckConstraint("unit_price_inr > 0", name="ck_cart_items_price_positive"),
        UniqueConstraint("cart_id", "dish_id", name="uq_cart_items_cart_dish"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cart_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dish_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("dishes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    cart: Mapped[Cart] = relationship(back_populates="items")
    dish: Mapped[Dish] = relationship()


class Order(Base):
    """Committed customer order preserving historical snapshots."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')",
            name="ck_orders_status",
        ),
        CheckConstraint("subtotal_inr > 0", name="ck_orders_subtotal_positive"),
        CheckConstraint("delivery_fee_inr >= 0", name="ck_orders_delivery_fee_nonneg"),
        CheckConstraint(
            "total_inr = subtotal_inr + delivery_fee_inr",
            name="ck_orders_total_matches_sum",
        ),
        Index("ix_orders_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    restaurant_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("restaurants.id", ondelete="SET NULL"),
        nullable=True,
    )
    address_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_addresses.id", ondelete="SET NULL"),
        nullable=True,
    )
    restaurant_code_snapshot: Mapped[str] = mapped_column(String(16), nullable=False)
    restaurant_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    address_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="PLACED", server_default="PLACED"
    )
    subtotal_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_fee_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    total_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    eta_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    restaurant: Mapped[Restaurant | None] = relationship()
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    events: Mapped[list[OrderEvent]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderEvent.created_at.asc()",
    )


class OrderItem(Base):
    """Immutable historical snapshot of an ordered dish."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        CheckConstraint("unit_price_inr > 0", name="ck_order_items_price_positive"),
        CheckConstraint(
            "line_total_inr = quantity * unit_price_inr",
            name="ck_order_items_line_total_matches",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dish_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("dishes.id", ondelete="SET NULL"),
        nullable=True,
    )
    dish_code_snapshot: Mapped[str] = mapped_column(String(16), nullable=False)
    dish_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    restaurant_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total_inr: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped[Order] = relationship(back_populates="items")


class OrderConfirmation(Base):
    """Single-use, expiring, hash-bound confirmation record required to place an order."""

    __tablename__ = "order_confirmations"
    __table_args__ = (
        CheckConstraint("subtotal_inr > 0", name="ck_order_conf_subtotal_positive"),
        CheckConstraint("delivery_fee_inr >= 0", name="ck_order_conf_delivery_fee_nonneg"),
        CheckConstraint(
            "total_inr = subtotal_inr + delivery_fee_inr",
            name="ck_order_conf_total_matches",
        ),
        Index("ix_order_confirmations_user_expires", "user_id", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    confirmation_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cart_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cart_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    address_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_addresses.id", ondelete="CASCADE"),
        nullable=False,
    )
    subtotal_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_fee_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    total_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    requires_high_value_confirmation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class OrderEvent(Base):
    """Auditable status transition history for an order."""

    __tablename__ = "order_events"
    __table_args__ = (
        CheckConstraint(
            "previous_status IS NULL OR previous_status IN "
            "('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')",
            name="ck_order_events_prev_status",
        ),
        CheckConstraint(
            "new_status IN "
            "('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')",
            name="ck_order_events_new_status",
        ),
        Index("ix_order_events_order_created", "order_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    new_status: Mapped[str] = mapped_column(String(24), nullable=False)
    event_description: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    order: Mapped[Order] = relationship(back_populates="events")
