"""Portable, authenticated OpenAI-compatible remote inference adapter.

Supports Google Gemini API (`https://generativelanguage.googleapis.com/v1beta/openai`)
as the default cloud inference provider, any other OpenAI-compatible remote endpoint,
and optional local Ollama experimentation (`AI_PROVIDER=local`).
Never downloads weights locally, never depends on Colab, and never leaks API keys or PII.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlparse

import httpx

logger = logging.getLogger("twiggy.ai")

from .base import (
    AssistantTurn,
    ChatMessage,
    ProviderError,
    ProviderHealth,
    StreamChunk,
    ToolCallRequest,
    ToolDefinition,
    UsageMetadata,
)

_QWEN_TOOL_CALL_RE = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL)


def _normalize_base_url(base_url: str) -> str:
    cleaned = (base_url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("REMOTE_AI_BASE_URL must be a valid http:// or https:// URL.")
    return cleaned


def _redact_key(text: str, api_key: str) -> str:
    if not text:
        return text
    if api_key and len(api_key) >= 4:
        return text.replace(api_key, "[REDACTED]")
    return text


def _parse_json_object(raw: str | dict[str, Any]) -> dict[str, Any]:
    if isinstance(raw, dict):
        return dict(raw)
    if not isinstance(raw, str) or not raw.strip():
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("Tool call arguments must decode to a JSON object.")
    return parsed


def _parse_qwen_inline_tool_calls(text: str) -> tuple[str, list[ToolCallRequest]]:
    """Parse fallback Qwen2.5 <tool_call>{...}</tool_call> blocks when not structured."""
    if not text or "<tool_call>" not in text:
        return text, []
    extracted: list[ToolCallRequest] = []
    for idx, raw_block in enumerate(_QWEN_TOOL_CALL_RE.findall(text)):
        try:
            obj = json.loads(raw_block)
        except json.JSONDecodeError:
            continue
        name = obj.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        try:
            args = _parse_json_object(obj.get("arguments", {}))
        except Exception:
            continue
        extracted.append(
            ToolCallRequest(
                id=str(obj.get("id") or f"qwen_tc_{idx + 1}"),
                name=name.strip(),
                arguments=args,
            )
        )
    if not extracted:
        return text, []
    cleaned = _QWEN_TOOL_CALL_RE.sub("", text).strip()
    return cleaned, extracted


def _format_messages(system_prompt: str, messages: list[ChatMessage]) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    if system_prompt:
        formatted.append({"role": "system", "content": system_prompt})
    for msg in messages:
        if msg.role == "tool":
            formatted.append(
                {
                    "role": "tool",
                    "tool_call_id": msg.tool_call_id or "tool_call",
                    "name": msg.tool_name or "tool",
                    "content": msg.content,
                }
            )
        elif msg.role == "assistant" and msg.tool_calls:
            formatted.append(
                {
                    "role": "assistant",
                    "content": msg.content or None,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                            },
                            **({"extra_content": tc.extra_content} if tc.extra_content else {}),
                        }
                        for tc in msg.tool_calls
                    ],
                }
            )
        else:
            formatted.append({"role": msg.role, "content": msg.content})
    return formatted


def _format_tools(tools: list[ToolDefinition]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.input_schema,
            },
        }
        for tool in tools
    ]


def _normalize_model_id(model_id: str) -> str:
    """Strip Gemini's leading 'models/' prefix when comparing listed model IDs."""
    cleaned = (model_id or "").strip()
    if cleaned.startswith("models/"):
        return cleaned[len("models/") :]
    return cleaned


def _extract_usage(raw_usage: dict[str, Any] | None) -> UsageMetadata | None:
    if not isinstance(raw_usage, dict):
        return None
    return UsageMetadata(
        prompt_tokens=raw_usage.get("prompt_tokens"),
        completion_tokens=raw_usage.get("completion_tokens"),
        total_tokens=raw_usage.get("total_tokens"),
    )


