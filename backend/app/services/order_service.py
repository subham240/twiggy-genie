"""Order preview, secure confirmation protocol, atomic placement, and lifecycle simulator."""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.commerce import Order, OrderConfirmation, OrderItem
from app.models.user import UserAddress
from app.repositories.commerce_repository import CartRepository, OrderRepository
from app.repositories.user_repository import (
    UserAddressRepository,
    UserAllergenRepository,
    UserRepository,
)
from app.schemas.commerce import (
    OrderAddressSnapshot,
    OrderDetailResponse,
    OrderEventResponse,
    OrderItemResponse,
    OrderPreviewItem,
    OrderPreviewResponse,
    OrderSummaryResponse,
    OrderTrackingResponse,
)
from app.schemas.dish import EtaEstimate
from app.services.eta_service import EtaService
from app.services.pricing_service import (
    calculate_delivery_fee,
    compute_address_fingerprint,
    compute_cart_hash,
    evaluate_budget,
)
from app.services.safety_service import (
    SafetyViolationError,
    validate_allergen_safety,
    validate_dietary_compatibility,
    validate_dish_available,
    validate_restaurant_open,
)

# Deterministic lifecycle state machine
ALLOWED_NEXT_STATUS: dict[str, str] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}

CANCELLABLE_STATUSES = frozenset({"PLACED", "ACCEPTED"})

TRANSITION_DESCRIPTIONS: dict[str, str] = {
    "PLACED": "Order placed and awaiting restaurant acceptance.",
    "ACCEPTED": "Restaurant accepted the order (development simulator).",
    "PREPARING": "Restaurant started preparing the order (development simulator).",
    "OUT_FOR_DELIVERY": "Order dispatched for delivery (development simulator).",
    "DELIVERED": "Order marked delivered (development simulator).",
}


class OrderError(Exception):
    """Domain error with explicit HTTP status code and machine-readable code."""

    def __init__(self, code: str, message: str, *, status_code: int = 400) -> None:
        self.code = code
        self.status_code = status_code
        super().__init__(message)


def _address_to_snapshot(addr: UserAddress) -> OrderAddressSnapshot:
    return OrderAddressSnapshot(
        id=addr.id,
        label=addr.label,
        recipient_name=addr.recipient_name,
        phone_number=addr.phone_number,
        address_line=addr.address_line,
        city=addr.city,
        state=addr.state,
        postal_code=addr.postal_code,
        latitude=addr.latitude,
        longitude=addr.longitude,
    )


def _parse_address_snapshot(raw: str) -> OrderAddressSnapshot:
    return OrderAddressSnapshot.model_validate(json.loads(raw))


def _generate_order_number() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    suffix = secrets.token_hex(4).upper()
    return f"TWG-{stamp}-{suffix}"


