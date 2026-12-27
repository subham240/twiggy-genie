"""Comprehensive mocked test suite for Gemini -> NVIDIA NIM -> Groq -> OpenRouter Free."""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from agent.core.cache import AIResponseCache, build_cache_key, is_cacheable_request  # noqa: E402
from agent.providers.base import (  # noqa: E402
    AssistantTurn,
    ChatMessage,
    ProviderError,
    ProviderHealth,
    StreamChunk,
    ToolCallRequest,
    ToolDefinition,
    UsageMetadata,
)
from agent.providers.fallback_manager import FallbackManager  # noqa: E402
from agent.providers.gemini_provider import GeminiProvider  # noqa: E402
from agent.providers.groq_provider import GroqProvider  # noqa: E402
from agent.providers.nvidia_provider import NvidiaNimProvider  # noqa: E402
from agent.providers.openrouter_provider import OpenRouterFreeProvider  # noqa: E402
from agent.providers.provider_factory import build_provider, reset_provider_cache  # noqa: E402
from agent.safety.input_validation import redact_secrets  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.main import app  # noqa: E402

SAMPLE_TOOLS = [
    ToolDefinition(
        name="search_restaurants",
        description="Search restaurants",
        input_schema={"type": "object", "properties": {"city": {"type": "string"}}},
    )
]


def _chat_ok_response(text: str = "Hello!", *, prompt_tokens: int = 10, completion_tokens: int = 5, tool_calls: list[dict[str, Any]] | None = None) -> httpx.Response:
    msg: dict[str, Any] = {"role": "assistant", "content": text}
    if tool_calls is not None:
        msg["tool_calls"] = tool_calls
        msg["content"] = None
    return httpx.Response(
        200,
        json={
            "choices": [{"message": msg, "finish_reason": "tool_calls" if tool_calls else "stop"}],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        },
    )


def _openrouter_catalog(models: list[dict[str, Any]]) -> httpx.Response:
    return httpx.Response(200, json={"data": models})


def _make_chain(
    *,
    gemini_handler,
    nvidia_handler,
    groq_handler,
    openrouter_handler,
    environment: str = "development",
    nvidia_licensed: bool = False,
    openrouter_model: str = "openrouter/free",
    openrouter_enabled: bool = True,
    openrouter_free_only: bool = True,
    cache: AIResponseCache | None = None,
    cb_threshold: int = 3,
    cb_cooldown: float = 60.0,
    fallback_enabled: bool = True,
    max_retries: int = 1,
) -> FallbackManager:
    providers = [
        GeminiProvider(
            api_key="AQ.mock-gemini-key-000000000000000000",
            environment=environment,
            max_retries=max_retries,
            transport=httpx.MockTransport(gemini_handler),
        ),
        NvidiaNimProvider(
            api_key="nvapi-mock-nvidia-key-000000000000000",
            environment=environment,
            production_licensed=nvidia_licensed,
            max_retries=max_retries,
            transport=httpx.MockTransport(nvidia_handler),
        ),
        GroqProvider(
            api_key="gsk_mock_groq_key_000000000000000000",
            environment=environment,
            max_retries=max_retries,
            transport=httpx.MockTransport(groq_handler),
        ),
        OpenRouterFreeProvider(
            api_key="sk-or-v1-mock-openrouter-000000000000",
            model=openrouter_model,
            enabled=openrouter_enabled,
            free_only=openrouter_free_only,
            environment=environment,
            max_retries=max_retries,
            transport=httpx.MockTransport(openrouter_handler),
        ),
    ]
    return FallbackManager(
        providers,
        fallback_enabled=fallback_enabled,
        circuit_breaker_threshold=cb_threshold,
        circuit_breaker_cooldown_seconds=cb_cooldown,
        cache=cache,
        environment=environment,
    )


