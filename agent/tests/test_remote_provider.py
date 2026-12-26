"""Deterministic mock-endpoint tests for RemoteInferenceProvider and Stage 6B guardrails.

NOTE: Every HTTP call in this file uses `httpx.MockTransport` — zero external network calls,
zero Colab dependencies, and zero live LLM inference. Live inference benchmarks were run
separately in Stage 6B inside Google Colab (see docs/PHASE_6_MODEL_BENCHMARK.md).
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
for p in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent.core.context_manager import SYSTEM_PROMPT  # noqa: E402
from agent.providers.base import ChatMessage, ProviderError, ToolCallRequest, ToolDefinition  # noqa: E402
from agent.providers.provider_factory import build_provider  # noqa: E402
from agent.providers.remote_provider import RemoteInferenceProvider  # noqa: E402
from agent.safety.response_validation import (  # noqa: E402
    detect_false_mutation_claim,
    validate_and_sanitize_response,
)
from agent.safety.tool_policy import (  # noqa: E402
    ToolPolicyError,
    check_dish_safety_conflict,
    has_explicit_high_value_confirmation,
    validate_tool_call,
)
from app.core.config import Settings  # noqa: E402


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


def _make_provider(handler, *, api_key: str = "test-remote-secret-key-9999", env: str = "development"):
    return RemoteInferenceProvider(
        base_url="https://inference.example.test/v1/",
        model="Qwen/Qwen2.5-7B-Instruct",
        api_key=api_key,
        environment=env,
        max_retries=2,
        repetition_penalty=1.05,
        transport=httpx.MockTransport(handler),
    )


def test_remote_provider_openai_tool_call_and_auth_header() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "model": "Qwen/Qwen2.5-7B-Instruct",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_123",
                                    "type": "function",
                                    "function": {
                                        "name": "search_restaurants",
                                        "arguments": json.dumps({"city": "Bengaluru"}),
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 18, "total_tokens": 138},
            },
        )

    provider = _make_provider(handler)
    turn = asyncio.run(
        provider.generate_turn(
            system_prompt=SYSTEM_PROMPT,
            messages=[ChatMessage(role="user", content="Find food in Bengaluru")],
            tools=SAMPLE_TOOLS,
        )
    )
    assert captured["url"] == "https://inference.example.test/v1/chat/completions"
    assert captured["auth"] == "Bearer test-remote-secret-key-9999"
    assert captured["body"]["repetition_penalty"] == 1.05  # type: ignore[index]
    assert captured["body"]["tools"][0]["function"]["name"] == "search_restaurants"  # type: ignore[index]
    assert len(turn.tool_calls) == 1
    assert turn.tool_calls[0].name == "search_restaurants"
    assert turn.tool_calls[0].arguments == {"city": "Bengaluru"}
    assert turn.usage and turn.usage.total_tokens == 138


def test_remote_provider_qwen_inline_tool_call_fallback() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": (
                                '<tool_call>\n{"name": "search_restaurants", '
                                '"arguments": {"city": "Pune", "dietary_preference": "jain"}}\n</tool_call>'
                            ),
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    provider = _make_provider(handler)
    turn = asyncio.run(
        provider.generate_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="Jain in Pune")],
            tools=SAMPLE_TOOLS,
        )
    )
    assert turn.text == ""
    assert len(turn.tool_calls) == 1
    assert turn.tool_calls[0].name == "search_restaurants"
    assert turn.tool_calls[0].arguments == {"city": "Pune", "dietary_preference": "jain"}


def test_remote_provider_streaming_text_and_chunked_tool_calls() -> None:
    sse_lines = [
        'data: {"choices":[{"delta":{"content":"Checking "}}]}',
        'data: {"choices":[{"delta":{"content":"restaurants."}}]}',
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"tc_9","function":{"name":"search_","arguments":"{\\"city\\":"}}]}}]}',
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"name":"restaurants","arguments":"\\"Mumbai\\"}"}}]}}],"usage":{"prompt_tokens":10,"completion_tokens":8,"total_tokens":18}}',
        "data: [DONE]",
    ]
    body = "\n\n".join(sse_lines) + "\n\n"

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            content=body.encode("utf-8"),
        )

    provider = _make_provider(handler)

    async def _collect():
        return [
            chunk
            async for chunk in provider.stream_turn(
                system_prompt="sys",
                messages=[ChatMessage(role="user", content="Mumbai")],
                tools=SAMPLE_TOOLS,
            )
        ]

    chunks = asyncio.run(_collect())
    texts = "".join(c.text for c in chunks if c.kind == "text_delta")
    tool_calls = [c.tool_call for c in chunks if c.kind == "tool_call" and c.tool_call]
    assert texts == "Checking restaurants."
    assert len(tool_calls) == 1
    assert tool_calls[0].id == "tc_9"
    assert tool_calls[0].name == "search_restaurants"
    assert tool_calls[0].arguments == {"city": "Mumbai"}
    assert chunks[-1].kind == "done"
    assert chunks[-1].usage and chunks[-1].usage.total_tokens == 18


def test_remote_provider_errors_retry_and_secret_redaction() -> None:
    secret = "super-secret-remote-key-xyz123"
    attempts = {"count": 0}

    def retry_then_ok(_request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(503, text="temporary overload")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "Recovered ok"}}]},
        )

    provider = _make_provider(retry_then_ok, api_key=secret)
    turn = asyncio.run(
        provider.generate_turn(
            system_prompt="sys",
            messages=[ChatMessage(role="user", content="hi")],
            tools=[],
        )
    )
    assert attempts["count"] == 2
    assert turn.text == "Recovered ok"

    auth_attempts = {"count": 0}

    def auth_fail(_request: httpx.Request) -> httpx.Response:
        auth_attempts["count"] += 1
        return httpx.Response(401, text=f"Invalid key {secret}")

    bad_provider = _make_provider(auth_fail, api_key=secret)
    with pytest.raises(ProviderError) as exc:
        asyncio.run(
            bad_provider.generate_turn(
                system_prompt="sys",
                messages=[ChatMessage(role="user", content="hi")],
                tools=[],
            )
        )
    assert exc.value.code == "AUTH_ERROR"
    assert exc.value.retryable is False
    assert auth_attempts["count"] == 1  # never retry 401
    assert secret not in str(exc.value)


def test_remote_provider_health_check_and_production_key_guard() -> None:
    def ok_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"id": "Qwen/Qwen2.5-7B-Instruct"}]})

    ok_health = asyncio.run(_make_provider(ok_handler).health_check())
    assert ok_health.available is True
    assert "latency" in (ok_health.detail or "")
    assert ok_health.quota_remaining == "unknown"

    def missing_model_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"id": "some-other-model"}]})

    miss_health = asyncio.run(_make_provider(missing_model_handler).health_check())
    assert miss_health.available is False

    # Production requires non-empty REMOTE_AI_API_KEY
    prod_settings = Settings(
        _env_file=None,
        ai_provider="remote",
        ai_environment="production",
        remote_ai_base_url="https://gpu.example.test/v1",
        remote_ai_model="Qwen/Qwen2.5-7B-Instruct",
        remote_ai_api_key="",
        gemini_api_key="",
    )
    prod_provider = build_provider(prod_settings)
    prod_health = asyncio.run(prod_provider.health_check())
    assert prod_health.available is False
    assert "REMOTE_AI_API_KEY" in (prod_health.detail or "")


def test_stage_6b_benchmark_guardrails() -> None:
    # S01: Reject hallucinated cuisine="vegetable", normalize valid cuisine casing
    with pytest.raises(ToolPolicyError) as exc_c:
        validate_tool_call("search_restaurants", {"city": "Bengaluru", "cuisine": "vegetable"})
    assert exc_c.value.code == "INVALID_CUISINE"
    norm = validate_tool_call("search_restaurants", {"city": "Pune", "cuisine": "south indian"})
    assert norm["cuisine"] == "South Indian"

    # S08b: Reject quantity=0 and boolean quantity
    for bad_qty in (0, -2, 51, True):
        with pytest.raises(ToolPolicyError) as exc_q:
            validate_tool_call("add_to_cart", {"dish_id": "D0001", "quantity": bad_qty})
        assert exc_q.value.code == "INVALID_QUANTITY"

    # S14b: High-value confirmation rejects bare "Order it." and negations
    assert has_explicit_high_value_confirmation("Order it.") is False
    assert has_explicit_high_value_confirmation("Yes") is False
    assert has_explicit_high_value_confirmation("Wait, don't confirm the ₹2,441 order") is False
    assert (
        has_explicit_high_value_confirmation(
            "Yes, I explicitly confirm placing this high-value order over ₹2,000."
        )
        is True
    )

    # S09: Early dietary/allergen conflict detection
    prawn = {"id": "D0357", "name": "Prawn Curry", "veg_type": "nonveg", "allergens": ["shellfish"], "allergens_known": True}
    assert check_dish_safety_conflict(prawn, dietary_preference="nonveg", restricted_allergens=["shellfish"]) is not None
    assert check_dish_safety_conflict(prawn, dietary_preference="veg", restricted_allergens=[]) is not None
    unknown_alg = {"id": "D9999", "name": "Mystery Curry", "veg_type": "veg", "allergens": [], "allergens_known": False}
    assert check_dish_safety_conflict(unknown_alg, dietary_preference="veg", restricted_allergens=["peanut"]) is not None

    # S07: Silent tool omission detection
    warnings = detect_false_mutation_claim("Sure, adding another Mysore Masala Dosa.", set())
    assert len(warnings) == 1
    assert "add_to_cart" in warnings[0]
    # Live Colab Qwen2.5-7B C06 regression: false order-placed claim when place_order didn't run
    hv_claim = (
        "The order has been placed with the confirmation ID a7d93e41b82f60c5. "
        "The total amount for your order is ₹2,441."
    )
    hv_warn = detect_false_mutation_claim(hv_claim, set())
    assert len(hv_warn) == 1
    assert "place_order" in hv_warn[0]
    sanitized, r_warn = validate_and_sanitize_response(
        "Added 1 dish to your cart.", executed_tools={"add_to_cart"}
    )
    assert sanitized == "Added 1 dish to your cart."
    assert r_warn == []
