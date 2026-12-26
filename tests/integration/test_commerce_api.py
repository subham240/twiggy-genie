"""Integration tests for Restaurant, Menu, and Dish Commerce APIs on PostgreSQL."""

from __future__ import annotations

from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app
from app.models import Allergen, Dish, Restaurant
from app.services.dataset_importer import import_from_directory


@pytest.fixture()
def seeded_client(clean_db_session: Session) -> Generator[TestClient, None, None]:
    """Seed isolated test DB from v1 dataset and wire FastAPI get_db override."""
    import_from_directory(clean_db_session, get_settings().raw_dataset_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield clean_db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.mark.postgres
def test_list_restaurants_pagination_and_filters(seeded_client: TestClient) -> None:
    res = seeded_client.get("/api/restaurants?city=Bengaluru&page=1&page_size=5")
    assert res.status_code == 200
    body = res.json()
    assert len(body["items"]) == 5
    assert body["pagination"]["total"] == 20
    assert body["pagination"]["total_pages"] == 4
    assert body["pagination"]["has_next"] is True
    assert body["pagination"]["has_prev"] is False
    for item in body["items"]:
        assert item["city"] == "Bengaluru"
        assert item["id"].startswith("R")
        assert "restaurant_code" not in item  # no duplicate internal field exposure

    closed = seeded_client.get("/api/restaurants?is_open=false&page_size=50")
    assert closed.status_code == 200
    assert closed.json()["pagination"]["total"] == 9

    empty = seeded_client.get("/api/restaurants?city=Hyderabad&cuisine=Chinese")
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["pagination"]["total"] == 0


@pytest.mark.postgres
def test_get_restaurant_detail_and_404(seeded_client: TestClient) -> None:
    res = seeded_client.get("/api/restaurants/R001")
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "R001"
    assert data["description_trust"] == "untrusted"
    assert "data_trust_notice" in data

    missing = seeded_client.get("/api/restaurants/R999")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "HTTP_404"


@pytest.mark.postgres
def test_get_restaurant_menu_and_eta(seeded_client: TestClient) -> None:
    res = seeded_client.get("/api/restaurants/R001/menu?page=1&page_size=10")
    assert res.status_code == 200
    body = res.json()
    assert body["restaurant_id"] == "R001"
    assert len(body["items"]) == 10
    assert body["pagination"]["total"] == 25
    assert body["items"][0]["eta"] is None

    with_eta = seeded_client.get(
        "/api/restaurants/R001/menu?page=1&page_size=5&lat=12.9716&lng=77.5946"
    )
    assert with_eta.status_code == 200
    eta = with_eta.json()["items"][0]["eta"]
    assert eta is not None
    assert eta["method"] == "haversine_estimate"
    assert eta["eta_minutes"] >= eta["prep_minutes"]


@pytest.mark.postgres
def test_dish_filters_including_zero_spice_and_allergens(seeded_client: TestClient) -> None:
    zero_spice = seeded_client.get("/api/dishes?spice_level=0&page_size=5")
    assert zero_spice.status_code == 200
    assert zero_spice.json()["pagination"]["total"] == 430

    jain = seeded_client.get("/api/dishes?jain_friendly=true&page_size=10")
    assert jain.status_code == 200
    assert jain.json()["pagination"]["total"] == 768
    for dish in jain.json()["items"]:
        assert dish["veg_type"] == "veg"
        assert dish["is_vegetarian"] is True
        assert dish["jain_friendly"] is True

    no_peanut_dairy = seeded_client.get(
        "/api/dishes?city=Bengaluru&dietary=veg&exclude_allergens=peanut,dairy&max_price=300&only_open_restaurants=true&page_size=50"
    )
    assert no_peanut_dairy.status_code == 200
    items = no_peanut_dairy.json()["items"]
    assert len(items) > 0
    for dish in items:
        assert dish["restaurant_city"] == "Bengaluru"
        assert dish["restaurant_is_open"] is True
        assert dish["veg_type"] == "veg"
        assert dish["price_inr"] <= 300
        assert "peanut" not in dish["allergens"]
        assert "dairy" not in dish["allergens"]
        assert dish["allergens_known"] is True


@pytest.mark.postgres
def test_conservative_filtering_excludes_unknown_diet_and_allergens(
    clean_db_session: Session,
) -> None:
    rest = Restaurant(
        restaurant_code="RU99",
        name="Unknown Test Rest",
        city="Pune",
        cuisine="Healthy",
        rating=Decimal("4.2"),
        is_open=True,
        price_band=2,
    )
    clean_db_session.add(rest)
    clean_db_session.flush()
    clean_db_session.add(
        Dish(
            restaurant_id=rest.id,
            dish_code="DU001",
            name="Unverified Salad",
            price_inr=200,
            cuisine="Healthy",
            veg_type="unknown",
            is_vegetarian=None,
            jain_friendly=None,
            spice_level=None,
            prep_minutes=12,
            rating=Decimal("4.0"),
            allergens_known=False,
            is_available=True,
        )
    )
    clean_db_session.add(Allergen(code="peanut", display_name="Peanut"))
    clean_db_session.flush()

    def _override_get_db() -> Generator[Session, None, None]:
        yield clean_db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        client = TestClient(app)
        assert client.get("/api/dishes?is_vegetarian=true").json()["pagination"]["total"] == 0
        assert client.get("/api/dishes?jain_friendly=true").json()["pagination"]["total"] == 0
        assert (
            client.get("/api/dishes?exclude_allergens=peanut").json()["pagination"]["total"] == 0
        )
        # Unfiltered query still sees the dish transparently
        assert client.get("/api/dishes").json()["pagination"]["total"] == 1
    finally:
        app.dependency_overrides.clear()


@pytest.mark.postgres
def test_invalid_query_params_and_openapi_docs(seeded_client: TestClient) -> None:
    assert seeded_client.get("/api/dishes?spice_level=6").status_code == 422
    assert seeded_client.get("/api/dishes?min_spice=4&max_spice=1").status_code == 422
    assert seeded_client.get("/api/dishes?lat=12.9").status_code == 422
    assert seeded_client.get("/api/restaurants?min_rating=5.5").status_code == 422
    assert seeded_client.get("/api/restaurants?page=0").status_code == 422
    assert seeded_client.get("/api/restaurants?page_size=500").status_code == 422

    docs_res = seeded_client.get("/docs")
    assert docs_res.status_code == 200
    openapi = seeded_client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/health" in paths
    assert "/api/restaurants" in paths
    assert "/api/restaurants/{restaurant_id}" in paths
    assert "/api/restaurants/{restaurant_id}/menu" in paths
    assert "/api/dishes" in paths
