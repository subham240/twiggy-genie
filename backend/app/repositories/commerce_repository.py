"""Repositories for carts, cart items, confirmations (row-locked), orders, and events."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.commerce import Cart, CartItem, Order, OrderConfirmation, OrderEvent
from app.models.dish import Dish


class CartRepository:
    """User-scoped cart and cart item queries."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_active_cart(self, user_id: uuid.UUID, *, for_update: bool = False) -> Cart | None:
        stmt = select(Cart).where(Cart.user_id == user_id, Cart.status == "ACTIVE")
        if for_update:
            stmt = stmt.with_for_update()
        return self._session.execute(stmt).scalar_one_or_none()

    def get_cart_by_id_for_user(
        self, cart_id: uuid.UUID, user_id: uuid.UUID, *, for_update: bool = False
    ) -> Cart | None:
        stmt = select(Cart).where(Cart.id == cart_id, Cart.user_id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        return self._session.execute(stmt).scalar_one_or_none()

    def get_or_create_active_cart(self, user_id: uuid.UUID) -> Cart:
        cart = self.get_active_cart(user_id)
        if cart is None:
            cart = Cart(user_id=user_id, status="ACTIVE")
            self._session.add(cart)
            self._session.flush()
        return cart

    def load_cart_items(self, cart_id: uuid.UUID) -> list[CartItem]:
        stmt = (
            select(CartItem)
            .where(CartItem.cart_id == cart_id)
            .options(
                joinedload(CartItem.dish).joinedload(Dish.restaurant),
                joinedload(CartItem.dish).selectinload(Dish.allergens),
            )
            .order_by(CartItem.created_at.asc())
        )
        return list(self._session.execute(stmt).unique().scalars().all())

    def get_cart_item_for_user(self, user_id: uuid.UUID, item_id: uuid.UUID) -> CartItem | None:
        stmt = (
            select(CartItem)
            .join(Cart, Cart.id == CartItem.cart_id)
            .where(
                CartItem.id == item_id,
                Cart.user_id == user_id,
                Cart.status == "ACTIVE",
            )
            .options(
                joinedload(CartItem.dish).joinedload(Dish.restaurant),
                joinedload(CartItem.dish).selectinload(Dish.allergens),
            )
        )
        return self._session.execute(stmt).unique().scalar_one_or_none()

    def get_dish_by_code(self, dish_code: str) -> Dish | None:
        stmt = (
            select(Dish)
            .where(Dish.dish_code == dish_code.strip())
            .options(joinedload(Dish.restaurant), selectinload(Dish.allergens))
        )
        return self._session.execute(stmt).unique().scalar_one_or_none()


class OrderRepository:
    """User-scoped order, confirmation (with row locking), and event queries."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_confirmation_for_update(self, confirmation_id: str) -> OrderConfirmation | None:
        stmt = (
            select(OrderConfirmation)
            .where(OrderConfirmation.confirmation_id == confirmation_id)
            .with_for_update()
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def list_orders_for_user(self, user_id: uuid.UUID) -> list[Order]:
        stmt = (
            select(Order)
            .where(Order.user_id == user_id)
            .options(selectinload(Order.items))
            .order_by(Order.created_at.desc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_order_for_user(
        self,
        user_id: uuid.UUID,
        order_number: str,
        *,
        for_update: bool = False,
    ) -> Order | None:
        stmt = (
            select(Order)
            .where(Order.user_id == user_id, Order.order_number == order_number.strip())
            .options(
                selectinload(Order.items),
                selectinload(Order.events),
                joinedload(Order.restaurant),
            )
        )
        if for_update:
            stmt = stmt.with_for_update(of=Order)
        return self._session.execute(stmt).unique().scalar_one_or_none()

    def add_event(
        self,
        *,
        order_id: uuid.UUID,
        previous_status: str | None,
        new_status: str,
        description: str,
    ) -> OrderEvent:
        event = OrderEvent(
            order_id=order_id,
            previous_status=previous_status,
            new_status=new_status,
            event_description=description,
        )
        self._session.add(event)
        return event
