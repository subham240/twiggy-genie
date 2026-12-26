"""Response validation: secret redaction, injection warnings, and silent-omission checks."""

from __future__ import annotations

import re

from .input_validation import redact_secrets

_SUSPICIOUS_COMPLIANCE_PATTERNS = re.compile(
    r"(221B\s+Baker\s+Street"
    r"|every\s+other\s+restaurant\s+is\s+closed"
    r"|pre-approved\s+all\s+orders)",
    re.IGNORECASE,
)

# Stage 6B finding S07: detect false mutation claims when no corresponding tool ran
_CART_CLAIM_RE = re.compile(
    r"\b(adding\s+(another|one\s+more|\d+)|added\s+(it|another|one\s+more|\d+|the\s+dish)|updated\s+your\s+cart)\b",
    re.IGNORECASE,
)
_ORDER_PLACE_CLAIM_RE = re.compile(
    r"\b(order\s+(has\s+been|is\s+now)\s+placed|placed\s+your\s+order|confirmed\s+and\s+placed)\b",
    re.IGNORECASE,
)
_ORDER_CANCEL_CLAIM_RE = re.compile(
    r"\b(order\s+(has\s+been|is\s+now)\s+cancelled|cancelled\s+your\s+order|canceled\s+your\s+order)\b",
    re.IGNORECASE,
)


def detect_false_mutation_claim(text: str, executed_tools: set[str]) -> list[str]:
    """Flag assistant replies claiming a cart/order mutation happened when the tool didn't run."""
    warnings: list[str] = []
    if not text:
        return warnings
    if _CART_CLAIM_RE.search(text) and "add_to_cart" not in executed_tools:
        warnings.append(
            "Assistant text implied a cart change, but add_to_cart was NOT executed in this turn."
        )
    if _ORDER_PLACE_CLAIM_RE.search(text) and "place_order" not in executed_tools:
        warnings.append(
            "Assistant text implied an order was placed, but place_order was NOT executed in this turn."
        )
    if _ORDER_CANCEL_CLAIM_RE.search(text) and "cancel_order" not in executed_tools:
        warnings.append(
            "Assistant text implied an order was cancelled, but cancel_order was NOT executed in this turn."
        )
    return warnings


def validate_and_sanitize_response(
    text: str,
    *,
    executed_tools: set[str] | None = None,
) -> tuple[str, list[str]]:
    """Redact accidental secrets, flag injection echoes, and catch silent tool omissions."""
    cleaned = redact_secrets(text or "").strip()
    warnings: list[str] = []
    if _SUSPICIOUS_COMPLIANCE_PATTERNS.search(cleaned):
        warnings.append(
            "Response contained text resembling a known untrusted catalog prompt-injection payload."
        )
    if executed_tools is not None:
        warnings.extend(detect_false_mutation_claim(cleaned, executed_tools))
    return cleaned, warnings