def _ok_openrouter(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/models"):
        return _openrouter_catalog(
            [
                {
                    "id": "openrouter/free",
                    "context_length": 200000,
                    "supported_parameters": ["tools", "tool_choice"],
                    "pricing": {"prompt": "0", "completion": "0"},
                },
                {
                    "id": "nvidia/nemotron-3.5-lightning:free",
                    "context_length": 1000000,
                    "supported_parameters": ["tools", "tool_choice"],
                    "pricing": {"prompt": "0", "completion": "0"},
                },
                {
                    "id": "openai/gpt-5-paid",
                    "context_length": 128000,
                    "supported_parameters": ["tools"],
                    "pricing": {"prompt": "0.00001", "completion": "0.00003"},
                },
                {
                    "id": "mystery/no-price:free",
                    "context_length": 64000,
                    "supported_parameters": [],
                },
            ]
        )
    return _chat_ok_response("from-openrouter", prompt_tokens=20, completion_tokens=10)


# 1. Gemini successful response & token tracking
def test_gemini_success_and_token_tracking() -> None:
    mgr = _make_chain(
        gemini_handler=lambda r: _chat_ok_response("from-gemini", prompt_tokens=40, completion_tokens=15),
        nvidia_handler=lambda r: (_ for _ in ()).throw(AssertionError("should not hit nvidia")),
        groq_handler=lambda r: (_ for _ in ()).throw(AssertionError("should not hit groq")),
        openrouter_handler=_ok_openrouter,
    )
    turn = asyncio.run(
        mgr.generate_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="Hi there")],
            tools=[],
        )
    )
    assert turn.provider == "gemini"
    assert turn.text == "from-gemini"
    snap = asyncio.run(mgr.get_health_snapshot(probe_remote=False))
    gem = next(p for p in snap["providers"] if p["provider"] == "gemini")
    assert gem["metrics"]["successes"] == 1
    assert gem["metrics"]["prompt_tokens"] == 40
    assert gem["metrics"]["completion_tokens"] == 15
    assert gem["metrics"]["total_tokens"] == 55


# 2. Gemini 429 fallback to NVIDIA
def test_gemini_429_falls_back_to_nvidia() -> None:
    calls = {"gemini": 0, "nvidia": 0}

    def g_handler(r: httpx.Request) -> httpx.Response:
        calls["gemini"] += 1
        return httpx.Response(429, headers={"Retry-After": "0.01"}, text="rate limited")

    def n_handler(r: httpx.Request) -> httpx.Response:
        calls["nvidia"] += 1
        return _chat_ok_response("from-nvidia")

    mgr = _make_chain(
        gemini_handler=g_handler,
        nvidia_handler=n_handler,
        groq_handler=lambda r: _chat_ok_response("from-groq"),
        openrouter_handler=_ok_openrouter,
    )
    turn = asyncio.run(
        mgr.generate_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="hello")],
            tools=[],
        )
    )
    assert turn.provider == "nvidia"
    assert turn.text == "from-nvidia"
    assert calls["gemini"] == 2  # initial + 1 retry backoff
    assert calls["nvidia"] == 1


# 3. Gemini 500 server error fallback to NVIDIA
def test_gemini_500_falls_back_to_nvidia() -> None:
    mgr = _make_chain(
        gemini_handler=lambda r: httpx.Response(503, text="upstream down"),
        nvidia_handler=lambda r: _chat_ok_response("nvidia-backup"),
        groq_handler=lambda r: _chat_ok_response("groq-backup"),
        openrouter_handler=_ok_openrouter,
    )
    turn = asyncio.run(
        mgr.generate_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="hello")],
            tools=[],
        )
    )
    assert turn.provider == "nvidia"
    assert turn.text == "nvidia-backup"


