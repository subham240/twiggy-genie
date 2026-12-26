"""Bearer JWT authentication ASGI middleware reusing backend security verification.

- Validates Authorization: Bearer <JWT> on every request to the MCP endpoint (/mcp).
- Reuses backend `decode_access_token` (single JWT implementation; HS256 pinned).
- Queries PostgreSQL to verify the user exists and is active.
- Never uses MCP session IDs, browser-supplied user headers, or tool args for auth.
- Never logs raw bearer tokens or JWT secrets.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.security import SecurityConfigError, decode_access_token
from app.models.user import User

from .context import (
    AuthenticatedPrincipal,
    reset_authenticated_principal,
    set_authenticated_principal,
)
from .dependencies import get_backend_settings, get_db_session

logger = logging.getLogger(__name__)


def _auth_error(status_code: int, code: str, message: str) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
        headers=headers,
    )


class BearerJWTAuthMiddleware:
    """Pure ASGI middleware guarding `/mcp` with verified Bearer JWT identity."""

    def __init__(self, app: ASGIApp, *, protected_path: str = "/mcp") -> None:
        self._app = app
        self._protected_path = protected_path.rstrip("/") or "/mcp"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        path = (scope.get("path") or "").rstrip("/") or "/"
        method = (scope.get("method") or "").upper()

        # Protect `/mcp` (and subpaths). Allow CORS preflight OPTIONS without Bearer token.
        is_protected = path == self._protected_path or path.startswith(f"{self._protected_path}/")
        if not is_protected or method == "OPTIONS":
            await self._app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        auth_header = headers.get("authorization", "")
        parts = auth_header.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            response = _auth_error(
                401,
                "UNAUTHORIZED",
                "Missing or malformed Authorization: Bearer <JWT> header.",
            )
            await response(scope, receive, send)
            return

        raw_token = parts[1].strip()
        settings = get_backend_settings()

        try:
            user_id = decode_access_token(raw_token, settings)
        except SecurityConfigError:
            logger.error("MCP authentication rejected: JWT_SECRET not safely configured.")
            response = _auth_error(503, "SERVICE_UNAVAILABLE", "Authentication service is not configured.")
            await response(scope, receive, send)
            return
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else "Invalid authentication token."
            response = _auth_error(exc.status_code, "UNAUTHORIZED", detail)
            await response(scope, receive, send)
            return

        try:
            with get_db_session() as session:
                user = session.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
                if user is None:
                    response = _auth_error(401, "UNAUTHORIZED", "Authenticated user account not found.")
                    await response(scope, receive, send)
                    return
                if not user.is_active:
                    response = _auth_error(403, "FORBIDDEN", "User account is inactive.")
                    await response(scope, receive, send)
                    return
                principal = AuthenticatedPrincipal(user_id=user.id, email=user.email)
        except Exception:
            logger.exception("Database error verifying MCP principal.")
            response = _auth_error(503, "DATABASE_ERROR", "Authentication lookup failed.")
            await response(scope, receive, send)
            return

        token_ctx = set_authenticated_principal(principal)
        try:
            await self._app(scope, receive, send)
        finally:
            reset_authenticated_principal(token_ctx)


def validate_origin_list(origin_header: str | None, allowed_origins: list[str]) -> bool:
    """Helper to verify Origin header against configured allowlist when present."""
    if not origin_header:
        return True
    cleaned = origin_header.strip()
    return cleaned in allowed_origins
