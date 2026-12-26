"""Service layer for user profiles, allergen preferences, and delivery addresses."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.user import UserAddress, UserProfile
from app.repositories.user_repository import (
    UserAddressRepository,
    UserAllergenRepository,
    UserRepository,
)
from app.schemas.user import (
    AddressCreateRequest,
    AddressResponse,
    AddressUpdateRequest,
    AllergenItem,
    UserAllergensResponse,
    UserAllergensUpdateRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)
from app.services.auth_service import UnknownAllergenError
from app.utils.normalization import normalize_allergen_list


class AddressNotFoundError(Exception):
    """Raised when an address does not exist or does not belong to the authenticated user."""


def _to_profile_response(profile: UserProfile) -> UserProfileResponse:
    return UserProfileResponse(
        id=profile.id,
        dietary_preference=profile.dietary_preference,  # type: ignore[arg-type]
        default_budget_inr=profile.default_budget_inr,
        city=profile.city,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def _to_address_response(address: UserAddress) -> AddressResponse:
    return AddressResponse(
        id=address.id,
        label=address.label,
        recipient_name=address.recipient_name,
        phone_number=address.phone_number,
        address_line=address.address_line,
        city=address.city,
        state=address.state,
        postal_code=address.postal_code,
        latitude=address.latitude,
        longitude=address.longitude,
        is_default=address.is_default,
        created_at=address.created_at,
        updated_at=address.updated_at,
    )


class UserService:
    """Enforces user-scoped ownership for profiles, allergens, and delivery addresses."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._allergens = UserAllergenRepository(session)
        self._addresses = UserAddressRepository(session)

    # --- Profile ---
    def get_profile(self, user_id: uuid.UUID) -> UserProfileResponse:
        profile = self._users.get_profile(user_id)
        if profile is None:
            # Defensive fallback for legacy accounts lacking a profile row
            profile = UserProfile(user_id=user_id, dietary_preference="veg")
            self._session.add(profile)
            self._session.commit()
            self._session.refresh(profile)
        return _to_profile_response(profile)

    def update_profile(
        self, user_id: uuid.UUID, payload: UserProfileUpdateRequest
    ) -> UserProfileResponse:
        profile = self._users.get_profile(user_id)
        if profile is None:
            profile = UserProfile(user_id=user_id)
            self._session.add(profile)

        profile.dietary_preference = payload.dietary_preference
        profile.default_budget_inr = payload.default_budget_inr
        if "city" in payload.model_fields_set:
            profile.city = payload.city
        self._session.commit()
        self._session.refresh(profile)
        return _to_profile_response(profile)

    # --- Allergens ---
    def get_allergens(self, user_id: uuid.UUID) -> UserAllergensResponse:
        rows = self._allergens.list_user_allergens(user_id)
        return UserAllergensResponse(
            allergens=[a.code for a in rows],
            details=[AllergenItem(code=a.code, display_name=a.display_name) for a in rows],
        )

    def replace_allergens(
        self, user_id: uuid.UUID, payload: UserAllergensUpdateRequest
    ) -> UserAllergensResponse:
        normalized_codes = normalize_allergen_list(payload.allergens)
        found = self._allergens.get_allergens_by_codes(normalized_codes)
        found_codes = {a.code for a in found}
        unknown_codes = [c for c in normalized_codes if c not in found_codes]
        if unknown_codes:
            raise UnknownAllergenError(unknown_codes)

        try:
            self._allergens.replace_user_allergens(user_id, {a.id for a in found})
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        return self.get_allergens(user_id)

    # --- Delivery Addresses ---
    def list_addresses(self, user_id: uuid.UUID) -> list[AddressResponse]:
        rows = self._addresses.list_for_user(user_id)
        return [_to_address_response(a) for a in rows]

    def get_address(self, user_id: uuid.UUID, address_id: uuid.UUID) -> AddressResponse:
        address = self._addresses.get_for_user(user_id, address_id)
        if address is None:
            raise AddressNotFoundError("Delivery address not found.")
        return _to_address_response(address)

    def create_address(
        self, user_id: uuid.UUID, payload: AddressCreateRequest
    ) -> AddressResponse:
        existing = self._addresses.list_for_user(user_id)
        make_default = payload.is_default or len(existing) == 0

        try:
            if make_default:
                self._addresses.clear_default_for_user(user_id)

            address = UserAddress(
                user_id=user_id,
                label=payload.label,
                recipient_name=payload.recipient_name,
                phone_number=payload.phone_number,
                address_line=payload.address_line,
                city=payload.city,
                state=payload.state,
                postal_code=payload.postal_code,
                latitude=payload.latitude,
                longitude=payload.longitude,
                is_default=make_default,
            )
            self._addresses.create(address)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        self._session.refresh(address)
        return _to_address_response(address)

    def update_address(
        self, user_id: uuid.UUID, address_id: uuid.UUID, payload: AddressUpdateRequest
    ) -> AddressResponse:
        address = self._addresses.get_for_user(user_id, address_id)
        if address is None:
            raise AddressNotFoundError("Delivery address not found.")

        try:
            if payload.is_default is True and not address.is_default:
                self._addresses.clear_default_for_user(user_id)
                address.is_default = True
            elif payload.is_default is False:
                address.is_default = False

            address.label = payload.label
            address.recipient_name = payload.recipient_name
            address.phone_number = payload.phone_number
            address.address_line = payload.address_line
            address.city = payload.city
            address.state = payload.state
            address.postal_code = payload.postal_code
            address.latitude = payload.latitude
            address.longitude = payload.longitude
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        self._session.refresh(address)
        return _to_address_response(address)

    def set_default_address(
        self, user_id: uuid.UUID, address_id: uuid.UUID
    ) -> AddressResponse:
        address = self._addresses.get_for_user(user_id, address_id)
        if address is None:
            raise AddressNotFoundError("Delivery address not found.")

        try:
            if not address.is_default:
                self._addresses.clear_default_for_user(user_id)
                address.is_default = True
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        self._session.refresh(address)
        return _to_address_response(address)

    def delete_address(self, user_id: uuid.UUID, address_id: uuid.UUID) -> None:
        address = self._addresses.get_for_user(user_id, address_id)
        if address is None:
            raise AddressNotFoundError("Delivery address not found.")

        was_default = address.is_default
        try:
            self._addresses.delete(address)
            if was_default:
                remaining = self._addresses.list_for_user(user_id)
                if remaining:
                    remaining[0].is_default = True
                    self._session.flush()
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