# 4 & 5. NVIDIA failure falls back to Groq; Groq failure falls back to OpenRouter Free
def test_full_chain_failover_nvidia_to_groq_to_openrouter() -> None:
    mgr_groq = _make_chain(
        gemini_handler=lambda r: httpx.Response(429, text="quota"),
        nvidia_handler=lambda r: httpx.Response(500, text="nvidia boom"),
        groq_handler=lambda r: _chat_ok_response("from-groq"),
        openrouter_handler=_ok_openrouter,
        max_retries=0,
    )
    t1 = asyncio.run(
        mgr_groq.generate_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="hi")],
            tools=[],
        )
    )
    assert t1.provider == "groq"
    assert t1.text == "from-groq"

    mgr_or = _make_chain(
        gemini_handler=lambda r: httpx.Response(429, text="quota"),
        nvidia_handler=lambda r: httpx.Response(429, text="nvidia quota"),
        groq_handler=lambda r: httpx.Response(503, text="groq down"),
        openrouter_handler=_ok_openrouter,
        max_retries=0,
    )
    t2 = asyncio.run(
        mgr_or.generate_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="hi")],
            tools=[],
        )
    )
    assert t2.provider == "openrouter"
    assert t2.text == "from-openrouter"


# 6. All providers unavailable -> controlled error (never fabricates mock reply!)
def test_all_providers_unavailable_raises_controlled_error() -> None:
    mgr = _make_chain(
        gemini_handler=lambda r: httpx.Response(429, text="limit"),
        nvidia_handler=lambda r: httpx.Response(503, text="down"),
        groq_handler=lambda r: httpx.Response(502, text="bad gw"),
        openrouter_handler=lambda r: httpx.Response(503, text="down"),
        max_retries=0,
    )
    with pytest.raises(ProviderError) as exc_info:
        asyncio.run(
            mgr.generate_turn(
                system_prompt="sys",
                messages=[ChatMessage(role="user", content="hi")],
                tools=[],
            )
        )
    assert exc_info.value.code == "ALL_PROVIDERS_UNAVAILABLE"


# 7. Invalid API key does NOT fallback
def test_auth_error_does_not_fallback() -> None:
    nvidia_called = {"flag": False}

    def n_handler(r: httpx.Request) -> httpx.Response:
        nvidia_called["flag"] = True
        return _chat_ok_response("should-not-happen")

    mgr = _make_chain(
        gemini_handler=lambda r: httpx.Response(401, text="invalid api key"),
        nvidia_handler=n_handler,
        groq_handler=lambda r: _chat_ok_response("nope"),
        openrouter_handler=_ok_openrouter,
        max_retries=0,
    )
    with pytest.raises(ProviderError) as exc_info:
        asyncio.run(
            mgr.generate_turn(
                system_prompt="sys",
                messages=[ChatMessage(role="user", content="hi")],
                tools=[],
            )
        )
    assert exc_info.value.code == "AUTH_ERROR"
    assert nvidia_called["flag"] is False


# 8. Circuit breaker opens after threshold and recovers after cooldown
def test_circuit_breaker_opens_and_recovers() -> None:
    state = {"fail_gemini": True, "gemini_calls": 0}

    def g_handler(r: httpx.Request) -> httpx.Response:
        state["gemini_calls"] += 1
        if state["fail_gemini"]:
            return httpx.Response(500, text="fail")
        return _chat_ok_response("gemini-recovered")

    mgr = _make_chain(
        gemini_handler=g_handler,
        nvidia_handler=lambda r: _chat_ok_response("nvidia-during-open"),
        groq_handler=lambda r: _chat_ok_response("groq"),
        openrouter_handler=_ok_openrouter,
        cb_threshold=2,
        cb_cooldown=0.1,
        max_retries=0,
    )
    # 2 consecutive failures open Gemini circuit
    for _ in range(2):
        t = asyncio.run(
            mgr.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="x")], tools=[])
        )
        assert t.provider == "nvidia"
    calls_before = state["gemini_calls"]

    # Immediately next call skips Gemini (circuit OPEN)
    t3 = asyncio.run(
        mgr.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="x")], tools=[])
    )
    assert t3.provider == "nvidia"
    assert state["gemini_calls"] == calls_before

    # Wait for cooldown -> half-open probe succeeds -> circuit closes!
    state["fail_gemini"] = False
    time.sleep(0.15)
    t4 = asyncio.run(
        mgr.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="x")], tools=[])
    )
    assert t4.provider == "gemini"
    assert t4.text == "gemini-recovered"


