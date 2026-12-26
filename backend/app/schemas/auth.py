"""Pydantic schemas for authentication, current user, and evaluator token endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

DietaryPreference = Literal["veg", "nonveg", "jain", "eggetarian"]


def _normalize_email(value: str) -> str:
    return value.strip().lower()


def _validate_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(value) > 128:
        raise ValueError("Password must be at most 128 characters long.")
    if not any(ch.isalpha() for ch in value):
        raise ValueError("Password must contain at least one letter.")
    if not any(ch.isdigit() for ch in value):
        raise ValueError("Password must contain at least one digit.")
    return value


class RegisterRequest(BaseModel):
    """User registration request payload."""

    full_name: str = Field(..., min_length=1, max_length=200)
    email: EmailStr = Field(..., max_length=320)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("full_name cannot be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return _normalize_email(str(value))

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class LoginRequest(BaseModel):
    """User login request payload."""

    email: EmailStr = Field(..., max_length=320)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return _normalize_email(str(value))


class UserPublic(BaseModel):
    """Public user representation (never includes password_hash or eval internals)."""

    id: uuid.UUID
    email: str
    full_name: str
    phone_number: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    """JWT bearer token response returned by login."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(..., ge=0, description="Token lifetime in seconds.")


class EvalTokenRequest(BaseModel):
    """Exact evaluator contract request for POST /api/eval/token."""

    diet: DietaryPreference
    allergens: list[str] = Field(default_factory=list, max_length=30)
    city: str = Field(..., min_length=1, max_length=64)
    budget: int | None = Field(default=None, gt=0, le=1000000)

    @field_validator("city")
    @classmethod
    def strip_city(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("city cannot be blank.")
        return cleaned


class EvalTokenResponse(BaseModel):
    """Exact evaluator contract response for POST /api/eval/token."""

    token: str
