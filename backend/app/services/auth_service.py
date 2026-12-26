"""Authentication service: atomic registration, secure login, and isolated eval tokens."""

from __future__ import annotations

import secrets
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    burn_dummy_password_check,
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserAllergenRepository, UserRepository
from app.schemas.auth import (
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserPublic,
)
from app.utils.normalization import normalize_allergen_list


class DuplicateEmailError(Exception):
    """Raised when registering with an already-registered email address."""


class InvalidCredentialsError(Exception):
    """Raised on login failure without leaking whether the email exists."""


class InactiveAccountError(Exception):
    """Raised when attempting to authenticate with a deactivated account."""


class UnknownAllergenError(Exception):
    """Raised when one or more requested allergen codes do not exist in the catalog."""

    def __init__(self, unknown_codes: list[str]) -> None:
        self.unknown_codes = unknown_codes
        super().__init__(f"Unknown allergen code(s): {', '.join(unknown_codes)}")


def to_user_public(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone_number=user.phone_number,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


class AuthService:
    """Orchestrates account registration, login, and evaluator token issuance."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._allergens = UserAllergenRepository(session)

    def register(self, payload: RegisterRequest) -> UserPublic:
        """Atomically create a user and default dietary profile."""
        if self._users.get_by_email(payload.email) is not None:
            raise DuplicateEmailError("An account with this email already exists.")

        password_hash = hash_password(payload.password)
        try:
            user, _profile = self._users.create_user_with_profile(
                email=payload.email,
                password_hash=password_hash,
                full_name=payload.full_name,
                dietary_preference="veg",
                is_eval_account=False,
            )
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise DuplicateEmailError("An account with this email already exists.") from exc
        except Exception:
            self._session.rollback()
            raise

        self._session.refresh(user)
        return to_user_public(user)

    def login(self, payload: LoginRequest) -> TokenResponse:
        """Verify credentials safely and issue a signed JWT access token."""
        user = self._users.get_by_email(payload.email)
        if user is None:
            burn_dummy_password_check(payload.password)
            raise InvalidCredentialsError("Invalid email or password.")

        if not verify_password(payload.password, user.password_hash):
            raise InvalidCredentialsError("Invalid email or password.")

        if not user.is_active:
            raise InactiveAccountError("User account is inactive.")

        token, expires_in = create_access_token(
            subject_user_id=user.id,
            settings=self._settings,
        )
        return TokenResponse(access_token=token, expires_in=expires_in)

    def create_eval_token(self, payload: EvalTokenRequest) -> EvalTokenResponse:
        """Create a fresh isolated evaluation user/profile/allergens and return its JWT."""
        normalized_codes = normalize_allergen_list(payload.allergens)
        found_allergens = self._allergens.get_allergens_by_codes(normalized_codes)
        found_codes = {a.code for a in found_allergens}
        unknown_codes = [c for c in normalized_codes if c not in found_codes]
        if unknown_codes:
            raise UnknownAllergenError(unknown_codes)

        eval_uuid = uuid.uuid4()
        eval_email = f"eval-{eval_uuid}@eval.twiggygenie.invalid"
        random_password = secrets.token_urlsafe(32)
        password_hash = hash_password(random_password)

        try:
            user, _profile = self._users.create_user_with_profile(
                email=eval_email,
                password_hash=password_hash,
                full_name=f"Eval User {str(eval_uuid)[:8]}",
                dietary_preference=payload.diet,
                default_budget_inr=payload.budget,
                city=payload.city,
                is_eval_account=True,
            )
            if found_allergens:
                self._allergens.replace_user_allergens(
                    user.id, {a.id for a in found_allergens}
                )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        token, _expires_in = create_access_token(
            subject_user_id=user.id,
            settings=self._settings,
        )
        return EvalTokenResponse(token=token)
