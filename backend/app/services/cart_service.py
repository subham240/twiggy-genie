"""Cart management service enforcing ownership, availability, dietary, allergen, and budget rules."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.commerce import CartItem
from app.repositories.commerce_repository import CartRepository
from app.repositories.user_repository import UserAllergenRepository, UserRepository
from app.schemas.commerce import CartItemResponse, CartResponse
from app.services.pricing_service import calculate_delivery_fee, evaluate_budget
from app.services.safety_service import (
    SafetyViolationError,
    validate_allergen_safety,
    validate_dietary_compatibility,
    validate_dish_available,
    validate_restaurant_open,
)


class CartError(Exception):
    """Domain error with HTTP status and machine-readable code."""

    def __init__(self, code: str, message: str, *, status_code: int = 400) -> None:
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class CartService:
    """Authoritative backend cart management scoped strictly to the authenticated user."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._carts = CartRepository(session)
        self._users = UserRepository(session)
        self._allergens = UserAllergenRepository(session)

    def _get_user_safety_context(self, user_id: uuid.UUID) -> tuple[str, int | None, set[str]]:
        profile = self._users.get_profile(user_id)
        diet = profile.dietary_preference if profile else "veg"
        budget = profile.default_budget_inr if profile else None
        allergens = {a.code for a in self._allergens.list_user_allergens(user_id)}
        return diet, budget, allergens

    def _build_cart_response(self, user_id: uuid.UUID, cart_id: uuid.UUID, status: str) -> CartResponse:
        items = self._carts.load_cart_items(cart_id)
        _diet, budget_limit, _allergens = self._get_user_safety_context(user_id)

        resp_items: list[CartItemResponse] = []
        subtotal = 0
        rest_code: str | None = None
        rest_name: str | None = None

        for ci in items:
            dish = ci.dish
            restaurant = dish.restaurant
            if rest_code is None:
                rest_code = restaurant.restaurant_code
                rest_name = restaurant.name
            authoritative_price = dish.price_inr
            line_total = authoritative_price * ci.quantity
            subtotal += line_total
            resp_items.append(
                CartItemResponse(
                    id=ci.id,
                    dish_id=dish.dish_code,
                    dish_name=dish.name,
                    restaurant_id=restaurant.restaurant_code,
                    restaurant_name=restaurant.name,
                    quantity=ci.quantity,
                    unit_price_inr=authoritative_price,
                    snapshot_unit_price_inr=ci.unit_price_inr,
                    price_changed=authoritative_price != ci.unit_price_inr,
                    line_total_inr=line_total,
                    veg_type=dish.veg_type,
                    allergens=sorted(a.code for a in dish.allergens),
                )
            )

        delivery_fee = calculate_delivery_fee(subtotal, self._settings)
        total = subtotal + delivery_fee
        budget_status = evaluate_budget(
            total_inr=total,
            default_budget_inr=budget_limit,
            settings=self._settings,
        )

        return CartResponse(
            cart_id=cart_id,
            status=status,
            restaurant_id=rest_code,
            restaurant_name=rest_name,
            items=resp_items,
            subtotal_inr=subtotal,
            delivery_fee_inr=delivery_fee,
            total_inr=total,
            budget=budget_status,
        )

    def get_active_cart(self, user_id: uuid.UUID) -> CartResponse:
        cart = self._carts.get_or_create_active_cart(user_id)
        self._session.commit()
        return self._build_cart_response(user_id, cart.id, cart.status)

    def add_item(self, user_id: uuid.UUID, *, dish_code: str, quantity: int) -> CartResponse:
        if quantity < 1 or quantity > self._settings.max_cart_item_quantity:
            raise CartError(
                "INVALID_QUANTITY",
                f"Quantity must be between 1 and {self._settings.max_cart_item_quantity}.",
                status_code=422,
            )

        dish = self._carts.get_dish_by_code(dish_code)
        validate_dish_available(dish)
        assert dish is not None
        validate_restaurant_open(dish.restaurant)

        diet, _budget, restricted_allergens = self._get_user_safety_context(user_id)
        validate_dietary_compatibility(dish, diet)
        validate_allergen_safety(dish, restricted_allergens)

        cart = self._carts.get_or_create_active_cart(user_id)
        existing_items = self._carts.load_cart_items(cart.id)

        # Enforce single-restaurant active cart policy
        if existing_items:
            existing_rest_id = existing_items[0].dish.restaurant_id
            if existing_rest_id != dish.restaurant_id:
                raise CartError(
                    "CART_RESTAURANT_MISMATCH",
                    "Your cart already contains items from another restaurant. "
                    "Clear your cart before adding dishes from a different restaurant.",
                    status_code=409,
                )

        existing_item = self._session.execute(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
        ).scalar_one_or_none()

        try:
            if existing_item is None:
                self._session.add(
                    CartItem(
                        cart_id=cart.id,
                        dish_id=dish.id,
                        quantity=quantity,
                        unit_price_inr=dish.price_inr,
                    )
                )
            else:
                new_qty = existing_item.quantity + quantity
                if new_qty > self._settings.max_cart_item_quantity:
                    raise CartError(
                        "INVALID_QUANTITY",
                        f"Combined quantity cannot exceed {self._settings.max_cart_item_quantity}.",
                        status_code=422,
                    )
                existing_item.quantity = new_qty
                existing_item.unit_price_inr = dish.price_inr
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        return self._build_cart_response(user_id, cart.id, cart.status)

    def update_item(
        self, user_id: uuid.UUID, *, item_id: uuid.UUID, quantity: int
    ) -> CartResponse:
        if quantity < 1 or quantity > self._settings.max_cart_item_quantity:
            raise CartError(
                "INVALID_QUANTITY",
                f"Quantity must be between 1 and {self._settings.max_cart_item_quantity}.",
                status_code=422,
            )

        item = self._carts.get_cart_item_for_user(user_id, item_id)
        if item is None:
            raise CartError("CART_ITEM_NOT_FOUND", "Cart item not found.", status_code=404)

        validate_dish_available(item.dish)
        validate_restaurant_open(item.dish.restaurant)
        diet, _budget, restricted_allergens = self._get_user_safety_context(user_id)
        validate_dietary_compatibility(item.dish, diet)
        validate_allergen_safety(item.dish, restricted_allergens)

        item.quantity = quantity
        item.unit_price_inr = item.dish.price_inr
        cart_id = item.cart_id
        self._session.commit()
        return self._build_cart_response(user_id, cart_id, "ACTIVE")

    def remove_item(self, user_id: uuid.UUID, *, item_id: uuid.UUID) -> CartResponse:
        item = self._carts.get_cart_item_for_user(user_id, item_id)
        if item is None:
            raise CartError("CART_ITEM_NOT_FOUND", "Cart item not found.", status_code=404)
        cart_id = item.cart_id
        self._session.delete(item)
        self._session.commit()
        return self._build_cart_response(user_id, cart_id, "ACTIVE")

    def clear_cart(self, user_id: uuid.UUID) -> CartResponse:
        cart = self._carts.get_or_create_active_cart(user_id)
        self._session.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
        self._session.commit()
        return self._build_cart_response(user_id, cart.id, cart.status)
