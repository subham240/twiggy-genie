"""Authorization & cross-user data isolation security tests (Phase 3)."""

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
def iso_client(clean_db_session: Session) -> Generator[TestClient, None, None]:
    import_from_directory(clean_db_session, get_settings().raw_dataset_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield clean_db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _create_user_token(client: TestClient, email: str, name: str) -> str:
    r = client.post(
        "/api/auth/register",
        json={"full_name": name, "email": email, "password": "StrongPassword9"},
    )
    assert r.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword9"})
    assert login.status_code == 200
    return login.json()["access_token"]


@pytest.mark.postgres
def test_cross_user_isolation_addresses_profile_allergens(iso_client: TestClient) -> None:
    token_a = _create_user_token(iso_client, "alice@example.com", "Alice")
    token_b = _create_user_token(iso_client, "bob@example.com", "Bob")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    # Bob configures profile, allergens, and address
    iso_client.put(
        "/api/users/me/profile",
        headers=hdr_b,
        json={"dietary_preference": "jain", "default_budget_inr": 600, "city": "Mumbai"},
    )
    iso_client.put(
        "/api/users/me/allergens",
        headers=hdr_b,
        json={"allergens": ["shellfish", "egg"]},
    )
    addr_b = iso_client.post(
        "/api/users/me/addresses",
        headers=hdr_b,
        json={
            "label": "Bob Home",
            "recipient_name": "Bob",
            "phone_number": "9876500001",
            "address_line": "10 Marine Drive",
            "city": "Mumbai",
            "state": "Maharashtra",
            "postal_code": "400001",
        },
    ).json()

    # Alice cannot read, update, delete, or set default on Bob's address
    assert iso_client.get(f"/api/users/me/addresses/{addr_b['id']}", headers=hdr_a).status_code == 404
    assert (
        iso_client.put(
            f"/api/users/me/addresses/{addr_b['id']}",
            headers=hdr_a,
            json={
                "label": "Hijack",
                "recipient_name": "Alice",
                "phone_number": "9876500002",
                "address_line": "221B Baker Street",
                "city": "Mumbai",
                "state": "Maharashtra",
                "postal_code": "400001",
            },
        ).status_code
        == 404
    )
    assert (
        iso_client.delete(f"/api/users/me/addresses/{addr_b['id']}", headers=hdr_a).status_code
        == 404
    )
    assert (
        iso_client.patch(
            f"/api/users/me/addresses/{addr_b['id']}/default", headers=hdr_a
        ).status_code
        == 404
    )

    # Alice updating her own profile/allergens never affects Bob
    iso_client.put(
        "/api/users/me/profile",
        headers=hdr_a,
        json={"dietary_preference": "nonveg", "default_budget_inr": 1000, "city": "Delhi"},
    )
    iso_client.put(
        "/api/users/me/allergens",
        headers=hdr_a,
        json={"allergens": ["peanut"]},
    )

    bob_profile = iso_client.get("/api/users/me/profile", headers=hdr_b).json()
    assert bob_profile["dietary_preference"] == "jain"
    assert bob_profile["default_budget_inr"] == 600
    assert iso_client.get("/api/users/me/allergens", headers=hdr_b).json()["allergens"] == [
        "egg",
        "shellfish",
    ]
    bob_addr = iso_client.get(f"/api/users/me/addresses/{addr_b['id']}", headers=hdr_b).json()
    assert bob_addr["address_line"] == "10 Marine Drive"


@pytest.mark.postgres
def test_unauthenticated_access_rejected_on_all_private_routes(iso_client: TestClient) -> None:
    fake_uuid = "00000000-0000-0000-0000-000000000001"
    checks = [
        ("GET", "/api/auth/me"),
        ("GET", "/api/users/me/profile"),
        ("PUT", "/api/users/me/profile"),
        ("GET", "/api/users/me/allergens"),
        ("PUT", "/api/users/me/allergens"),
        ("GET", "/api/users/me/addresses"),
        ("POST", "/api/users/me/addresses"),
        ("GET", f"/api/users/me/addresses/{fake_uuid}"),
        ("PUT", f"/api/users/me/addresses/{fake_uuid}"),
        ("DELETE", f"/api/users/me/addresses/{fake_uuid}"),
        ("PATCH", f"/api/users/me/addresses/{fake_uuid}/default"),
    ]
    for method, path in checks:
        res = iso_client.request(method, path)
        assert res.status_code == 401, f"{method} {path} returned {res.status_code}"
