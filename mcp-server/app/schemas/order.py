"""Typed MCP schemas for order tools (`preview_order`, `place_order`, `track_order`, `cancel_order`)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class PreviewOrderOutput(BaseModel):
    confirmation_id: str
    expires_at: str
    restaurant_id: str
    restaurant_name: str
    restaurant_is_open: bool
    items: list[dict[str, Any]]
    subtotal_inr: int
    delivery_fee_inr: int
    delivery_fee_is_estimate: bool = True
    total_inr: int
    delivery_address: dict[str, Any]
    eta: dict[str, Any]
    budget: dict[str, Any]
    requires_high_value_confirmation: bool
    allergen_disclaimer: str


class PlaceOrderOutput(BaseModel):
    order_number: str
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[dict[str, Any]]
    subtotal_inr: int
    delivery_fee_inr: int
    total_inr: int
    eta_minutes: int | None = None
    is_cancellable: bool
    created_at: str


class TrackOrderOutput(BaseModel):
    order_number: str
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[dict[str, Any]]
    total_inr: int
    eta_minutes: int | None = None
    is_cancellable: bool
    tracking_note: str
    created_at: str
    events: list[dict[str, Any]]


class CancelOrderOutput(BaseModel):
    order_number: str
    status: str
    restaurant_id: str
    restaurant_name: str
    total_inr: int
    is_cancellable: bool
    updated_at: str
