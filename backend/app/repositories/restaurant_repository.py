"""Repository for parameterized PostgreSQL restaurant queries."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.restaurant import Restaurant


class RestaurantRepository:
    """Encapsulates all SQLAlchemy queries against the `restaurants` table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        min_rating: Decimal | None = None,
        is_open: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Restaurant], int]:
        """Return paginated restaurants and total matching count using SQL filtering."""
        filters = []
        if city is not None:
            filters.append(func.lower(Restaurant.city) == city.strip().lower())
        if cuisine is not None:
            filters.append(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
        if min_rating is not None:
            filters.append(Restaurant.rating >= min_rating)
        if is_open is not None:
            filters.append(Restaurant.is_open.is_(is_open))

        count_stmt = select(func.count(Restaurant.id))
        data_stmt: Select[tuple[Restaurant]] = select(Restaurant)

        if filters:
            count_stmt = count_stmt.where(*filters)
            data_stmt = data_stmt.where(*filters)

        total = int(self._session.execute(count_stmt).scalar_one())
        offset = (page - 1) * page_size
        data_stmt = (
            data_stmt.order_by(Restaurant.rating.desc(), Restaurant.restaurant_code.asc())
            .offset(offset)
            .limit(page_size)
        )
        rows = list(self._session.execute(data_stmt).scalars().all())
        return rows, total

    def get_by_code(self, restaurant_code: str) -> Restaurant | None:
        """Lookup a restaurant by its stable public code (e.g. 'R001')."""
        stmt = select(Restaurant).where(Restaurant.restaurant_code == restaurant_code.strip())
        return self._session.execute(stmt).scalar_one_or_none()
