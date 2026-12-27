"""Thread-safe TTL response cache for safe, non-transactional AI turns."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Any

from agent.providers.base import AssistantTurn, ChatMessage, ToolDefinition

# Never cache requests whose context or reply involves mutable commerce state
_NON_CACHEABLE_HINTS = (
    "add_to_cart",
    "preview_order",
    "place_order",
    "cancel_order",
    "view_cart",
    "track_order",
    "my cart",
    "my order",
    "checkout",
    "confirm",
    "order number",
    "address",
    "twg-",
)


def is_cacheable_request(
    messages: list[ChatMessage],
    *,
    allow_with_tools: bool = False,
) -> bool:
    """Return True only for pure, safe informational turns (never transactional/PII)."""
    if not messages:
        return False
    # Never cache mid-tool-loop states containing tool outputs or pending tool calls
    if any(m.role == "tool" or bool(m.tool_calls) for m in messages):
        return False
    if not allow_with_tools:
        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        low = last_user.lower()
        if any(hint in low for hint in _NON_CACHEABLE_HINTS):
            return False
    return True


def build_cache_key(
    *,
    system_prompt: str,
    messages: list[ChatMessage],
    tools: list[ToolDefinition],
    max_output_tokens: int,
) -> str:
    """Compute a deterministic context-aware SHA-256 cache key."""
    payload = {
        "sys": hashlib.sha256(system_prompt.encode("utf-8")).hexdigest(),
        "msgs": [{"r": m.role, "c": m.content} for m in messages],
        "tools": [t.name for t in tools],
        "max_tokens": max_output_tokens,
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class AIResponseCache:
    """Bounded in-memory LRU+TTL cache with hit/miss telemetry and invalidation."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        ttl_seconds: float = 3600.0,
        max_entries: int = 256,
    ) -> None:
        self._enabled = enabled
        self._ttl_seconds = max(0.05, float(ttl_seconds))
        self._max_entries = max(1, int(max_entries))
        self._entries: OrderedDict[str, tuple[float, AssistantTurn]] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    @property
    def enabled(self) -> bool:
        return self._enabled

    def get(self, key: str) -> AssistantTurn | None:
        if not self._enabled:
            return None
        now = time.monotonic()
        with self._lock:
            item = self._entries.get(key)
            if item is None:
                self.misses += 1
                return None
            expires_at, turn = item
            if now >= expires_at:
                del self._entries[key]
                self.misses += 1
                return None
            self._entries.move_to_end(key)
            self.hits += 1
            return turn

    def set(self, key: str, turn: AssistantTurn) -> None:
        if not self._enabled:
            return
        # Never cache turns that requested tool calls
        if turn.tool_calls:
            return
        now = time.monotonic()
        with self._lock:
            self._entries[key] = (now + self._ttl_seconds, turn)
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)

    def invalidate_all(self) -> int:
        with self._lock:
            count = len(self._entries)
            self._entries.clear()
            return count

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            return {
                "enabled": self._enabled,
                "ttl_seconds": self._ttl_seconds,
                "entries": len(self._entries),
                "max_entries": self._max_entries,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round((self.hits / total) if total else 0.0, 4),
            }