class RemoteInferenceProvider:
    """OpenAI-compatible authenticated remote LLM provider for Qwen2.5 & compatible servers."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str = "",
        environment: str = "development",
        name: str = "remote",
        timeout_seconds: float = 180.0,
        max_retries: int = 2,
        temperature: float = 0.0,
        repetition_penalty: float | None = None,
        supports_tools: bool = True,
        supports_streaming: bool = True,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.name = name
        self.model = (model or "").strip()
        self.environment = (environment or "development").strip().lower()
        self.supports_tools = supports_tools
        self.supports_streaming = supports_streaming
        self._timeout_seconds = max(5.0, float(timeout_seconds))
        self._max_retries = max(0, int(max_retries))
        self._temperature = float(temperature)
        self._repetition_penalty = repetition_penalty
        self._api_key = (api_key or "").strip()
        self._transport = transport
        self._config_error: str | None = None

        try:
            self._base_url = _normalize_base_url(base_url)
        except ValueError as exc:
            self._base_url = ""
            self._config_error = str(exc)

        if not self._config_error:
            if not self._base_url:
                self._config_error = "REMOTE_AI_BASE_URL is not configured."
            elif not self.model:
                self._config_error = "REMOTE_AI_MODEL is not configured."
            elif (
                self.name in ("remote", "gemini", "nvidia", "groq", "openrouter")
                and not self._api_key
            ):
                self._config_error = (
                    f"{self.name.upper()}_API_KEY is required when using provider '{self.name}'."
                )
            elif self.environment == "production" and self.name != "local" and not self._api_key:
                self._config_error = (
                    "REMOTE_AI_API_KEY is required when AI_ENVIRONMENT=production."
                )

    @property
    def is_configured(self) -> bool:
        return self._config_error is None

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _build_payload(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int,
        stream: bool,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": _format_messages(system_prompt, messages),
            "max_tokens": max_output_tokens,
            "temperature": self._temperature,
            "stream": stream,
        }
        if self._repetition_penalty is not None:
            payload["repetition_penalty"] = self._repetition_penalty
        if tools and self.supports_tools:
            payload["tools"] = _format_tools(tools)
            payload["tool_choice"] = "auto"
        return payload

    def _ensure_configured(self) -> None:
        if self._config_error is not None:
            raise ProviderError(
                "PROVIDER_NOT_CONFIGURED",
                self._config_error,
                provider=self.name,
                model=self.model or "unconfigured",
                retryable=False,
            )

    def _map_http_error(self, response: httpx.Response) -> ProviderError:
        status = response.status_code
        retry_after_raw = response.headers.get("Retry-After")
        retry_after: float | None = None
        if retry_after_raw:
            try:
                retry_after = float(retry_after_raw)
            except ValueError:
                retry_after = None

        snippet = _redact_key(response.text[:300], self._api_key)
        if status in (401, 403):
            return ProviderError(
                "AUTH_ERROR",
                f"Remote inference authentication failed (HTTP {status}).",
                provider=self.name,
                model=self.model,
                retryable=False,
            )
        if status == 429:
            return ProviderError(
                "RATE_LIMITED",
                "Remote inference endpoint rate-limited the request (HTTP 429).",
                provider=self.name,
                model=self.model,
                retryable=True,
                retry_after_seconds=retry_after,
            )
        if 500 <= status <= 599:
            return ProviderError(
                "SERVER_ERROR",
                f"Remote inference server error (HTTP {status}).",
                provider=self.name,
                model=self.model,
                retryable=True,
                retry_after_seconds=retry_after,
            )
        return ProviderError(
            "BAD_REQUEST",
            f"Remote inference request failed (HTTP {status}): {snippet}",
            provider=self.name,
            model=self.model,
            retryable=False,
        )

    def _client(self, timeout_seconds: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            transport=self._transport,
        )

    async def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
    ) -> AssistantTurn:
        self._ensure_configured()
        url = f"{self._base_url}/chat/completions"
        payload = self._build_payload(
            system_prompt=system_prompt,
            messages=messages,
            tools=tools,
            max_output_tokens=max_output_tokens,
            stream=False,
        )
        eff_timeout = max(5.0, float(timeout_seconds or self._timeout_seconds))
        last_error: ProviderError | None = None
        op_started = time.perf_counter()

        for attempt in range(self._max_retries + 1):
            try:
                async with self._client(eff_timeout) as client:
                    response = await client.post(url, headers=self._headers(), json=payload)
            except httpx.TimeoutException as exc:
                last_error = ProviderError(
                    "TIMEOUT",
                    "Remote inference request timed out.",
                    provider=self.name,
                    model=self.model,
                    retryable=True,
                )
                logger.warning(
                    "ai_request_timeout provider=%s model=%s op=generate_turn attempt=%d/%d",
                    self.name,
                    self.model,
                    attempt + 1,
                    self._max_retries + 1,
                )
                if attempt >= self._max_retries:
                    raise last_error from exc
                await asyncio.sleep(min(2.0**attempt * 0.25, 4.0))
                continue
            except httpx.HTTPError as exc:
                msg = _redact_key(str(exc), self._api_key)
                last_error = ProviderError(
                    "CONNECTION_ERROR",
                    f"Unable to reach remote inference endpoint: {msg}",
                    provider=self.name,
                    model=self.model,
                    retryable=True,
                )
                logger.warning(
                    "ai_request_connection_error provider=%s model=%s op=generate_turn attempt=%d/%d",
                    self.name,
                    self.model,
                    attempt + 1,
                    self._max_retries + 1,
                )
                if attempt >= self._max_retries:
                    raise last_error from exc
                await asyncio.sleep(min(2.0**attempt * 0.25, 4.0))
                continue

            if response.status_code >= 400:
                err = self._map_http_error(response)
                logger.warning(
                    "ai_request_error provider=%s model=%s op=generate_turn status=%d code=%s attempt=%d/%d",
                    self.name,
                    self.model,
                    response.status_code,
                    err.code,
                    attempt + 1,
                    self._max_retries + 1,
                )
                if not err.retryable or attempt >= self._max_retries:
                    raise err
                wait_s = err.retry_after_seconds
                await asyncio.sleep(min(wait_s if wait_s is not None else 2.0**attempt * 0.25, 4.0))
                last_error = err
                continue

            try:
                data = response.json()
                choice = data["choices"][0]
                message = choice["message"]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise ProviderError(
                    "MALFORMED_RESPONSE",
                    "Remote inference server returned malformed JSON.",
                    provider=self.name,
                    model=self.model,
                    retryable=False,
                ) from exc

            raw_text = message.get("content") or ""
            if not isinstance(raw_text, str):
                raw_text = ""

            parsed_calls: list[ToolCallRequest] = []
            for idx, tc in enumerate(message.get("tool_calls") or []):
                fn = tc.get("function") or {}
                fn_name = fn.get("name")
                if not isinstance(fn_name, str) or not fn_name.strip():
                    continue
                try:
                    args = _parse_json_object(fn.get("arguments", "{}"))
                except Exception as exc:
                    raise ProviderError(
                        "MALFORMED_TOOL_ARGS",
                        f"Remote model returned invalid JSON arguments for tool '{fn_name}'.",
                        provider=self.name,
                        model=self.model,
                        retryable=False,
                    ) from exc
                extra_content = tc.get("extra_content")
                parsed_calls.append(
                    ToolCallRequest(
                        id=str(tc.get("id") or f"tc_{idx + 1}"),
                        name=fn_name.strip(),
                        arguments=args,
                        extra_content=extra_content if isinstance(extra_content, dict) else None,
                    )
                )

            if not parsed_calls and "<tool_call>" in raw_text:
                raw_text, parsed_calls = _parse_qwen_inline_tool_calls(raw_text)

            usage = _extract_usage(data.get("usage"))
            latency_ms = int((time.perf_counter() - op_started) * 1000)
            logger.info(
                "ai_request_ok provider=%s model=%s op=generate_turn latency_ms=%d "
                "prompt_tokens=%s completion_tokens=%s total_tokens=%s tool_calls=%d",
                self.name,
                str(data.get("model") or self.model),
                latency_ms,
                usage.prompt_tokens if usage else None,
                usage.completion_tokens if usage else None,
                usage.total_tokens if usage else None,
                len(parsed_calls),
            )
            return AssistantTurn(
                text=raw_text.strip(),
                tool_calls=parsed_calls,
                provider=self.name,
                model=str(data.get("model") or self.model),
                usage=usage,
                finish_reason=choice.get("finish_reason"),
            )

        raise last_error or ProviderError(
            "UNKNOWN_ERROR",
            "Remote inference failed after retries.",
            provider=self.name,
            model=self.model,
            retryable=False,
        )

    async def stream_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
    ) -> AsyncIterator[StreamChunk]:
        self._ensure_configured()
        url = f"{self._base_url}/chat/completions"
        payload = self._build_payload(
            system_prompt=system_prompt,
            messages=messages,
            tools=tools,
            max_output_tokens=max_output_tokens,
            stream=True,
        )
        eff_timeout = max(5.0, float(timeout_seconds or self._timeout_seconds))
        tc_buffers: dict[int, dict[str, Any]] = {}
        full_text_parts: list[str] = []
        final_usage: UsageMetadata | None = None
        op_started = time.perf_counter()
        emitted_any = False

        for attempt in range(self._max_retries + 1):
            try:
                async with self._client(eff_timeout) as client:
                    async with client.stream(
                        "POST", url, headers=self._headers(), json=payload
                    ) as resp:
                        if resp.status_code >= 400:
                            await resp.aread()
                            err = self._map_http_error(resp)
                            logger.warning(
                                "ai_stream_error provider=%s model=%s status=%d code=%s attempt=%d/%d",
                                self.name,
                                self.model,
                                resp.status_code,
                                err.code,
                                attempt + 1,
                                self._max_retries + 1,
                            )
                            if err.retryable and attempt < self._max_retries and not emitted_any:
                                wait_s = err.retry_after_seconds
                                await asyncio.sleep(
                                    min(
                                        wait_s if wait_s is not None else 2.0**attempt * 0.25,
                                        4.0,
                                    )
                                )
                                continue
                            raise err

                        async for line in resp.aiter_lines():
                            stripped = line.strip()
                            if not stripped or not stripped.startswith("data:"):
                                continue
                            data_str = stripped[5:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                event = json.loads(data_str)
                            except json.JSONDecodeError as exc:
                                raise ProviderError(
                                    "MALFORMED_STREAM",
                                    "Remote inference server sent invalid SSE JSON.",
                                    provider=self.name,
                                    model=self.model,
                                    retryable=False,
                                ) from exc

                            if event.get("usage"):
                                final_usage = _extract_usage(event.get("usage"))
                            choices = event.get("choices") or []
                            if not choices:
                                continue
                            delta = choices[0].get("delta") or {}

                            content_delta = delta.get("content")
                            if isinstance(content_delta, str) and content_delta:
                                full_text_parts.append(content_delta)
                                # Buffer inline <tool_call> tags rather than streaming raw XML
                                joined_so_far = "".join(full_text_parts)
                                if "<tool_call>" not in joined_so_far:
                                    emitted_any = True
                                    yield StreamChunk(kind="text_delta", text=content_delta)

                            for tc_delta in delta.get("tool_calls") or []:
                                idx = int(tc_delta.get("index", 0))
                                buf = tc_buffers.setdefault(
                                    idx, {"id": "", "name": "", "arguments": ""}
                                )
                                if tc_delta.get("id"):
                                    buf["id"] = str(tc_delta["id"])
                                if isinstance(tc_delta.get("extra_content"), dict):
                                    buf["extra_content"] = tc_delta["extra_content"]
                                fn = tc_delta.get("function") or {}
                                if fn.get("name"):
                                    buf["name"] += str(fn["name"])
                                if fn.get("arguments"):
                                    buf["arguments"] += str(fn["arguments"])
                break
            except ProviderError:
                raise
            except httpx.TimeoutException as exc:
                logger.warning(
                    "ai_stream_timeout provider=%s model=%s attempt=%d/%d emitted=%s",
                    self.name,
                    self.model,
                    attempt + 1,
                    self._max_retries + 1,
                    emitted_any,
                )
                if not emitted_any and attempt < self._max_retries:
                    await asyncio.sleep(min(2.0**attempt * 0.25, 4.0))
                    continue
                raise ProviderError(
                    "TIMEOUT",
                    "Remote inference stream timed out.",
                    provider=self.name,
                    model=self.model,
                    retryable=True,
                ) from exc
            except httpx.HTTPError as exc:
                msg = _redact_key(str(exc), self._api_key)
                logger.warning(
                    "ai_stream_connection_error provider=%s model=%s attempt=%d/%d emitted=%s",
                    self.name,
                    self.model,
                    attempt + 1,
                    self._max_retries + 1,
                    emitted_any,
                )
                if not emitted_any and attempt < self._max_retries:
                    await asyncio.sleep(min(2.0**attempt * 0.25, 4.0))
                    continue
                raise ProviderError(
                    "CONNECTION_ERROR",
                    f"Remote inference stream interrupted: {msg}",
                    provider=self.name,
                    model=self.model,
                    retryable=True,
                ) from exc

        latency_ms = int((time.perf_counter() - op_started) * 1000)
        logger.info(
            "ai_stream_ok provider=%s model=%s latency_ms=%d "
            "prompt_tokens=%s completion_tokens=%s total_tokens=%s tool_calls=%d",
            self.name,
            self.model,
            latency_ms,
            final_usage.prompt_tokens if final_usage else None,
            final_usage.completion_tokens if final_usage else None,
            final_usage.total_tokens if final_usage else None,
            len(tc_buffers),
        )

        if tc_buffers:
            for idx in sorted(tc_buffers.keys()):
                buf = tc_buffers[idx]
                if not buf["name"].strip():
                    continue
                try:
                    args = _parse_json_object(buf["arguments"] or "{}")
                except Exception as exc:
                    raise ProviderError(
                        "MALFORMED_TOOL_ARGS",
                        f"Streamed invalid JSON arguments for tool '{buf['name']}'.",
                        provider=self.name,
                        model=self.model,
                        retryable=False,
                    ) from exc
                yield StreamChunk(
                    kind="tool_call",
                    tool_call=ToolCallRequest(
                        id=buf["id"] or f"tc_{idx + 1}",
                        name=buf["name"].strip(),
                        arguments=args,
                        extra_content=buf.get("extra_content")
                        if isinstance(buf.get("extra_content"), dict)
                        else None,
                    ),
                )
        else:
            joined = "".join(full_text_parts)
            if "<tool_call>" in joined:
                cleaned, inline_calls = _parse_qwen_inline_tool_calls(joined)
                for tc in inline_calls:
                    yield StreamChunk(kind="tool_call", tool_call=tc)
                if cleaned:
                    yield StreamChunk(kind="text_delta", text=cleaned)

        yield StreamChunk(kind="done", usage=final_usage)

    async def health_check(self) -> ProviderHealth:
        if self._config_error is not None:
            return ProviderHealth(
                provider=self.name,
                model=self.model or "unconfigured",
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail=self._config_error,
                quota_remaining="unknown",
            )

        url = f"{self._base_url}/models"
        started = time.perf_counter()
        try:
            async with self._client(min(self._timeout_seconds, 10.0)) as client:
                resp = await client.get(url, headers=self._headers())
            latency_ms = int((time.perf_counter() - started) * 1000)
        except httpx.TimeoutException:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail="Health check timed out.",
                quota_remaining="unknown",
            )
        except httpx.HTTPError as exc:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail=f"Connection error: {_redact_key(str(exc), self._api_key)}",
                quota_remaining="unknown",
            )

        if resp.status_code in (401, 403):
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail=f"Authentication failed (HTTP {resp.status_code}).",
                quota_remaining="unknown",
            )
        if resp.status_code >= 400:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail=f"Endpoint returned HTTP {resp.status_code}.",
                quota_remaining="unknown",
            )

        try:
            body = resp.json()
            model_ids = [
                _normalize_model_id(str(item.get("id")))
                for item in (body.get("data") or [])
                if isinstance(item, dict) and item.get("id")
            ]
        except Exception:
            model_ids = []

        target_model = _normalize_model_id(self.model)
        if model_ids and target_model not in model_ids and self.model not in model_ids:
            return ProviderHealth(
                provider=self.name,
                model=self.model,
                available=False,
                supports_tools=self.supports_tools,
                supports_streaming=self.supports_streaming,
                detail=(
                    f"Configured model '{self.model}' not listed by remote endpoint "
                    f"(latency {latency_ms} ms)."
                ),
                quota_remaining="unknown",
            )

        logger.info(
            "ai_health_ok provider=%s model=%s latency_ms=%d",
            self.name,
            self.model,
            latency_ms,
        )
        return ProviderHealth(
            provider=self.name,
            model=self.model,
            available=True,
            supports_tools=self.supports_tools,
            supports_streaming=self.supports_streaming,
            detail=f"Connected (latency {latency_ms} ms).",
            quota_remaining="unknown",
        )
