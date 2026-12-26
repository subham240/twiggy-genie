"""Pydantic schemas for carts, budget status, order preview, confirmations, and orders."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ALLERGEN_DISCLAIMER
from app.schemas.dish import EtaEstimate

OrderStatus = Literal[
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
]


class BudgetStatus(BaseModel):
    """Transparent user budget and high-value (> ₹2,000) evaluation."""

    default_budget_inr: int | None = None
    total_inr: int
    within_budget: bool = True
    budget_difference_inr: int | None = Field(
        default=None,
        description="total_inr - default_budget_inr (positive means over budget).",
    )
    budget_warning: str | None = None
    high_value_threshold_inr: int = 2000
    requires_high_value_confirmation: bool = False
    high_value_warning: str | None = None


class CartItemAddRequest(BaseModel):
    """Request payload for POST /api/cart/items."""

    dish_id: str = Field(..., min_length=1, max_length=16, pattern=r"^[A-Za-z0-9_-]{1,16}$")
    quantity: int = Field(..., ge=1, le=50)


class CartItemUpdateRequest(BaseModel):
    """Request payload for PATCH /api/cart/items/{item_id}."""

    quantity: int = Field(..., ge=1, le=50)


class CartItemResponse(BaseModel):
    """Single item in the authenticated user's active cart."""

    id: uuid.UUID
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    quantity: int
    unit_price_inr: int
    snapshot_unit_price_inr: int
    price_changed: bool = False
    line_total_inr: int
    veg_type: str
    allergens: list[str]


class CartResponse(BaseModel):
    """Authenticated user's active cart summary."""

    cart_id: uuid.UUID
    status: str
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartItemResponse]
    subtotal_inr: int
    delivery_fee_inr: int
    delivery_fee_is_estimate: bool = True
    total_inr: int
    budget: BudgetStatus
    allergen_disclaimer: str = Field(default=ALLERGEN_DISCLAIMER)


class OrderPreviewRequest(BaseModel):
    """Optional address override for POST /api/orders/preview (defaults to user's default address)."""

    address_id: uuid.UUID | None = None


class OrderAddressSnapshot(BaseModel):
    """Delivery address snapshot frozen into previews and orders."""

    id: uuid.UUID | None = None
    label: str
    recipient_name: str
    phone_number: str
    address_line: str
    city: str
    state: str
    postal_code: str
    latitude: float | None = None
    longitude: float | None = None


class OrderPreviewItem(BaseModel):
    """Item line returned in order preview."""

    dish_id: str
    dish_name: str
    restaurant_name: str
    quantity: int
    unit_price_inr: int
    line_total_inr: int


class OrderPreviewResponse(BaseModel):
    """Preview response holding a short-lived, single-use, hash-bound confirmation ID."""

    confirmation_id: str
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    restaurant_is_open: bool
    items: list[OrderPreviewItem]
    subtotal_inr: int
    delivery_fee_inr: int
    delivery_fee_is_estimate: bool = True
    total_inr: int
    delivery_address: OrderAddressSnapshot
    eta: EtaEstimate
    budget: BudgetStatus
    requires_high_value_confirmation: bool
    allergen_disclaimer: str = Field(default=ALLERGEN_DISCLAIMER)


class PlaceOrderRequest(BaseModel):
    """Strict order placement payload. Simple `{confirmed: true}` is rejected."""

    model_config = ConfigDict(extra="forbid")

    confirmation_id: str = Field(..., min_length=16, max_length=128)
    high_value_confirmed: bool = False


class OrderItemResponse(BaseModel):
    """Historical immutable order item snapshot."""

    dish_id: str
    dish_name: str
    restaurant_name: str
    quantity: int
    unit_price_inr: int
    line_total_inr: int


class OrderEventResponse(BaseModel):
    """Single auditable lifecycle event."""

    previous_status: OrderStatus | None = None
    new_status: OrderStatus
    event_description: str
    created_at: datetime


class OrderSummaryResponse(BaseModel):
    """Summary entry for GET /api/orders."""

    order_number: str
    status: OrderStatus
    restaurant_id: str
    restaurant_name: str
    item_count: int
    total_inr: int
    eta_minutes: int | None = None
    is_cancellable: bool
    created_at: datetime
    updated_at: datetime


class OrderDetailResponse(BaseModel):
    """Detailed order receipt for GET /api/orders/{order_id} and POST /api/orders/place."""

    order_number: str
    status: OrderStatus
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItemResponse]
    subtotal_inr: int
    delivery_fee_inr: int
    delivery_fee_is_estimate: bool = True
    total_inr: int
    delivery_address: OrderAddressSnapshot
    eta_minutes: int | None = None
    is_cancellable: bool
    created_at: datetime
    updated_at: datetime


class OrderTrackingResponse(BaseModel):
    """Tracking payload for GET /api/orders/{order_id}/track."""

    order_number: str
    status: OrderStatus
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItemResponse]
    total_inr: int
    eta_minutes: int | None = None
    is_cancellable: bool
    tracking_note: str = (
        "Status progression is generated by the deterministic development simulator; "
        "no real delivery personnel or GPS tracking is connected."
    )
    created_at: datetime
    events: list[OrderEventResponse]


class OrderCancelRequest(BaseModel):
    """Optional cancellation reason."""

    reason: str | None = Field(default=None, max_length=300)
