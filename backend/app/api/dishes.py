"""Dish discovery and conservative filtering HTTP routes."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.dish import DishListResponse
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api/dishes", tags=["dishes"])

RESTAURANT_ID_PATTERN = r"^[A-Za-z0-9_-]{1,16}$"
DietaryFilter = Literal["veg", "egg", "nonveg", "jain", "unknown"]


def _get_catalog_service(
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CatalogService:
    return CatalogService(session, settings)


def _parse_allergen_exclusions(raw_values: list[str] | None) -> list[str] | None:
    """Support both repeated ?exclude_allergens=peanut&exclude_allergens=dairy and comma-separated."""
    if not raw_values:
        return None
    tokens: list[str] = []
    for item in raw_values:
        for part in item.split(","):
            cleaned = part.strip()
            if cleaned:
                tokens.append(cleaned)
    return tokens or None


@router.get(
    "",
    response_model=DishListResponse,
    summary="Search and filter dishes with conservative dietary and allergen rules",
)
def list_dishes(
    restaurant_id: Annotated[str | None, Query(pattern=RESTAURANT_ID_PATTERN)] = None,
    city: Annotated[str | None, Query(max_length=64)] = None,
    cuisine: Annotated[str | None, Query(max_length=64)] = None,
    dietary: Annotated[DietaryFilter | None, Query()] = None,
    is_vegetarian: Annotated[bool | None, Query()] = None,
    jain_friendly: Annotated[bool | None, Query()] = None,
    max_price: Annotated[int | None, Query(gt=0, le=100000)] = None,
    spice_level: Annotated[int | None, Query(ge=0, le=5)] = None,
    min_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    max_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    exclude_allergens: Annotated[list[str] | None, Query()] = None,
    only_open_restaurants: Annotated[bool, Query()] = False,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    service: CatalogService = Depends(_get_catalog_service),
) -> DishListResponse:
    """Filter dishes in PostgreSQL with pagination and strict allergen exclusions."""
    if min_spice is not None and max_spice is not None and min_spice > max_spice:
        raise HTTPException(
            status_code=422,
            detail="'min_spice' cannot be greater than 'max_spice'.",
        )
    if (lat is None) != (lng is None):
        raise HTTPException(
            status_code=422,
            detail="Both 'lat' and 'lng' must be supplied together for ETA estimation.",
        )

    parsed_exclusions = _parse_allergen_exclusions(exclude_allergens)
    return service.search_dishes(
        restaurant_code=restaurant_id,
        city=city,
        cuisine=cuisine,
        veg_type=dietary,
        is_vegetarian=is_vegetarian,
        jain_friendly=jain_friendly,
        max_price=max_price,
        spice_level=spice_level,
        min_spice=min_spice,
        max_spice=max_spice,
        exclude_allergens=parsed_exclusions,
        only_open_restaurants=only_open_restaurants,
        page=page,
        page_size=page_size,
        destination_lat=lat,
        destination_lng=lng,
    )
