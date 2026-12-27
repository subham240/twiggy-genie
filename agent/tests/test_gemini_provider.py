"""Deterministic tests for the Google Gemini OpenAI-compatible cloud provider migration.

All HTTP calls in this module use `httpx.MockTransport` — zero live external network calls.
Live Gemini API verification requires a valid GEMINI_API_KEY / REMOTE_AI_API_KEY and is
reported separately in the migration test report.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
for p in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent.providers.base import ChatMessage, ProviderError, ToolDefinition  # noqa: E402
from agent.providers.fallback_manager import FallbackManager  # noqa: E402
from agent.providers.mock_provider import MockProvider  # noqa: E402
from agent.providers.provider_factory import build_provider, reset_provider_cache  # noqa: E402
from agent.providers.remote_provider import RemoteInferenceProvider  # noqa: E402
from app.api.agent import get_genie_agent, router as agent_router  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.core.security import get_current_user  # noqa: E402

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
SAMPLE_TOOLS = [
    ToolDefinition(
        name="search_restaurants",
        description="Search restaurants",
        input_schema={
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    )
]


def test_default_provider_is_remote_gemini_without_silent_mock_fallback() -> None:
    reset_provider_cache()
    s = Settings(
        _env_file=None,
        remote_ai_api_key="",
        gemini_api_key="",
        nvidia_api_key="",
        groq_api_key="",
        openrouter_api_key="",
    )
    assert s.ai_provider in ("gemini", "remote")
    assert s.resolved_remote_base_url == GEMINI_BASE
    assert s.resolved_remote_model == "gemini-3.5-flash-lite"

    provider = build_provider(s, use_cache=False)
    assert isinstance(provider, FallbackManager)
    assert not isinstance(provider, MockProvider)
    assert provider.name == "gemini"

    health = asyncio.run(provider.health_check())
    assert health.available is False
    assert "API_KEY" in (health.detail or "")

    with pytest.raises(ProviderError) as exc:
        asyncio.run(
            provider.generate_turn(
                system_prompt="sys",
                messages=[ChatMessage(role="user", content="Find biryani")],
                tools=SAMPLE_TOOLS,
            )
        )
    assert exc.value.code in ("PROVIDER_NOT_CONFIGURED", "ALL_PROVIDERS_UNAVAILABLE")
    assert exc.value.retryable in (False, True)


def test_gemini_api_key_fallback_and_modes() -> None:
    reset_provider_cache()
    # GEMINI_API_KEY works when REMOTE_AI_API_KEY is unset
    s_gemini = Settings(
        _env_file=None,
        ai_provider="remote",
        gemini_api_key="gm-test-key-secret-1234",
        remote_ai_api_key="",
    )
    assert s_gemini.resolved_remote_api_key == "gm-test-key-secret-1234"
    p_remote = build_provider(s_gemini, use_cache=False)
    assert isinstance(p_remote, FallbackManager)
    assert p_remote.name == "gemini"

    # Explicit mock mode works offline
    s_mock = Settings(_env_file=None, ai_provider="mock")
    assert isinstance(build_provider(s_mock), MockProvider)

    # Explicit local mode targets optional Ollama without requiring an API key
    s_local = Settings(_env_file=None, ai_provider="local")
    p_local = build_provider(s_local)
    assert isinstance(p_local, RemoteInferenceProvider)
    assert p_local.name == "local"
    assert p_local.is_configured is True

    # Unknown provider rejected loudly
    s_bad = Settings(_env_file=None, ai_provider="unknown_vendor")
    with pytest.raises(ValueError, match="Unsupported AI_PROVIDER"):
        build_provider(s_bad)


def test_gemini_health_check_strips_models_prefix() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == f"{GEMINI_BASE}/models"
        assert request.headers.get("Authorization") == "Bearer gm-live-check-9999"
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "models/gemini-3.5-flash-lite"},
                    {"id": "models/gemini-2.5-pro"},
                ]
            },
        )

    provider = RemoteInferenceProvider(
        base_url=GEMINI_BASE,
        model="gemini-3.5-flash-lite",
        api_key="gm-live-check-9999",
        transport=httpx.MockTransport(handler),
    )
    health = asyncio.run(provider.health_check())
    assert health.available is True
    assert health.provider == "remote"
    assert health.model == "gemini-3.5-flash-lite"
    assert "latency" in (health.detail or "")


def test_gemini_stream_retries_on_429_and_parses_tool_calls(caplog: pytest.LogCaptureFixture) -> None:
    attempts = {"count": 0}
    secret = "gm-super-secret-stream-key-8888"

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        assert request.headers.get("Authorization") == f"Bearer {secret}"
        if attempts["count"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0.05"}, text="quota blip")
        sse_body = (
            'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"fc_1",'
            '"function":{"name":"search_restaurants","arguments":"{\\"city\\":\\"Pune\\"}"}}]}}]}\n\n'
            'data: {"usage":{"prompt_tokens":120,"completion_tokens":18,"total_tokens":138},"choices":[]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            content=sse_body.encode("utf-8"),
        )

    provider = RemoteInferenceProvider(
        base_url=GEMINI_BASE,
        model="gemini-3.5-flash-lite",
        api_key=secret,
        max_retries=2,
        transport=httpx.MockTransport(handler),
    )

    async def _collect():
        chunks = []
        async for chunk in provider.stream_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="PRIVATE_USER_ADDRESS_221B")],
            tools=SAMPLE_TOOLS,
        ):
            chunks.append(chunk)
        return chunks

    with caplog.at_level(logging.INFO, logger="twiggy.ai"):
        chunks = asyncio.run(_collect())

    assert attempts["count"] == 2
    tc_chunks = [c for c in chunks if c.kind == "tool_call"]
    assert len(tc_chunks) == 1
    assert tc_chunks[0].tool_call is not None
    assert tc_chunks[0].tool_call.name == "search_restaurants"
    assert tc_chunks[0].tool_call.arguments == {"city": "Pune"}
    done_chunk = [c for c in chunks if c.kind == "done"][0]
    assert done_chunk.usage is not None
    assert done_chunk.usage.total_tokens == 138

    log_text = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "ai_stream_ok" in log_text
    assert "latency_ms=" in log_text
    assert "total_tokens=138" in log_text
    assert secret not in log_text
    assert "PRIVATE_USER_ADDRESS_221B" not in log_text


def test_agent_api_maps_rate_limit_and_provider_errors_cleanly() -> None:
    class _StubUser:
        id = uuid.uuid4()

    class _ErrorAgent:
        def __init__(self, err: ProviderError) -> None:
            self._err = err

        async def get_status(self):
            raise NotImplementedError

        async def chat(self, **_kwargs):
            raise self._err

    def _make_client(err: ProviderError) -> TestClient:
        test_app = FastAPI()
        test_app.include_router(agent_router)
        test_app.dependency_overrides[get_current_user] = lambda: _StubUser()
        test_app.dependency_overrides[get_db] = lambda: None
        test_app.dependency_overrides[get_settings] = lambda: Settings(
            _env_file=None, ai_provider="remote", gemini_api_key="gm-redacted-9999"
        )
        test_app.dependency_overrides[get_genie_agent] = lambda: _ErrorAgent(err)
        return TestClient(test_app)

    # 429 RATE_LIMITED -> HTTP 429 with Retry-After header
    r429 = _make_client(
        ProviderError(
            "RATE_LIMITED",
            "Rate limited",
            provider="remote",
            model="gemini-3.5-flash-lite",
            retryable=True,
            retry_after_seconds=12,
        )
    ).post("/api/agent/chat", json={"message": "hi"})
    assert r429.status_code == 429
    assert r429.headers.get("Retry-After") == "12"

    # AUTH_ERROR -> HTTP 503 (never silent mock fallback!)
    r_auth = _make_client(
        ProviderError(
            "AUTH_ERROR",
            "Remote inference authentication failed (HTTP 401).",
            provider="remote",
            model="gemini-3.5-flash-lite",
            retryable=False,
        )
    ).post("/api/agent/chat", json={"message": "hi"})
    assert r_auth.status_code == 503

    # TIMEOUT -> HTTP 504
    r_to = _make_client(
        ProviderError(
            "TIMEOUT",
            "Remote inference request timed out.",
            provider="remote",
            model="gemini-3.5-flash-lite",
            retryable=True,
        )
    ).post("/api/agent/chat", json={"message": "hi"})
    assert r_to.status_code == 504

    # CONNECTION_ERROR -> HTTP 503
    r_down = _make_client(
        ProviderError(
            "CONNECTION_ERROR",
            "Unable to reach remote inference endpoint.",
            provider="remote",
            model="gemini-3.5-flash-lite",
            retryable=True,
        )
    ).post("/api/agent/chat", json={"message": "hi"})
    assert r_down.status_code == 503
