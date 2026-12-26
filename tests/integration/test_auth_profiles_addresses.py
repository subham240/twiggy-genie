"""Integration tests for auth, profiles, allergens, addresses, and evaluator token API."""

from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.models import Allergen, User
from app.services.dataset_importer import import_from_directory


@pytest.fixture()
def auth_client(clean_db_session: Session) -> Generator[TestClient, None, None]:
    """Provide FastAPI client with seeded catalog/allergens on isolated PostgreSQL test DB."""
    import_from_directory(clean_db_session, get_settings().raw_dataset_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield clean_db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _register_and_login(
    client: TestClient,
    *,
    name: str = "Priya Nair",
    email: str = "Priya@Example.COM ",
    password: str = "SafePass123",
) -> tuple[dict, str]:
    reg = client.post(
        "/api/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201, reg.text
    user_data = reg.json()
    login = client.post(
        "/api/auth/login",
        json={"email": email.strip().lower(), "password": password},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return user_data, token


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.postgres
def test_register_login_and_me_flow(auth_client: TestClient, clean_db_session: Session) -> None:
    user_data, token = _register_and_login(auth_client)
    assert user_data["email"] == "priya@example.com"  # normalized
    assert "password" not in user_data
    assert "password_hash" not in user_data

    # Verify DB stored Argon2id hash (never plaintext)
    db_user = clean_db_session.execute(
        select(User).where(User.email == "priya@example.com")
    ).scalar_one()
    assert db_user.password_hash.startswith("$argon2id$")
    assert "SafePass123" not in db_user.password_hash

    me = auth_client.get("/api/auth/me", headers=_auth_header(token))
    assert me.status_code == 200
    assert me.json()["email"] == "priya@example.com"
    assert "password_hash" not in me.json()

    # Duplicate registration rejected
    dup = auth_client.post(
        "/api/auth/register",
        json={"full_name": "Dup", "email": "priya@example.com", "password": "SafePass123"},
    )
    assert dup.status_code == 409


@pytest.mark.postgres
def test_register_validation_and_failed_login(auth_client: TestClient) -> None:
    bad_email = auth_client.post(
        "/api/auth/register",
        json={"full_name": "Bad", "email": "not-an-email", "password": "SafePass123"},
    )
    assert bad_email.status_code == 422

    weak_pw = auth_client.post(
        "/api/auth/register",
        json={"full_name": "Weak", "email": "weak@example.com", "password": "short"},
    )
    assert weak_pw.status_code == 422

    no_digit_pw = auth_client.post(
        "/api/auth/register",
        json={"full_name": "NoNum", "email": "nonum@example.com", "password": "OnlyLettersHere"},
    )
    assert no_digit_pw.status_code == 422

    _register_and_login(auth_client, email="real@example.com", password="SafePass123")
    wrong_pw = auth_client.post(
        "/api/auth/login",
        json={"email": "real@example.com", "password": "WrongPassword1"},
    )
    unknown_email = auth_client.post(
        "/api/auth/login",
        json={"email": "missing@example.com", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    # Generic error message avoids email enumeration
    assert wrong_pw.json()["error"]["message"] == unknown_email.json()["error"]["message"]


@pytest.mark.postgres
def test_jwt_expired_malformed_and_inactive_user(
    auth_client: TestClient, clean_db_session: Session
) -> None:
    user_data, _token = _register_and_login(auth_client, email="tok@example.com")
    db_user = clean_db_session.execute(
        select(User).where(User.email == "tok@example.com")
    ).scalar_one()
    settings = get_settings()

    expired_token, _ = create_access_token(
        subject_user_id=db_user.id,
        settings=settings,
        expires_delta=timedelta(seconds=-10),
    )
    assert auth_client.get("/api/auth/me", headers=_auth_header(expired_token)).status_code == 401
    assert auth_client.get("/api/auth/me", headers=_auth_header("not.a.jwt")).status_code == 401
    assert auth_client.get("/api/auth/me").status_code == 401

    # Deactivate account
    db_user.is_active = False
    clean_db_session.flush()
    fresh_token, _ = create_access_token(subject_user_id=db_user.id, settings=settings)
    assert auth_client.get("/api/auth/me", headers=_auth_header(fresh_token)).status_code == 403
    login_inactive = auth_client.post(
        "/api/auth/login",
        json={"email": "tok@example.com", "password": "SafePass123"},
    )
    assert login_inactive.status_code == 403


@pytest.mark.postgres
def test_profile_all_four_diets_and_validation(auth_client: TestClient) -> None:
    _user, token = _register_and_login(auth_client, email="diet@example.com")
    headers = _auth_header(token)

    initial = auth_client.get("/api/users/me/profile", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["dietary_preference"] == "veg"

    for diet in ("veg", "nonveg", "jain", "eggetarian"):
        upd = auth_client.put(
            "/api/users/me/profile",
            headers=headers,
            json={"dietary_preference": diet, "default_budget_inr": 450, "city": "Bengaluru"},
        )
        assert upd.status_code == 200, upd.text
        assert upd.json()["dietary_preference"] == diet
        assert upd.json()["default_budget_inr"] == 450
        assert upd.json()["city"] == "Bengaluru"

    bad_diet = auth_client.put(
        "/api/users/me/profile",
        headers=headers,
        json={"dietary_preference": "carnivore", "default_budget_inr": 450},
    )
    assert bad_diet.status_code == 422

    bad_budget = auth_client.put(
        "/api/users/me/profile",
        headers=headers,
        json={"dietary_preference": "veg", "default_budget_inr": -100},
    )
    assert bad_budget.status_code == 422

    huge_budget = auth_client.put(
        "/api/users/me/profile",
        headers=headers,
        json={"dietary_preference": "veg", "default_budget_inr": 99_999_999},
    )
    assert huge_budget.status_code == 422


@pytest.mark.postgres
def test_allergen_preferences_and_unknown_rejection(
    auth_client: TestClient, clean_db_session: Session
) -> None:
    _u1, t1 = _register_and_login(auth_client, email="a1@example.com")
    _u2, t2 = _register_and_login(auth_client, email="a2@example.com")

    # Add with duplicates and mixed case -> deduplicated & normalized
    put1 = auth_client.put(
        "/api/users/me/allergens",
        headers=_auth_header(t1),
        json={"allergens": ["Peanut", "peanut", "Tree Nut", "dairy"]},
    )
    assert put1.status_code == 200
    assert put1.json()["allergens"] == ["dairy", "peanut", "tree_nut"]

    # User 2 unaffected
    put2 = auth_client.put(
        "/api/users/me/allergens",
        headers=_auth_header(t2),
        json={"allergens": ["shellfish"]},
    )
    assert put2.status_code == 200
    assert put2.json()["allergens"] == ["shellfish"]
    assert auth_client.get("/api/users/me/allergens", headers=_auth_header(t1)).json()[
        "allergens"
    ] == ["dairy", "peanut", "tree_nut"]

    # Replace existing list
    repl = auth_client.put(
        "/api/users/me/allergens",
        headers=_auth_header(t1),
        json={"allergens": ["soy"]},
    )
    assert repl.status_code == 200
    assert repl.json()["allergens"] == ["soy"]

    # Unknown allergen explicitly rejected
    bad = auth_client.put(
        "/api/users/me/allergens",
        headers=_auth_header(t1),
        json={"allergens": ["kryptonite"]},
    )
    assert bad.status_code == 422
    assert "kryptonite" in bad.json()["error"]["message"].lower()

    # Canonical allergen catalog not duplicated
    assert clean_db_session.execute(select(func.count(Allergen.id))).scalar_one() == 7


@pytest.mark.postgres
def test_address_crud_default_management_and_validation(auth_client: TestClient) -> None:
    _user, token = _register_and_login(auth_client, email="addr@example.com")
    headers = _auth_header(token)

    a1_res = auth_client.post(
        "/api/users/me/addresses",
        headers=headers,
        json={
            "label": "Home",
            "recipient_name": "Priya Nair",
            "phone_number": "9876543210",
            "address_line": "12 MG Road, Indiranagar",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560038",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    )
    assert a1_res.status_code == 201, a1_res.text
    a1 = a1_res.json()
    assert a1["is_default"] is True  # first address auto-default
    assert a1["phone_number"] == "+919876543210"

    a2_res = auth_client.post(
        "/api/users/me/addresses",
        headers=headers,
        json={
            "label": "Office",
            "recipient_name": "Priya Nair",
            "phone_number": "+91 98765 11111",
            "address_line": "44 Outer Ring Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560103",
            "is_default": True,
        },
    )
    assert a2_res.status_code == 201, a2_res.text
    a2 = a2_res.json()
    assert a2["is_default"] is True

    listing = auth_client.get("/api/users/me/addresses", headers=headers).json()
    assert len(listing) == 2
    assert sum(1 for a in listing if a["is_default"]) == 1

    # Switch default back via PATCH
    sw = auth_client.patch(f"/api/users/me/addresses/{a1['id']}/default", headers=headers)
    assert sw.status_code == 200
    assert sw.json()["is_default"] is True

    # Update address
    upd = auth_client.put(
        f"/api/users/me/addresses/{a2['id']}",
        headers=headers,
        json={
            "label": "HQ",
            "recipient_name": "Priya Nair",
            "phone_number": "9876511111",
            "address_line": "55 Outer Ring Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560103",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["label"] == "HQ"

    # Deleting default safely promotes remaining address
    del_res = auth_client.delete(f"/api/users/me/addresses/{a1['id']}", headers=headers)
    assert del_res.status_code == 204
    remaining = auth_client.get("/api/users/me/addresses", headers=headers).json()
    assert len(remaining) == 1
    assert remaining[0]["id"] == a2["id"]
    assert remaining[0]["is_default"] is True

    # Validation: invalid PIN & phone
    bad_pin = auth_client.post(
        "/api/users/me/addresses",
        headers=headers,
        json={
            "label": "Bad",
            "recipient_name": "Test",
            "phone_number": "9876543210",
            "address_line": "123 Street Lane",
            "city": "Pune",
            "state": "Maharashtra",
            "postal_code": "00123",
        },
    )
    assert bad_pin.status_code == 422

    bad_phone = auth_client.post(
        "/api/users/me/addresses",
        headers=headers,
        json={
            "label": "Bad",
            "recipient_name": "Test",
            "phone_number": "12345",
            "address_line": "123 Street Lane",
            "city": "Pune",
            "state": "Maharashtra",
            "postal_code": "411001",
        },
    )
    assert bad_phone.status_code == 422


@pytest.mark.postgres
def test_eval_token_exact_contract_and_isolation(
    auth_client: TestClient, clean_db_session: Session
) -> None:
    req = {
        "diet": "eggetarian",
        "allergens": ["peanut", "dairy"],
        "city": "Brahmapur",
        "budget": 500,
    }
    res1 = auth_client.post("/api/eval/token", json=req)
    assert res1.status_code == 200, res1.text
    body1 = res1.json()
    assert set(body1.keys()) == {"token"}
    token1 = body1["token"]
    assert isinstance(token1, str) and len(token1) > 20

    # Exact token works against authenticated APIs
    me1 = auth_client.get("/api/auth/me", headers=_auth_header(token1))
    assert me1.status_code == 200
    profile1 = auth_client.get("/api/users/me/profile", headers=_auth_header(token1)).json()
    assert profile1["dietary_preference"] == "eggetarian"
    assert profile1["city"] == "Brahmapur"
    assert profile1["default_budget_inr"] == 500
    allergens1 = auth_client.get("/api/users/me/allergens", headers=_auth_header(token1)).json()
    assert allergens1["allergens"] == ["dairy", "peanut"]

    # Second call creates a brand-new isolated user
    res2 = auth_client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": [], "city": "Mumbai", "budget": 300},
    )
    assert res2.status_code == 200
    token2 = res2.json()["token"]
    assert token2 != token1
    me2 = auth_client.get("/api/auth/me", headers=_auth_header(token2)).json()
    assert me2["id"] != me1.json()["id"]

    # Unknown allergen explicitly rejected
    bad = auth_client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["unknown_nut"], "city": "Delhi", "budget": 400},
    )
    assert bad.status_code == 422

    # Eval users flagged internally
    eval_count = clean_db_session.execute(
        select(func.count(User.id)).where(User.is_eval_account.is_(True))
    ).scalar_one()
    assert eval_count == 2
