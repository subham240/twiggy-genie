"""Catalog service separating HTTP routing from repository queries and ETA estimation."""

from __future__ import annotations

import math
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.repositories.dish_repository import DishRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.dish import DishItem, DishListResponse, EtaEstimate, MenuResponse
from app.schemas.restaurant import RestaurantDetail, RestaurantSummary
from app.services.eta_service import EtaService
from app.utils.normalization import normalize_allergen_list


class ResourceNotFoundError(Exception):
    """Raised when a requested public restaurant or dish identifier does not exist."""


def _build_pagination(page: int, page_size: int, total: int) -> PaginationMeta:
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return PaginationMeta(
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_prev=page > 1,
    )


def _to_restaurant_summary(model: Restaurant) -> RestaurantSummary:
    return RestaurantSummary(
        id=model.restaurant_code,
        name=model.name,
        city=model.city,
        address=model.address,
        cuisine=model.cuisine,
        rating=model.rating,
        open_hours=model.open_hours,
        opening_time=model.opening_time,
        closing_time=model.closing_time,
        closes_next_day=model.closes_next_day,
        is_open=model.is_open,
        price_band=model.price_band,
        lat=model.lat,
        lng=model.lng,
    )


def _to_restaurant_detail(model: Restaurant) -> RestaurantDetail:
    return RestaurantDetail(
        id=model.restaurant_code,
        name=model.name,
        city=model.city,
        address=model.address,
        cuisine=model.cuisine,
        rating=model.rating,
        open_hours=model.open_hours,
        opening_time=model.opening_time,
        closing_time=model.closing_time,
        closes_next_day=model.closes_next_day,
        is_open=model.is_open,
        price_band=model.price_band,
        lat=model.lat,
        lng=model.lng,
        description=model.description,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _to_dish_item(
    model: Dish,
    *,
    eta_service: EtaService,
    destination_lat: float | None = None,
    destination_lng: float | None = None,
) -> DishItem:
    eta_schema: EtaEstimate | None = None
    if destination_lat is not None and destination_lng is not None:
        eta = eta_service.estimate(
            prep_minutes=model.prep_minutes,
            restaurant_lat=model.restaurant.lat,
            restaurant_lng=model.restaurant.lng,
            destination_lat=destination_lat,
            destination_lng=destination_lng,
        )
        eta_schema = EtaEstimate(
            prep_minutes=eta.prep_minutes,
            distance_km=eta.distance_km,
            travel_minutes=eta.travel_minutes,
            buffer_minutes=eta.buffer_minutes,
            eta_minutes=eta.eta_minutes,
            method=eta.method,
        )

    return DishItem(
        id=model.dish_code,
        restaurant_id=model.restaurant.restaurant_code,
        restaurant_name=model.restaurant.name,
        restaurant_city=model.restaurant.city,
        restaurant_is_open=model.restaurant.is_open,
        name=model.name,
        description=model.description,
        price_inr=model.price_inr,
        cuisine=model.cuisine,
        veg_type=model.veg_type,
        is_vegetarian=model.is_vegetarian,
        jain_friendly=model.jain_friendly,
        spice_level=model.spice_level,
        allergens=[allergen.code for allergen in model.allergens],
        allergens_known=model.allergens_known,
        prep_minutes=model.prep_minutes,
        rating=model.rating,
        is_available=model.is_available,
        eta=eta_schema,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class CatalogService:
    """Orchestrates restaurant discovery, menu retrieval, dish search, and ETA estimates."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self._restaurants = RestaurantRepository(session)
        self._dishes = DishRepository(session)
        self._eta = EtaService(settings)

    def list_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        min_rating: Decimal | None = None,
        is_open: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[RestaurantSummary]:
        rows, total = self._restaurants.list_restaurants(
            city=city,
            cuisine=cuisine,
            min_rating=min_rating,
            is_open=is_open,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse(
            items=[_to_restaurant_summary(r) for r in rows],
            pagination=_build_pagination(page, page_size, total),
        )

    def get_restaurant(self, restaurant_code: str) -> RestaurantDetail:
        restaurant = self._restaurants.get_by_code(restaurant_code)
        if restaurant is None:
            raise ResourceNotFoundError(f"Restaurant '{restaurant_code}' not found.")
        return _to_restaurant_detail(restaurant)

    def get_restaurant_menu(
        self,
        restaurant_code: str,
        *,
        page: int = 1,
        page_size: int = 25,
        destination_lat: float | None = None,
        destination_lng: float | None = None,
    ) -> MenuResponse:
        restaurant = self._restaurants.get_by_code(restaurant_code)
        if restaurant is None:
            raise ResourceNotFoundError(f"Restaurant '{restaurant_code}' not found.")
        rows, total = self._dishes.search_dishes(
            restaurant_code=restaurant.restaurant_code,
            only_available=True,
            page=page,
            page_size=page_size,
        )
        return MenuResponse(
            restaurant_id=restaurant.restaurant_code,
            restaurant_name=restaurant.name,
            restaurant_city=restaurant.city,
            restaurant_is_open=restaurant.is_open,
            open_hours=restaurant.open_hours,
            items=[
                _to_dish_item(
                    d,
                    eta_service=self._eta,
                    destination_lat=destination_lat,
                    destination_lng=destination_lng,
                )
                for d in rows
            ],
            pagination=_build_pagination(page, page_size, total),
        )

    def search_dishes(
        self,
        *,
        restaurant_code: str | None = None,
        city: str | None = None,
        cuisine: str | None = None,
        veg_type: str | None = None,
        is_vegetarian: bool | None = None,
        jain_friendly: bool | None = None,
        max_price: int | None = None,
        spice_level: int | None = None,
        min_spice: int | None = None,
        max_spice: int | None = None,
        exclude_allergens: list[str] | None = None,
        only_open_restaurants: bool = False,
        page: int = 1,
        page_size: int = 20,
        destination_lat: float | None = None,
        destination_lng: float | None = None,
    ) -> DishListResponse:
        normalized_exclusions = (
            normalize_allergen_list(exclude_allergens) if exclude_allergens else None
        )
        rows, total = self._dishes.search_dishes(
            restaurant_code=restaurant_code,
            city=city,
            cuisine=cuisine,
            veg_type=veg_type,
            is_vegetarian=is_vegetarian,
            jain_friendly=jain_friendly,
            max_price=max_price,
            spice_level=spice_level,
            min_spice=min_spice,
            max_spice=max_spice,
            exclude_allergens=normalized_exclusions,
            only_available=True,
            only_open_restaurants=only_open_restaurants,
            page=page,
            page_size=page_size,
        )
        return DishListResponse(
            items=[
                _to_dish_item(
                    d,
                    eta_service=self._eta,
                    destination_lat=destination_lat,
                    destination_lng=destination_lng,
                )
                for d in rows
            ],
            pagination=_build_pagination(page, page_size, total),
        )
