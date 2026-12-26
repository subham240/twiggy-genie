"""Pydantic schemas for user profiles, allergen preferences, and delivery addresses."""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.auth import DietaryPreference

_INDIAN_POSTAL_RE = re.compile(r"^[1-9]\d{5}$")
_INDIAN_PHONE_RE = re.compile(r"^(?:\+91|91|0)?([6-9]\d{9})$")


def _normalize_indian_phone(raw: str) -> str:
    compact = re.sub(r"[\s\-()]", "", raw.strip())
    match = _INDIAN_PHONE_RE.match(compact)
    if not match:
        raise ValueError("Must be a valid Indian 10-digit mobile number (optional +91 prefix).")
    return f"+91{match.group(1)}"


def _validate_indian_postal(raw: str) -> str:
    cleaned = raw.strip()
    if not _INDIAN_POSTAL_RE.match(cleaned):
        raise ValueError("Must be a valid 6-digit Indian PIN code.")
    return cleaned


class UserProfileResponse(BaseModel):
    """Authenticated user's dietary profile."""

    id: uuid.UUID
    dietary_preference: DietaryPreference
    default_budget_inr: int | None = None
    city: str | None = None
    created_at: datetime
    updated_at: datetime


class UserProfileUpdateRequest(BaseModel):
    """Update payload for PUT /api/users/me/profile."""

    dietary_preference: DietaryPreference
    default_budget_inr: int | None = Field(default=None, gt=0, le=1000000)
    city: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("city")
    @classmethod
    def clean_city(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("city cannot be blank.")
        return cleaned


class AllergenItem(BaseModel):
    """Normalized allergen code and display label."""

    code: str
    display_name: str


class UserAllergensResponse(BaseModel):
    """Authenticated user's active allergen restrictions."""

    allergens: list[str]
    details: list[AllergenItem]


class UserAllergensUpdateRequest(BaseModel):
    """Replace payload for PUT /api/users/me/allergens."""

    allergens: list[str] = Field(default_factory=list, max_length=30)


class AddressBase(BaseModel):
    """Shared validated delivery address fields."""

    label: str = Field(..., min_length=1, max_length=64)
    recipient_name: str = Field(..., min_length=1, max_length=200)
    phone_number: str = Field(..., min_length=10, max_length=20)
    address_line: str = Field(..., min_length=5, max_length=500)
    city: str = Field(..., min_length=1, max_length=64)
    state: str = Field(..., min_length=1, max_length=64)
    postal_code: str = Field(..., min_length=6, max_length=10)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)

    @field_validator("label", "recipient_name", "address_line", "city", "state")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return _normalize_indian_phone(value)

    @field_validator("postal_code")
    @classmethod
    def validate_postal(cls, value: str) -> str:
        return _validate_indian_postal(value)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> AddressBase:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together.")
        return self


class AddressCreateRequest(AddressBase):
    """Create payload for POST /api/users/me/addresses."""

    is_default: bool = False


class AddressUpdateRequest(AddressBase):
    """Update payload for PUT /api/users/me/addresses/{address_id}."""

    is_default: bool | None = None


class AddressResponse(AddressBase):
    """Public delivery address representation (scoped strictly to owner)."""

    id: uuid.UUID
    is_default: bool
    created_at: datetime
    updated_at: datetime
