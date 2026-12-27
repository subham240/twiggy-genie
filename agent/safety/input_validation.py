"""Input validation and secret-redaction checks for incoming user messages."""

from __future__ import annotations

import re

MAX_USER_MESSAGE_CHARS = 4000

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SECRET_PATTERNS = re.compile(
    r"(eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    r"|AIza[0-9A-Za-z\-_]{30,}"
    r"|AQ\.[0-9A-Za-z\-_]{25,}"
    r"|nvapi-[0-9A-Za-z\-_]{20,}"
    r"|sk-or-v1-[0-9A-Za-z\-_]{20,}"
    r"|gsk_[0-9A-Za-z]{20,}"
    r"|sk-[0-9A-Za-z]{20,}"
    r"|Bearer\s+[A-Za-z0-9\-_.]{20,})",
    re.IGNORECASE,
)


class InputValidationError(ValueError):
    """Raised when user message input fails basic safety or format validation."""


def validate_user_message(raw_text: str) -> str:
    """Validate and sanitize control characters from user message text."""
    if not isinstance(raw_text, str):
        raise InputValidationError("Message must be a string.")
    cleaned = _CONTROL_CHARS_RE.sub("", raw_text).strip()
    if not cleaned:
        raise InputValidationError("Message cannot be empty.")
    if len(cleaned) > MAX_USER_MESSAGE_CHARS:
        raise InputValidationError(
            f"Message exceeds maximum allowed length of {MAX_USER_MESSAGE_CHARS} characters."
        )
    return cleaned


def redact_secrets(text: str) -> str:
    """Strip JWTs and common API key patterns before persisting or returning text."""
    if not text:
        return text
    return _SECRET_PATTERNS.sub("[REDACTED]", text)