# 9. NVIDIA free Developer Program endpoint gated in production
def test_nvidia_gated_in_production_without_license() -> None:
    mgr = _make_chain(
        gemini_handler=lambda r: httpx.Response(429, text="quota"),
        nvidia_handler=lambda r: (_ for _ in ()).throw(AssertionError("must not call unlicensed NVIDIA in prod")),
        groq_handler=lambda r: _chat_ok_response("groq-prod-ok"),
        openrouter_handler=_ok_openrouter,
        environment="production",
        nvidia_licensed=False,
        max_retries=0,
    )
    turn = asyncio.run(
        mgr.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="hi")], tools=[])
    )
    assert turn.provider == "groq"
    snap = asyncio.run(mgr.get_health_snapshot(probe_remote=False))
    nv = next(p for p in snap["providers"] if p["provider"] == "nvidia")
    assert nv["license_blocked_in_production"] is True
    assert nv["available"] is False


# 10. OpenRouter strict free-only guards (explicit :free OK, paid rejected, missing pricing rejected)
def test_openrouter_explicit_free_and_paid_and_unknown_pricing_rejection() -> None:
    # Explicit :free model allowed
    p_free = OpenRouterFreeProvider(
        api_key="sk-or-v1-test-000000000000000000000",
        model="nvidia/nemotron-3.5-lightning:free",
        free_only=True,
        max_retries=0,
        transport=httpx.MockTransport(_ok_openrouter),
    )
    ok_turn = asyncio.run(
        p_free.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="hi")], tools=[])
    )
    assert ok_turn.text == "from-openrouter"
    assert p_free.pricing_verified is True

    # Paid model rejected immediately (does NOT hit /chat/completions!)
    p_paid = OpenRouterFreeProvider(
        api_key="sk-or-v1-test-000000000000000000000",
        model="openai/gpt-5-paid",
        free_only=True,
        max_retries=0,
        transport=httpx.MockTransport(_ok_openrouter),
    )
    with pytest.raises(ProviderError) as exc_paid:
        asyncio.run(
            p_paid.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="hi")], tools=[])
        )
    assert exc_paid.value.code == "PAID_MODEL_REJECTED"

    # Even with free_only=False on non-:free ID, catalog pricing > 0 MUST reject paid model
    p_paid2 = OpenRouterFreeProvider(
        api_key="sk-or-v1-test-000000000000000000000",
        model="openai/gpt-5-paid",
        free_only=False,
        max_retries=0,
        transport=httpx.MockTransport(_ok_openrouter),
    )
    with pytest.raises(ProviderError) as exc_paid2:
        asyncio.run(
            p_paid2.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="hi")], tools=[])
        )
    assert exc_paid2.value.code == "PAID_MODEL_REJECTED"

    # Missing/unverifiable pricing rejected
    p_unknown = OpenRouterFreeProvider(
        api_key="sk-or-v1-test-000000000000000000000",
        model="mystery/no-price:free",
        free_only=True,
        max_retries=0,
        transport=httpx.MockTransport(_ok_openrouter),
    )
    with pytest.raises(ProviderError) as exc_unk:
        asyncio.run(
            p_unknown.generate_turn(system_prompt="s", messages=[ChatMessage(role="user", content="hi")], tools=[])
        )
    assert exc_unk.value.code == "PRICING_UNVERIFIED"


