"""Argon2id password hashing, JWT token management, and reusable auth dependencies."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.user import User

_password_hasher = PasswordHasher()
# Precomputed dummy Argon2id hash to reduce timing disparity on unknown-email logins.
_DUMMY_PASSWORD_HASH = _password_hasher.hash("twiggy-genie-timing-guard-placeholder")
_bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_JWT_ALGORITHMS = ("HS256",)


class SecurityConfigError(RuntimeError):
    """Raised when required authentication secrets are missing or unsafe."""


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash without raising."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def burn_dummy_password_check(plain_password: str) -> None:
    """Execute a constant-shape Argon2id verification when an account does not exist."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def _require_jwt_secret(settings: Settings) -> str:
    secret = settings.jwt_secret.strip()
    if len(secret) < 16:
        raise SecurityConfigError(
            "JWT_SECRET must be configured with at least 16 characters."
        )
    return secret


def _require_jwt_algorithm(settings: Settings) -> str:
    alg = settings.jwt_algorithm.strip().upper()
    if alg not in ALLOWED_JWT_ALGORITHMS:
        raise SecurityConfigError(f"Unsupported JWT algorithm configured: {alg}")
    return alg


def create_access_token(
    *,
    subject_user_id: uuid.UUID,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    secret = _require_jwt_secret(settings)
    algorithm = _require_jwt_algorithm(settings)
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes)
    exp = now + delta
    payload: dict[str, Any] = {
        "sub": str(subject_user_id),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "typ": "access",
        "jti": str(uuid.uuid4()),
    }
    token = jwt.encode(payload, secret, algorithm=algorithm)
    return token, max(0, int(delta.total_seconds()))


def decode_access_token(token: str, settings: Settings) -> uuid.UUID:
    """Verify JWT signature, expiry, token type, and UUID subject claim."""
    secret = _require_jwt_secret(settings)
    algorithm = _require_jwt_algorithm(settings)
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={"require": ["sub", "exp", "iat", "typ"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("typ") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token type.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub = payload.get("sub")
    if not isinstance(sub, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return uuid.UUID(sub)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject format.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Reusable FastAPI dependency returning the authenticated active DB user."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = decode_access_token(credentials.credentials, settings)
    user = session.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )
    return user
