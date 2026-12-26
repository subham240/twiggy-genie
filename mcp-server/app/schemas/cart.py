"""Typed MCP schemas for cart tools (`add_to_cart`, `view_cart`)."""

from __future__ import annotations

from pydantic import BaseModel


class CartBudgetInfo(BaseModel):
    default_budget_inr: int | None = None
    total_inr: int
    within_budget: bool
    budget_difference_inr: int | None = None
    budget_warning: str | None = None
    high_value_threshold_inr: int
    requires_high_value_confirmation: bool
    high_value_warning: str | None = None


class CartLineItem(BaseModel):
    item_id: str
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    quantity: int
    unit_price_inr: int
    line_total_inr: int
    veg_type: str
    allergens: list[str]


class CartOutput(BaseModel):
    cart_id: str
    status: str
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartLineItem]
    subtotal_inr: int
    delivery_fee_inr: int
    delivery_fee_is_estimate: bool = True
    total_inr: int
    budget: CartBudgetInfo
    allergen_disclaimer: str
