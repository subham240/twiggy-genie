"""Repositories for users, profiles, allergens, and strictly user-scoped addresses."""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.allergen import Allergen
from app.models.user import User, UserAddress, UserAllergen, UserProfile


class UserRepository:
    """Data access for user accounts and dietary profiles."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_email(self, normalized_email: str) -> User | None:
        stmt = select(User).where(User.email == normalized_email)
        return self._session.execute(stmt).scalar_one_or_none()

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(User.id == user_id)
        return self._session.execute(stmt).scalar_one_or_none()

    def create_user_with_profile(
        self,
        *,
        email: str,
        password_hash: str,
        full_name: str,
        dietary_preference: str = "veg",
        default_budget_inr: int | None = None,
        city: str | None = None,
        phone_number: str | None = None,
        is_eval_account: bool = False,
    ) -> tuple[User, UserProfile]:
        user = User(
            email=email,
            password_hash=password_hash,
            full_name=full_name,
            phone_number=phone_number,
            is_active=True,
            is_eval_account=is_eval_account,
        )
        self._session.add(user)
        self._session.flush()

        profile = UserProfile(
            user_id=user.id,
            dietary_preference=dietary_preference,
            default_budget_inr=default_budget_inr,
            city=city,
        )
        self._session.add(profile)
        self._session.flush()
        return user, profile

    def get_profile(self, user_id: uuid.UUID) -> UserProfile | None:
        stmt = select(UserProfile).where(UserProfile.user_id == user_id)
        return self._session.execute(stmt).scalar_one_or_none()


class UserAllergenRepository:
    """Data access for normalized user allergen preferences."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_user_allergens(self, user_id: uuid.UUID) -> list[Allergen]:
        stmt = (
            select(Allergen)
            .join(UserAllergen, UserAllergen.allergen_id == Allergen.id)
            .where(UserAllergen.user_id == user_id)
            .order_by(Allergen.code.asc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_allergens_by_codes(self, codes: list[str]) -> list[Allergen]:
        if not codes:
            return []
        stmt = select(Allergen).where(Allergen.code.in_(codes)).order_by(Allergen.code.asc())
        return list(self._session.execute(stmt).scalars().all())

    def replace_user_allergens(self, user_id: uuid.UUID, allergen_ids: set[int]) -> None:
        existing_links = list(
            self._session.execute(
                select(UserAllergen).where(UserAllergen.user_id == user_id)
            )
            .scalars()
            .all()
        )
        existing_ids = {link.allergen_id for link in existing_links}

        for link in existing_links:
            if link.allergen_id not in allergen_ids:
                self._session.delete(link)
        for aid in allergen_ids - existing_ids:
            self._session.add(UserAllergen(user_id=user_id, allergen_id=aid))
        self._session.flush()


class UserAddressRepository:
    """Data access for user delivery addresses with mandatory user_id ownership scoping."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(self, user_id: uuid.UUID) -> list[UserAddress]:
        stmt = (
            select(UserAddress)
            .where(UserAddress.user_id == user_id)
            .order_by(UserAddress.is_default.desc(), UserAddress.created_at.asc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_for_user(self, user_id: uuid.UUID, address_id: uuid.UUID) -> UserAddress | None:
        stmt = select(UserAddress).where(
            UserAddress.id == address_id,
            UserAddress.user_id == user_id,
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def clear_default_for_user(self, user_id: uuid.UUID) -> None:
        self._session.execute(
            update(UserAddress)
            .where(UserAddress.user_id == user_id, UserAddress.is_default.is_(True))
            .values(is_default=False)
        )
        self._session.flush()

    def create(self, address: UserAddress) -> UserAddress:
        self._session.add(address)
        self._session.flush()
        return address

    def delete(self, address: UserAddress) -> None:
        self._session.delete(address)
        self._session.flush()
