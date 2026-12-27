"""Repository for parameterized, conservative SQLAlchemy dish queries."""

from __future__ import annotations

from sqlalchemy import Select, exists, func, not_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.allergen import Allergen, DishAllergen
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.utils.search import build_dish_ilike_clause, expand_food_terms, find_fuzzy_dish_names


class DishRepository:
    """Encapsulates SQL filtering and pagination against `dishes` and `dish_allergens`."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def search_dishes(
        self,
        *,
        restaurant_code: str | None = None,
        city: str | None = None,
        cuisine: str | None = None,
        query: str | None = None,
        veg_type: str | None = None,
        is_vegetarian: bool | None = None,
        jain_friendly: bool | None = None,
        max_price: int | None = None,
        spice_level: int | None = None,
        min_spice: int | None = None,
        max_spice: int | None = None,
        exclude_allergens: list[str] | None = None,
        only_available: bool = True,
        only_open_restaurants: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Dish], int]:
        """Query dishes in PostgreSQL with conservative dietary and allergen exclusion.

        Conservative rules:
        - `is_vegetarian=True` requires `dishes.is_vegetarian IS TRUE` (excludes NULL).
        - `jain_friendly=True` requires `veg_type = 'veg'`, `is_vegetarian IS TRUE`,
          and `jain_friendly IS TRUE` (excludes NULL/unknown).
        - Any `exclude_allergens` requires `allergens_known IS TRUE` AND zero matching
          rows in `dish_allergens` via `NOT EXISTS`.
        """
        filters = []

        if only_available:
            filters.append(Dish.is_available.is_(True))
        if only_open_restaurants:
            filters.append(Restaurant.is_open.is_(True))
        if restaurant_code is not None:
            filters.append(Restaurant.restaurant_code == restaurant_code.strip())
        if city is not None:
            filters.append(func.lower(Restaurant.city) == city.strip().lower())
        if cuisine is not None:
            filters.append(func.lower(Dish.cuisine) == cuisine.strip().lower())
        if veg_type is not None:
            if veg_type == "jain":
                filters.append(Dish.veg_type == "veg")
                filters.append(Dish.is_vegetarian.is_(True))
                filters.append(Dish.jain_friendly.is_(True))
            else:
                filters.append(Dish.veg_type == veg_type)
        if is_vegetarian is not None:
            filters.append(Dish.is_vegetarian.is_(is_vegetarian))
        if jain_friendly is not None:
            if jain_friendly:
                filters.append(Dish.veg_type == "veg")
                filters.append(Dish.is_vegetarian.is_(True))
                filters.append(Dish.jain_friendly.is_(True))
            else:
                filters.append(Dish.jain_friendly.is_(False))
        if max_price is not None:
            filters.append(Dish.price_inr <= max_price)
        if spice_level is not None:
            filters.append(Dish.spice_level == spice_level)
        if min_spice is not None:
            filters.append(Dish.spice_level.is_not(None))
            filters.append(Dish.spice_level >= min_spice)
        if max_spice is not None:
            filters.append(Dish.spice_level.is_not(None))
            filters.append(Dish.spice_level <= max_spice)
        if exclude_allergens:
            filters.append(Dish.allergens_known.is_(True))
            conflicting_allergen_exists = exists(
                select(1)
                .select_from(DishAllergen)
                .join(Allergen, Allergen.id == DishAllergen.allergen_id)
                .where(
                    DishAllergen.dish_id == Dish.id,
                    Allergen.code.in_(exclude_allergens),
                )
            )
            filters.append(not_(conflicting_allergen_exists))

        cleaned_query = (query or "").strip()
        if cleaned_query:
            terms = expand_food_terms(cleaned_query)
            q_clause = build_dish_ilike_clause(terms)
            if q_clause is not None:
                direct_filters = [*filters, q_clause]
                direct_count = int(
                    self._session.execute(
                        select(func.count(Dish.id))
                        .select_from(Dish)
                        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                        .where(*direct_filters)
                    ).scalar_one()
                )
                if direct_count > 0:
                    filters = direct_filters
                else:
                    rest_id_for_fuzzy = None
                    if restaurant_code is not None:
                        rest_id_for_fuzzy = self._session.execute(
                            select(Restaurant.id).where(
                                Restaurant.restaurant_code == restaurant_code.strip()
                            )
                        ).scalar_one_or_none()
                    fuzzy_names = find_fuzzy_dish_names(
                        self._session,
                        cleaned_query,
                        city=city,
                        restaurant_id=rest_id_for_fuzzy,
                    )
                    if not fuzzy_names:
                        return [], 0
                    filters.append(Dish.name.in_(fuzzy_names))

        count_stmt = (
            select(func.count(Dish.id))
            .select_from(Dish)
            .join(Restaurant, Restaurant.id == Dish.restaurant_id)
        )
        data_stmt: Select[tuple[Dish]] = (
            select(Dish)
            .join(Restaurant, Restaurant.id == Dish.restaurant_id)
            .options(joinedload(Dish.restaurant), selectinload(Dish.allergens))
        )

        if filters:
            count_stmt = count_stmt.where(*filters)
            data_stmt = data_stmt.where(*filters)

        total = int(self._session.execute(count_stmt).scalar_one())
        offset = (page - 1) * page_size
        data_stmt = (
            data_stmt.order_by(Dish.rating.desc(), Dish.price_inr.asc(), Dish.dish_code.asc())
            .offset(offset)
            .limit(page_size)
        )
        rows = list(self._session.execute(data_stmt).scalars().all())
        return rows, total
