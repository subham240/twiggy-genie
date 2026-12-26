"""Structured, secret-safe error formatting for MCP tool invocations."""

from __future__ import annotations

import json
import logging
from typing import NoReturn

from fastapi import HTTPException
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.exc import SQLAlchemyError

from app.services.cart_service import CartError
from app.services.order_service import OrderError
from app.services.safety_service import SafetyViolationError

logger = logging.getLogger(__name__)


def raise_tool_error(code: str, message: str, *, status_code: int | None = None) -> NoReturn:
    """Raise an MCP ToolError carrying machine-readable JSON without internal details."""
    payload: dict[str, object] = {
        "error": {
            "code": code,
            "message": message,
        }
    }
    if status_code is not None:
        payload["error"]["status_code"] = status_code  # type: ignore[index]
    raise ToolError(json.dumps(payload))


def handle_service_exception(exc: Exception) -> NoReturn:
    """Translate backend domain exceptions into structured MCP tool errors."""
    if isinstance(exc, ToolError):
        raise exc
    if isinstance(exc, (SafetyViolationError, CartError, OrderError)):
        raise_tool_error(exc.code, str(exc), status_code=exc.status_code)
    if isinstance(exc, HTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        raise_tool_error(f"HTTP_{exc.status_code}", detail, status_code=exc.status_code)
    if isinstance(exc, ValueError):
        raise_tool_error("VALIDATION_ERROR", str(exc), status_code=422)
    if isinstance(exc, SQLAlchemyError):
        logger.exception("Database error during MCP tool call: %s", type(exc).__name__)
        raise_tool_error(
            "DATABASE_ERROR",
            "A database error occurred while processing the request.",
            status_code=503,
        )
    logger.exception("Unexpected error during MCP tool call: %s", type(exc).__name__)
    raise_tool_error(
        "INTERNAL_SERVER_ERROR",
        "An unexpected error occurred while processing the request.",
        status_code=500,
    )
