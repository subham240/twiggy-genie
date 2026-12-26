"""Opening-hours parsing utilities supporting overnight windows (e.g. 18:00-02:00)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import time

_HOURS_PATTERN = re.compile(r"^\s*(\d{2}):(\d{2})\s*-\s*(\d{2}):(\d{2})\s*$")


@dataclass(frozen=True)
class ParsedOpenHours:
    """Normalized representation of a restaurant's daily operating window."""

    opening_time: time
    closing_time: time
    closes_next_day: bool


def parse_open_hours(raw: str | None) -> ParsedOpenHours | None:
    """Parse 'HH:MM-HH:MM' into structured times, returning None if absent or malformed."""
    if not raw or not isinstance(raw, str):
        return None
    match = _HOURS_PATTERN.match(raw)
    if not match:
        return None
    oh, om, ch, cm = (int(group) for group in match.groups())
    if not (0 <= oh <= 23 and 0 <= om <= 59 and 0 <= ch <= 23 and 0 <= cm <= 59):
        return None
    opening = time(hour=oh, minute=om)
    closing = time(hour=ch, minute=cm)
    closes_next_day = closing <= opening
    return ParsedOpenHours(
        opening_time=opening,
        closing_time=closing,
        closes_next_day=closes_next_day,
    )


def is_time_within_hours(check_time: time, parsed: ParsedOpenHours) -> bool:
    """Return True if check_time falls inside the operating window (handling midnight wrap)."""
    if not parsed.closes_next_day:
        return parsed.opening_time <= check_time <= parsed.closing_time
    return check_time >= parsed.opening_time or check_time <= parsed.closing_time