def _to_order_detail(order: Order) -> OrderDetailResponse:
    return OrderDetailResponse(
        order_number=order.order_number,
        status=order.status,  # type: ignore[arg-type]
        restaurant_id=order.restaurant_code_snapshot,
        restaurant_name=order.restaurant_name_snapshot,
        items=[
            OrderItemResponse(
                dish_id=it.dish_code_snapshot,
                dish_name=it.dish_name_snapshot,
                restaurant_name=it.restaurant_name_snapshot,
                quantity=it.quantity,
                unit_price_inr=it.unit_price_inr,
                line_total_inr=it.line_total_inr,
            )
            for it in order.items
        ],
        subtotal_inr=order.subtotal_inr,
        delivery_fee_inr=order.delivery_fee_inr,
        total_inr=order.total_inr,
        delivery_address=_parse_address_snapshot(order.address_snapshot),
        eta_minutes=order.eta_minutes,
        is_cancellable=order.status in CANCELLABLE_STATUSES,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


class OrderService:
    """Implements preview, confirmation protocol, concurrency-safe placement, and lifecycle."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._carts = CartRepository(session)
        self._orders = OrderRepository(session)
        self._users = UserRepository(session)
        self._allergens = UserAllergenRepository(session)
        self._addresses = UserAddressRepository(session)
        self._eta = EtaService(settings)

    def _resolve_address(
        self, user_id: uuid.UUID, address_id: uuid.UUID | None
    ) -> UserAddress:
        if address_id is not None:
            addr = self._addresses.get_for_user(user_id, address_id)
            if addr is None:
                raise OrderError(
                    "ADDRESS_NOT_FOUND",
                    "Selected delivery address was not found.",
                    status_code=404,
                )
            return addr

        addresses = self._addresses.list_for_user(user_id)
        for addr in addresses:
            if addr.is_default:
                return addr
        if addresses:
            return addresses[0]
        raise OrderError(
            "ADDRESS_REQUIRED",
            "Please add a delivery address before previewing or placing an order.",
            status_code=422,
        )

    def _validate_and_price_cart(self, user_id: uuid.UUID, cart_id: uuid.UUID):
        items = self._carts.load_cart_items(cart_id)
        if not items:
            raise OrderError("EMPTY_CART", "Your cart is empty.", status_code=409)

        profile = self._users.get_profile(user_id)
        diet = profile.dietary_preference if profile else "veg"
        default_budget = profile.default_budget_inr if profile else None
        restricted = {a.code for a in self._allergens.list_user_allergens(user_id)}

        restaurant_ids = set()
        subtotal = 0
        max_prep = 0
        hash_items: list[tuple[str, int, int]] = []

        for ci in items:
            dish = ci.dish
            validate_dish_available(dish)
            validate_restaurant_open(dish.restaurant)
            validate_dietary_compatibility(dish, diet)
            validate_allergen_safety(dish, restricted)
            if ci.quantity < 1 or ci.quantity > self._settings.max_cart_item_quantity:
                raise OrderError("INVALID_QUANTITY", "Cart contains invalid quantity.", status_code=422)

            restaurant_ids.add(dish.restaurant_id)
            authoritative_price = dish.price_inr
            subtotal += authoritative_price * ci.quantity
            max_prep = max(max_prep, dish.prep_minutes)
            hash_items.append((dish.dish_code, ci.quantity, authoritative_price))

        if len(restaurant_ids) != 1:
            raise OrderError(
                "CART_RESTAURANT_MISMATCH",
                "Cart items must belong to a single restaurant.",
                status_code=409,
            )

        restaurant = items[0].dish.restaurant
        delivery_fee = calculate_delivery_fee(subtotal, self._settings)
        total = subtotal + delivery_fee
        budget = evaluate_budget(
            total_inr=total,
            default_budget_inr=default_budget,
            settings=self._settings,
        )
        return items, restaurant, subtotal, delivery_fee, total, max_prep, hash_items, budget

    def preview_order(
        self, user_id: uuid.UUID, *, address_id: uuid.UUID | None
    ) -> OrderPreviewResponse:
        cart = self._carts.get_active_cart(user_id)
        if cart is None:
            raise OrderError("EMPTY_CART", "Your cart is empty.", status_code=409)

        address = self._resolve_address(user_id, address_id)
        (
            items,
            restaurant,
            subtotal,
            delivery_fee,
            total,
            max_prep,
            hash_items,
            budget,
        ) = self._validate_and_price_cart(user_id, cart.id)

        eta_result = self._eta.estimate(
            prep_minutes=max_prep,
            restaurant_lat=restaurant.lat,
            restaurant_lng=restaurant.lng,
            destination_lat=address.latitude,
            destination_lng=address.longitude,
        )
        eta_schema = EtaEstimate(
            prep_minutes=eta_result.prep_minutes,
            distance_km=eta_result.distance_km,
            travel_minutes=eta_result.travel_minutes,
            buffer_minutes=eta_result.buffer_minutes,
            eta_minutes=eta_result.eta_minutes,
            method=eta_result.method,
        )

        address_snap = _address_to_snapshot(address)
        address_fp = compute_address_fingerprint(address_snap.model_dump_json())
        cart_hash = compute_cart_hash(
            cart_id=cart.id,
            address_id=address.id,
            address_fingerprint=address_fp,
            items=hash_items,
            subtotal_inr=subtotal,
            delivery_fee_inr=delivery_fee,
            total_inr=total,
        )
        confirmation_id = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=self._settings.order_confirmation_expire_minutes
        )

        confirmation = OrderConfirmation(
            confirmation_id=confirmation_id,
            user_id=user_id,
            cart_id=cart.id,
            cart_hash=cart_hash,
            address_id=address.id,
            subtotal_inr=subtotal,
            delivery_fee_inr=delivery_fee,
            total_inr=total,
            requires_high_value_confirmation=budget.requires_high_value_confirmation,
            expires_at=expires_at,
        )
        self._session.add(confirmation)
        self._session.commit()

        return OrderPreviewResponse(
            confirmation_id=confirmation_id,
            expires_at=expires_at,
            restaurant_id=restaurant.restaurant_code,
            restaurant_name=restaurant.name,
            restaurant_is_open=restaurant.is_open,
            items=[
                OrderPreviewItem(
                    dish_id=ci.dish.dish_code,
                    dish_name=ci.dish.name,
                    restaurant_name=restaurant.name,
                    quantity=ci.quantity,
                    unit_price_inr=ci.dish.price_inr,
                    line_total_inr=ci.dish.price_inr * ci.quantity,
                )
                for ci in items
            ],
            subtotal_inr=subtotal,
            delivery_fee_inr=delivery_fee,
            total_inr=total,
            delivery_address=_address_to_snapshot(address),
            eta=eta_schema,
            budget=budget,
            requires_high_value_confirmation=budget.requires_high_value_confirmation,
        )

    def place_order(
        self,
        user_id: uuid.UUID,
        *,
        confirmation_id: str,
        high_value_confirmed: bool,
    ) -> OrderDetailResponse:
        now = datetime.now(timezone.utc)

        try:
            # 1. Row-level lock on confirmation prevents concurrent double-spending
            conf = self._orders.get_confirmation_for_update(confirmation_id)
            if conf is None or conf.user_id != user_id:
                raise OrderError(
                    "CONFIRMATION_NOT_FOUND",
                    "Order confirmation identifier is invalid.",
                    status_code=404,
                )
            if conf.used_at is not None:
                raise OrderError(
                    "CONFIRMATION_ALREADY_USED",
                    "This order confirmation has already been used.",
                    status_code=409,
                )
            if conf.expires_at <= now:
                raise OrderError(
                    "CONFIRMATION_EXPIRED",
                    "This order confirmation has expired. Please preview your order again.",
                    status_code=409,
                )

            # 2. Row-level lock on cart
            cart = self._carts.get_cart_by_id_for_user(conf.cart_id, user_id, for_update=True)
            if cart is None or cart.status != "ACTIVE":
                raise OrderError(
                    "CONFIRMATION_INVALIDATED",
                    "The associated cart is no longer active. Please preview your order again.",
                    status_code=409,
                )

            # 3. Revalidate address ownership
            address = self._addresses.get_for_user(user_id, conf.address_id)
            if address is None:
                raise OrderError(
                    "ADDRESS_NOT_FOUND",
                    "Selected delivery address is no longer available.",
                    status_code=409,
                )

            # 4. Revalidate cart, dishes, open status, dietary, allergens, authoritative prices
            (
                items,
                restaurant,
                subtotal,
                delivery_fee,
                total,
                max_prep,
                hash_items,
                budget,
            ) = self._validate_and_price_cart(user_id, cart.id)

            address_fp = compute_address_fingerprint(_address_to_snapshot(address).model_dump_json())
            current_hash = compute_cart_hash(
                cart_id=cart.id,
                address_id=address.id,
                address_fingerprint=address_fp,
                items=hash_items,
                subtotal_inr=subtotal,
                delivery_fee_inr=delivery_fee,
                total_inr=total,
            )
            if (
                current_hash != conf.cart_hash
                or subtotal != conf.subtotal_inr
                or delivery_fee != conf.delivery_fee_inr
                or total != conf.total_inr
            ):
                raise OrderError(
                    "CONFIRMATION_INVALIDATED",
                    "Cart contents, prices, or address changed after preview. Please preview again.",
                    status_code=409,
                )

            # 5. Enforce mandatory additional confirmation above ₹2,000
            if (
                conf.requires_high_value_confirmation or budget.requires_high_value_confirmation
            ) and not high_value_confirmed:
                raise OrderError(
                    "HIGH_VALUE_CONFIRMATION_REQUIRED",
                    f"Order total ₹{total} exceeds ₹{self._settings.high_value_order_threshold_inr}. "
                    "Resubmit with explicit additional confirmation (high_value_confirmed=true).",
                    status_code=409,
                )

            eta_result = self._eta.estimate(
                prep_minutes=max_prep,
                restaurant_lat=restaurant.lat,
                restaurant_lng=restaurant.lng,
                destination_lat=address.latitude,
                destination_lng=address.longitude,
            )

            # 6. Atomically consume confirmation, create order + snapshots + initial event, checkout cart
            conf.used_at = now
            order = Order(
                order_number=_generate_order_number(),
                user_id=user_id,
                restaurant_id=restaurant.id,
                address_id=address.id,
                restaurant_code_snapshot=restaurant.restaurant_code,
                restaurant_name_snapshot=restaurant.name,
                address_snapshot=_address_to_snapshot(address).model_dump_json(),
                status="PLACED",
                subtotal_inr=subtotal,
                delivery_fee_inr=delivery_fee,
                total_inr=total,
                eta_minutes=eta_result.eta_minutes,
            )
            self._session.add(order)
            self._session.flush()

            for ci in items:
                unit_price = ci.dish.price_inr
                self._session.add(
                    OrderItem(
                        order_id=order.id,
                        dish_id=ci.dish.id,
                        dish_code_snapshot=ci.dish.dish_code,
                        dish_name_snapshot=ci.dish.name,
                        restaurant_name_snapshot=restaurant.name,
                        quantity=ci.quantity,
                        unit_price_inr=unit_price,
                        line_total_inr=unit_price * ci.quantity,
                    )
                )

            self._orders.add_event(
                order_id=order.id,
                previous_status=None,
                new_status="PLACED",
                description=TRANSITION_DESCRIPTIONS["PLACED"],
            )
            cart.status = "CHECKED_OUT"
            self._session.commit()
        except (OrderError, SafetyViolationError):
            self._session.rollback()
            raise
        except Exception:
            self._session.rollback()
            raise

        reloaded = self._orders.get_order_for_user(user_id, order.order_number)
        assert reloaded is not None
        return _to_order_detail(reloaded)

    def list_orders(self, user_id: uuid.UUID) -> list[OrderSummaryResponse]:
        orders = self._orders.list_orders_for_user(user_id)
        return [
            OrderSummaryResponse(
                order_number=o.order_number,
                status=o.status,  # type: ignore[arg-type]
                restaurant_id=o.restaurant_code_snapshot,
                restaurant_name=o.restaurant_name_snapshot,
                item_count=sum(i.quantity for i in o.items),
                total_inr=o.total_inr,
                eta_minutes=o.eta_minutes,
                is_cancellable=o.status in CANCELLABLE_STATUSES,
                created_at=o.created_at,
                updated_at=o.updated_at,
            )
            for o in orders
        ]

    def get_order(self, user_id: uuid.UUID, order_number: str) -> OrderDetailResponse:
        order = self._orders.get_order_for_user(user_id, order_number)
        if order is None:
            raise OrderError("ORDER_NOT_FOUND", "Order not found.", status_code=404)
        return _to_order_detail(order)

    def track_order(self, user_id: uuid.UUID, order_number: str) -> OrderTrackingResponse:
        order = self._orders.get_order_for_user(user_id, order_number)
        if order is None:
            raise OrderError("ORDER_NOT_FOUND", "Order not found.", status_code=404)
        return OrderTrackingResponse(
            order_number=order.order_number,
            status=order.status,  # type: ignore[arg-type]
            restaurant_id=order.restaurant_code_snapshot,
            restaurant_name=order.restaurant_name_snapshot,
            items=[
                OrderItemResponse(
                    dish_id=it.dish_code_snapshot,
                    dish_name=it.dish_name_snapshot,
                    restaurant_name=it.restaurant_name_snapshot,
                    quantity=it.quantity,
                    unit_price_inr=it.unit_price_inr,
                    line_total_inr=it.line_total_inr,
                )
                for it in order.items
            ],
            total_inr=order.total_inr,
            eta_minutes=order.eta_minutes,
            is_cancellable=order.status in CANCELLABLE_STATUSES,
            created_at=order.created_at,
            events=[
                OrderEventResponse(
                    previous_status=ev.previous_status,  # type: ignore[arg-type]
                    new_status=ev.new_status,  # type: ignore[arg-type]
                    event_description=ev.event_description,
                    created_at=ev.created_at,
                )
                for ev in order.events
            ],
        )

    def cancel_order(
        self, user_id: uuid.UUID, order_number: str, *, reason: str | None = None
    ) -> OrderDetailResponse:
        try:
            order = self._orders.get_order_for_user(user_id, order_number, for_update=True)
            if order is None:
                raise OrderError("ORDER_NOT_FOUND", "Order not found.", status_code=404)
            if order.status not in CANCELLABLE_STATUSES:
                raise OrderError(
                    "ORDER_NOT_CANCELLABLE",
                    f"Order in status '{order.status}' cannot be cancelled.",
                    status_code=409,
                )
            prev = order.status
            order.status = "CANCELLED"
            desc = "Order cancelled by user."
            if reason and reason.strip():
                desc = f"Order cancelled by user: {reason.strip()}"
            self._orders.add_event(
                order_id=order.id,
                previous_status=prev,
                new_status="CANCELLED",
                description=desc,
            )
            self._session.commit()
        except OrderError:
            self._session.rollback()
            raise

        reloaded = self._orders.get_order_for_user(user_id, order_number)
        assert reloaded is not None
        return _to_order_detail(reloaded)

    def advance_order_status(self, user_id: uuid.UUID, order_number: str) -> OrderDetailResponse:
        """Deterministic development simulator advancing order along the valid lifecycle."""
        try:
            order = self._orders.get_order_for_user(user_id, order_number, for_update=True)
            if order is None:
                raise OrderError("ORDER_NOT_FOUND", "Order not found.", status_code=404)
            next_status = ALLOWED_NEXT_STATUS.get(order.status)
            if next_status is None:
                raise OrderError(
                    "INVALID_STATUS_TRANSITION",
                    f"Order in terminal status '{order.status}' cannot be advanced.",
                    status_code=409,
                )
            if next_status == "ACCEPTED":
                validate_restaurant_open(order.restaurant)

            prev = order.status
            order.status = next_status
            self._orders.add_event(
                order_id=order.id,
                previous_status=prev,
                new_status=next_status,
                description=TRANSITION_DESCRIPTIONS[next_status],
            )
            self._session.commit()
        except (OrderError, SafetyViolationError):
            self._session.rollback()
            raise

        reloaded = self._orders.get_order_for_user(user_id, order_number)
        assert reloaded is not None
        return _to_order_detail(reloaded)
