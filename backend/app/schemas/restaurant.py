"""Pydantic response schemas for restaurant endpoints.

Internal database surrogate IDs (`restaurants.id`) are intentionally NOT exposed.
Public identifiers use `restaurant_code` (e.g. 'R001'..'R120') mapped to `id`.
"""

from __future__ import annotations

from datetime import datetime, time
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import UNTRUSTED_DESCRIPTION_NOTICE


class RestaurantSummary(BaseModel):
    """Restaurant representation for paginated listing responses."""

    id: str = Field(..., description="Stable public restaurant identifier (e.g. R001).")
    name: str
    city: str
    address: str | None = Field(
        default=None, description="Street address if supplied by source dataset; null when absent."
    )
    cuisine: str
    rating: Decimal = Field(..., ge=0, le=5)
    open_hours: str | None = None
    opening_time: time | None = None
    closing_time: time | None = None
    closes_next_day: bool = False
    is_open: bool
    price_band: int = Field(..., ge=1, le=4)
    lat: float | None = None
    lng: float | None = None


class RestaurantDetail(RestaurantSummary):
    """Detailed restaurant payload including untrusted catalog description."""

    description: str = Field(
        ..., description="Untrusted external catalog description (render as plain text only)."
    )
    description_trust: str = Field(default="untrusted")
    data_trust_notice: str = Field(default=UNTRUSTED_DESCRIPTION_NOTICE)
    created_at: datetime
    updated_at: datetime