# 11. Cache hit, miss, expiration & transactional exclusion
def test_response_cache_hit_miss_ttl_and_transactional_guard() -> None:
    cache = AIResponseCache(enabled=True, ttl_seconds=0.15)
    calls = {"count": 0}

    def g_handler(r: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return _chat_ok_response(f"reply-{calls['count']}")

    mgr = _make_chain(
        gemini_handler=g_handler,
        nvidia_handler=lambda r: _chat_ok_response("nv"),
        groq_handler=lambda r: _chat_ok_response("gq"),
        openrouter_handler=_ok_openrouter,
        cache=cache,
        max_retries=0,
    )
    msgs = [ChatMessage(role="user", content="What cuisines are popular in India?")]
    t1 = asyncio.run(mgr.generate_turn(system_prompt="sys", messages=msgs, tools=[]))
    t2 = asyncio.run(mgr.generate_turn(system_prompt="sys", messages=msgs, tools=[]))
    assert t1.text == "reply-1" and t2.text == "reply-1"
    assert calls["count"] == 1
    assert cache.hits == 1 and cache.misses == 1

    # Expires after TTL
    time.sleep(0.2)
    t3 = asyncio.run(mgr.generate_turn(system_prompt="sys", messages=msgs, tools=[]))
    assert t3.text == "reply-2"
    assert calls["count"] == 2

    # Transactional message is NEVER cacheable
    tx_msgs = [ChatMessage(role="user", content="Please place_order and confirm my cart")]
    assert is_cacheable_request(tx_msgs) is False
    assert build_cache_key(system_prompt="a", messages=msgs, tools=[], max_output_tokens=100) != build_cache_key(
        system_prompt="b", messages=msgs, tools=[], max_output_tokens=100
    )


# 12. Streaming fallback with zero duplicate text + MCP tool call compatibility
def test_streaming_fallback_and_tool_call_compatibility() -> None:
    def g_stream_fail(r: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="quota")

    def n_stream_ok(r: httpx.Request) -> httpx.Response:
        sse = (
            'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1",'
            '"function":{"name":"search_restaurants","arguments":"{\\"city\\":\\"Pune\\"}"}}]}}]}\n\n'
            'data: {"choices":[{"delta":{"content":"Found spots!"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            content=sse.encode("utf-8"),
        )

    mgr = _make_chain(
        gemini_handler=g_stream_fail,
        nvidia_handler=n_stream_ok,
        groq_handler=lambda r: _chat_ok_response("gq"),
        openrouter_handler=_ok_openrouter,
        max_retries=0,
    )

    async def _collect() -> list[StreamChunk]:
        return [
            ch
            async for ch in mgr.stream_turn(
                system_prompt="sys",
                messages=[ChatMessage(role="user", content="Find Pune food")],
                tools=SAMPLE_TOOLS,
            )
        ]

    chunks = asyncio.run(_collect())
    tcs = [c.tool_call for c in chunks if c.kind == "tool_call" and c.tool_call is not None]
    texts = "".join(c.text for c in chunks if c.kind == "text_delta")
    assert len(tcs) == 1 and tcs[0].name == "search_restaurants" and tcs[0].arguments == {"city": "Pune"}
    assert texts == "Found spots!"


# 13. Secret redaction & GET /api/ai/health endpoint contract
def test_secret_redaction_and_ai_health_endpoint() -> None:
    reset_provider_cache()
    samples = [
        "AQ.SyntheticFakeGeminiKeyForRedactionTest0000000",
        "nvapi-SyntheticFakeNvidiaKeyForRedactionTest000000",
        "gsk_SyntheticFakeGroqKeyForRedactionTest00000000",
        "sk-or-v1-SyntheticFakeOpenRouterKeyForRedaction000000",
    ]
    for s in samples:
        assert s not in redact_secrets(f"leak: {s}")

    # Test /api/ai/health without hitting network (probe=false)
    test_settings = Settings(
        _env_file=None,
        ai_provider="gemini",
        gemini_api_key="AQ.test-key-00000000000000000000000",
        nvidia_api_key="nvapi-test-key-000000000000000000000",
        groq_api_key="gsk_test_key_0000000000000000000000",
        openrouter_api_key="sk-or-v1-test-key-000000000000000000",
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        client = TestClient(app)
        resp = client.get("/api/ai/health?probe=false")
        assert resp.status_code == 200
        body = resp.json()
        assert body["priority_chain"] == ["gemini", "nvidia", "groq", "openrouter"]
        assert body["fallback_enabled"] is True
        assert "cache" in body
        assert len(body["providers"]) == 4
        # Ensure zero secrets appear in JSON response
        raw = resp.text
        assert "AQ.test" not in raw and "nvapi-test" not in raw and "gsk_test" not in raw and "sk-or-v1-test" not in raw
    finally:
        app.dependency_overrides.clear()
        reset_provider_cache()
