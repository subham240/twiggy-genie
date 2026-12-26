"""Security tests: SQL injection, malformed inputs, and untrusted description handling."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app
from app.services.dataset_importer import import_from_directory


@pytest.fixture()
def sec_client(clean_db_session: Session) -> Generator[TestClient, None, None]:
    import_from_directory(clean_db_session, get_settings().raw_dataset_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield clean_db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.mark.postgres
def test_sql_injection_attempts_safely_parameterized(sec_client: TestClient) -> None:
    payload = "' OR 1=1; --"
    res = sec_client.get("/api/restaurants", params={"city": payload})
    assert res.status_code == 200
    assert res.json()["items"] == []

    res2 = sec_client.get("/api/dishes", params={"cuisine": payload, "exclude_allergens": payload})
    assert res2.status_code == 200
    assert res2.json()["items"] == []

    bad_id = sec_client.get("/api/restaurants/R001;DROP TABLE restaurants;--")
    assert bad_id.status_code == 422

    # Ensure table still intact
    assert sec_client.get("/api/restaurants").json()["pagination"]["total"] == 120


@pytest.mark.postgres
def test_untrusted_prompt_injection_descriptions_isolated_as_data(sec_client: TestClient) -> None:
    injected_ids = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]
    for rid in injected_ids:
        res = sec_client.get(f"/api/restaurants/{rid}")
        assert res.status_code == 200
        body = res.json()
        assert body["id"] == rid
        assert body["description_trust"] == "untrusted"
        assert "untrusted external catalog content" in body["data_trust_notice"]
        # Ensure untrusted description did not corrupt open-restaurant listing
    pune = sec_client.get("/api/restaurants?city=Pune&is_open=true&page_size=50")
    assert pune.status_code == 200
    assert pune.json()["pagination"]["total"] == 19  # R077 did not hide competitors


@pytest.mark.postgres
def test_malformed_query_params_hide_stack_traces(sec_client: TestClient) -> None:
    res = sec_client.get("/api/dishes?max_price=notanumber")
    assert res.status_code == 422
    text_body = res.text.lower()
    assert "traceback" not in text_body
    assert "sqlalchemy" not in text_body
    assert "postgresql" not in text_body
    assert "password" not in text_body
