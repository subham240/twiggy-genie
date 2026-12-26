"""Pydantic response schemas for dish endpoints.

Internal database surrogate IDs (`dishes.id`, `restaurants.id`) are NOT exposed.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import ALLERGEN_DISCLAIMER, PaginationMeta


class EtaEstimate(BaseModel):
    """Deterministic ETA estimate returned when ETA calculation is requested."""

    prep_minutes: int = Field(..., ge=1)
    distance_km: float | None = Field(
        default=None, description="Estimated road distance in km; null when coordinates absent."
    )
    travel_minutes: int | None = Field(
        default=None, description="Estimated travel time in minutes; null when coordinates absent."
    )
    buffer_minutes: int | None = None
    eta_minutes: int | None = Field(
        default=None, description="Total estimated delivery time in minutes; null when coords absent."
    )
    method: str = Field(..., description="'haversine_estimate' or 'prep_only_missing_coordinates'.")


class DishItem(BaseModel):
    """Public dish representation preserving canonical source identifier."""

    id: str = Field(..., description="Stable public dish identifier (e.g. D0001).")
    restaurant_id: str = Field(..., description="Parent public restaurant identifier (e.g. R001).")
    restaurant_name: str
    restaurant_city: str
    restaurant_is_open: bool
    name: str
    description: str | None = None
    price_inr: int = Field(..., gt=0)
    cuisine: str
    veg_type: str = Field(..., description="Normalized dietary classification: veg|egg|nonveg|unknown.")
    is_vegetarian: bool | None = None
    jain_friendly: bool | None = None
    spice_level: int | None = Field(default=None, ge=0, le=5)
    allergens: list[str]
    allergens_known: bool
    prep_minutes: int = Field(..., gt=0)
    rating: Decimal = Field(..., ge=0, le=5)
    is_available: bool
    eta: EtaEstimate | None = None
    created_at: datetime
    updated_at: datetime


class DishListResponse(BaseModel):
    """Paginated dish list response with informational allergen disclaimer."""

    items: list[DishItem]
    pagination: PaginationMeta
    allergen_disclaimer: str = Field(default=ALLERGEN_DISCLAIMER)


class MenuResponse(BaseModel):
    """Paginated restaurant menu response using strongly typed DishItem entries."""

    restaurant_id: str
    restaurant_name: str
    restaurant_city: str
    restaurant_is_open: bool
    open_hours: str | None = None
    items: list[DishItem]
    pagination: PaginationMeta
    allergen_disclaimer: str = Field(default=ALLERGEN_DISCLAIMER)
