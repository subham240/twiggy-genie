"""Deterministic delivery fee policy, budget checks, and cart confirmation hashing."""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from app.core.config import Settings
from app.schemas.commerce import BudgetStatus


def calculate_delivery_fee(subtotal_inr: int, settings: Settings) -> int:
    """Configurable development delivery fee estimate (₹0 when cart empty or >= threshold)."""
    if subtotal_inr <= 0:
        return 0
    if (
        settings.free_delivery_threshold_inr > 0
        and subtotal_inr >= settings.free_delivery_threshold_inr
    ):
        return 0
    return settings.delivery_fee_flat_inr


def evaluate_budget(
    *,
    total_inr: int,
    default_budget_inr: int | None,
    settings: Settings,
) -> BudgetStatus:
    """Check user default budget (warning) and mandatory > ₹2,000 confirmation rule."""
    within_budget = True
    diff: int | None = None
    warning: str | None = None
    if default_budget_inr is not None:
        diff = total_inr - default_budget_inr
        if total_inr > default_budget_inr:
            within_budget = False
            warning = (
                f"Cart total ₹{total_inr} exceeds your default budget of "
                f"₹{default_budget_inr} by ₹{diff}."
            )

    requires_high_value = total_inr > settings.high_value_order_threshold_inr
    high_value_warning: str | None = None
    if requires_high_value:
        high_value_warning = (
            f"Order total ₹{total_inr} exceeds ₹{settings.high_value_order_threshold_inr}. "
            "Explicit additional confirmation is required before placing this order."
        )

    return BudgetStatus(
        default_budget_inr=default_budget_inr,
        total_inr=total_inr,
        within_budget=within_budget,
        budget_difference_inr=diff,
        budget_warning=warning,
        high_value_threshold_inr=settings.high_value_order_threshold_inr,
        requires_high_value_confirmation=requires_high_value,
        high_value_warning=high_value_warning,
    )


def compute_cart_hash(
    *,
    cart_id: uuid.UUID,
    address_id: uuid.UUID,
    address_fingerprint: str,
    items: list[tuple[str, int, int]],
    subtotal_inr: int,
    delivery_fee_inr: int,
    total_inr: int,
) -> str:
    """Compute canonical SHA-256 hash over cart items, authoritative prices, address content, and totals."""
    payload: dict[str, Any] = {
        "cart_id": str(cart_id),
        "address_id": str(address_id),
        "address_fingerprint": address_fingerprint,
        "items": sorted(
            [
                {"dish_code": code, "quantity": qty, "unit_price_inr": price}
                for code, qty, price in items
            ],
            key=lambda x: x["dish_code"],
        ),
        "subtotal_inr": subtotal_inr,
        "delivery_fee_inr": delivery_fee_inr,
        "total_inr": total_inr,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def compute_address_fingerprint(snapshot_json: str) -> str:
    """Hash canonical address fields so editing the same address row invalidates previews."""
    return hashlib.sha256(snapshot_json.encode("utf-8")).hexdigest()
