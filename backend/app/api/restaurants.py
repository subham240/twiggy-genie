"""Restaurant discovery and menu HTTP routes."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.dish import MenuResponse
from app.schemas.restaurant import RestaurantDetail, RestaurantSummary
from app.services.catalog_service import CatalogService, ResourceNotFoundError

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])

RESTAURANT_ID_PATTERN = r"^[A-Za-z0-9_-]{1,16}$"


def _get_catalog_service(
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CatalogService:
    return CatalogService(session, settings)


@router.get(
    "",
    response_model=PaginatedResponse[RestaurantSummary],
    summary="List restaurants with filtering and pagination",
)
def list_restaurants(
    city: Annotated[str | None, Query(max_length=64)] = None,
    cuisine: Annotated[str | None, Query(max_length=64)] = None,
    min_rating: Annotated[Decimal | None, Query(ge=0, le=5)] = None,
    is_open: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    service: CatalogService = Depends(_get_catalog_service),
) -> PaginatedResponse[RestaurantSummary]:
    """Return a paginated list of restaurants filtered directly in PostgreSQL."""
    return service.list_restaurants(
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        is_open=is_open,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{restaurant_id}",
    response_model=RestaurantDetail,
    summary="Get restaurant details",
)
def get_restaurant(
    restaurant_id: Annotated[str, Path(pattern=RESTAURANT_ID_PATTERN)],
    service: CatalogService = Depends(_get_catalog_service),
) -> RestaurantDetail:
    """Return details for a single restaurant by its public identifier (e.g. R001)."""
    try:
        return service.get_restaurant(restaurant_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/{restaurant_id}/menu",
    response_model=MenuResponse,
    summary="Get paginated restaurant menu",
)
def get_restaurant_menu(
    restaurant_id: Annotated[str, Path(pattern=RESTAURANT_ID_PATTERN)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
    service: CatalogService = Depends(_get_catalog_service),
) -> MenuResponse:
    """Return available dishes belonging to the restaurant, with optional ETA coordinates."""
    if (lat is None) != (lng is None):
        raise HTTPException(
            status_code=422,
            detail="Both 'lat' and 'lng' must be supplied together for ETA estimation.",
        )
    try:
        return service.get_restaurant_menu(
            restaurant_id,
            page=page,
            page_size=page_size,
            destination_lat=lat,
            destination_lng=lng,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
