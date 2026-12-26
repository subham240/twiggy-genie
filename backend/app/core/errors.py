"""Centralized FastAPI exception handlers returning structured JSON errors."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.database import DatabaseConfigError
from app.core.security import SecurityConfigError

logger = logging.getLogger(__name__)


def _error_payload(code: str, message: str) -> dict[str, dict[str, str]]:
    return {
        "error": {
            "code": code,
            "message": message,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON error handlers without exposing secrets, SQL, or stack traces."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        headers = getattr(exc, "headers", None)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(code=f"HTTP_{exc.status_code}", message=detail),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Expose safe field-level hint without echoing raw sensitive input values (e.g. passwords).
        first_msg = "Invalid request parameters."
        errors = exc.errors()
        if errors:
            loc = ".".join(str(part) for part in errors[0].get("loc", []) if part != "body")
            msg = str(errors[0].get("msg", "Invalid value."))
            first_msg = f"{loc}: {msg}" if loc else msg
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                code="VALIDATION_ERROR",
                message=first_msg,
            ),
        )

    @app.exception_handler(DatabaseConfigError)
    async def database_config_error_handler(
        _request: Request, exc: DatabaseConfigError
    ) -> JSONResponse:
        logger.error("Database configuration error: %s", exc)
        return JSONResponse(
            status_code=503,
            content=_error_payload(
                code="SERVICE_UNAVAILABLE",
                message="Database service is not configured.",
            ),
        )

    @app.exception_handler(SecurityConfigError)
    async def security_config_error_handler(
        _request: Request, exc: SecurityConfigError
    ) -> JSONResponse:
        logger.error("Security configuration error: %s", exc)
        return JSONResponse(
            status_code=503,
            content=_error_payload(
                code="SERVICE_UNAVAILABLE",
                message="Authentication service is not configured.",
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.exception("Database operation failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content=_error_payload(
                code="DATABASE_ERROR",
                message="A database error occurred while processing the request.",
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled application error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected error occurred.",
            ),
        )
