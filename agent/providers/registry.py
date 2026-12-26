"""Minimal provider registry (Stage 6A foundation; extended with routing in Stage 6B)."""

from __future__ import annotations

from .base import LLMProvider
from .mock_provider import MockProvider


class ProviderRegistry:
    """Stores configured LLMProvider instances keyed by 'provider:model'."""

    def __init__(self) -> None:
        self._providers: dict[str, LLMProvider] = {}
        self._default_key: str | None = None

    def register(self, provider: LLMProvider, *, make_default: bool = False) -> str:
        key = f"{provider.name}:{provider.model}"
        self._providers[key] = provider
        if make_default or self._default_key is None:
            self._default_key = key
        return key

    def get(self, key: str) -> LLMProvider | None:
        return self._providers.get(key)

    def get_default(self) -> LLMProvider:
        if self._default_key is None or self._default_key not in self._providers:
            mock = MockProvider()
            self.register(mock, make_default=True)
            return mock
        return self._providers[self._default_key]

    def list_all(self) -> list[LLMProvider]:
        return list(self._providers.values())
