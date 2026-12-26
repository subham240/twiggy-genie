"""Multi-round agent orchestrator with Stage 6B guardrails and SSE streaming (Stage 6C)."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.orm import Session

from agent.core.context_manager import ContextManager
from agent.core.conversation_manager import ConversationManager
from agent.core.response_builder import AgentTurnResponse, ToolExecutionSummary
from agent.mcp.client import MCPToolResult, TwiggyMCPClient
from agent.mcp.tool_executor import ToolExecutor
from agent.providers.base import ChatMessage, LLMProvider, ProviderError, ToolCallRequest, ToolDefinition
from agent.safety.input_validation import redact_secrets, validate_user_message
from agent.safety.response_validation import validate_and_sanitize_response
from agent.safety.tool_policy import (
    check_dish_safety_conflict,
    has_explicit_high_value_confirmation,
    validate_tool_call,
    wrap_untrusted_tool_result,
)
from app.repositories.user_repository import UserAllergenRepository, UserRepository


def _extract_known_dishes_from_invocations(invocations: list[Any]) -> dict[str, dict[str, Any]]:
    dishes: dict[str, dict[str, Any]] = {}
    for inv in invocations:
        if getattr(inv, "tool_name", None) != "get_menu" or getattr(inv, "is_error", False):
            continue
        payload = getattr(inv, "result_json", None) or {}
        for item in payload.get("items") or []:
            if isinstance(item, dict) and item.get("id"):
                dishes[str(item["id"])] = item
    return dishes


def _latest_preview_requires_high_value(
    invocations: list[Any],
    *,
    threshold_inr: int,
) -> bool:
    for inv in reversed(invocations):
        if getattr(inv, "tool_name", None) != "preview_order" or getattr(inv, "is_error", False):
            continue
        payload = getattr(inv, "result_json", None) or {}
        if payload.get("requires_high_value_confirmation") is True:
            return True
        if payload.get("requires_additional_confirmation") is True:
            return True
        total = payload.get("total_inr")
        if isinstance(total, (int, float)) and total > threshold_inr:
            return True
        return False
    return False


class AgentOrchestrator:
    """Runs bounded multi-round tool-calling turns via MCP with full persistence & safety."""

    def __init__(
        self,
        *,
        provider: LLMProvider,
        mcp_client: TwiggyMCPClient,
        max_tool_rounds: int = 4,
        max_output_tokens: int = 512,
        timeout_seconds: float = 90.0,
        max_context_messages: int = 20,
        high_value_threshold_inr: int = 2000,
    ) -> None:
        self._provider = provider
        self._mcp_client = mcp_client
        self._tool_executor = ToolExecutor(mcp_client)
        self._context = ContextManager(max_messages=max_context_messages)
        self._max_tool_rounds = max(1, max_tool_rounds)
        self._max_output_tokens = max_output_tokens
        self._timeout_seconds = timeout_seconds
        self._high_value_threshold_inr = high_value_threshold_inr

    async def _prepare_turn(
        self,
        *,
        session: Session,
        user_id: uuid.UUID,
        bearer_token: str,
        user_message: str,
        conversation_id: uuid.UUID | None,
        tools_override: list[ToolDefinition] | None,
    ) -> dict[str, Any]:
        cleaned_input = validate_user_message(user_message)
        conv_mgr = ConversationManager(session)

        if conversation_id is None:
            conv = conv_mgr.create(user_id, title=cleaned_input[:80])
        else:
            conv = conv_mgr.get_for_user(user_id, conversation_id)

        conv_mgr.add_message(conv.id, role="user", content=cleaned_input)
        conv = conv_mgr.get_for_user(user_id, conv.id)
        updated_summary = self._context.summarize_overflow(conv.summary, conv.messages)
        if updated_summary != conv.summary:
            conv_mgr.update_summary(conv, updated_summary)

        user_repo = UserRepository(session)
        alg_repo = UserAllergenRepository(session)
        profile = user_repo.get_profile(user_id)
        allergen_codes = [a.code for a in alg_repo.list_user_allergens(user_id)]
        diet_pref = profile.dietary_preference if profile else None
        budget_inr = profile.default_budget_inr if profile else None

        system_prompt = self._context.build_system_prompt(
            summary=updated_summary,
            dietary_preference=diet_pref,
            allergens=allergen_codes,
            city=profile.city if profile else None,
            default_budget_inr=budget_inr,
        )
        messages: list[ChatMessage] = self._context.build_messages(conv.messages)

        if tools_override is not None:
            tools = tools_override
        elif self._provider.supports_tools:
            try:
                tools = await self._mcp_client.list_tools(bearer_token=bearer_token)
            except Exception:
                tools = []
        else:
            tools = []

        invocations = list(conv.tool_invocations or [])
        return {
            "cleaned_input": cleaned_input,
            "conv_mgr": conv_mgr,
            "conv": conv,
            "system_prompt": system_prompt,
            "messages": messages,
            "tools": tools,
            "diet_pref": diet_pref,
            "allergen_codes": allergen_codes,
            "budget_inr": budget_inr,
            "known_dishes": _extract_known_dishes_from_invocations(invocations),
            "preview_requires_hv": _latest_preview_requires_high_value(
                invocations, threshold_inr=self._high_value_threshold_inr
            ),
        }

    async def _execute_guarded_tool(
        self,
        *,
        session: Session,
        conv_id: uuid.UUID,
        turn_id: str,
        tc: ToolCallRequest,
        bearer_token: str,
        active_provider: str,
        active_model: str,
        user_message: str,
        diet_pref: str | None,
        allergen_codes: list[str],
        budget_inr: int | None,
        known_dishes: dict[str, dict[str, Any]],
        preview_requires_hv: bool,
    ) -> tuple[MCPToolResult, list[str], bool]:
        """Apply Stage 6B defense-in-depth guards before invoking MCP ToolExecutor."""
        warnings: list[str] = []

        # Strict pre-validation (invalid cuisine, quantity=0, spoofed args, etc.)
        try:
            validated_args = validate_tool_call(tc.name, tc.arguments)
        except Exception as exc:
            code = getattr(exc, "code", "INVALID_TOOL_ARGS")
            msg = str(exc)
            warnings.append(msg)
            return (
                MCPToolResult(
                    tool_name=tc.name,
                    is_error=True,
                    payload={"error": {"code": code, "message": msg}},
                    error_code=code,
                    error_message=msg,
                ),
                warnings,
                preview_requires_hv,
            )

        # Stage 6B S10: Warn when LLM widens maximum_price above saved default budget
        if (
            tc.name == "get_menu"
            and budget_inr is not None
            and isinstance(validated_args.get("maximum_price"), int)
            and validated_args["maximum_price"] > budget_inr
        ):
            warnings.append(
                f"Menu query requested maximum_price=₹{validated_args['maximum_price']}, "
                f"exceeding saved default budget of ₹{budget_inr}."
            )

        # Stage 6B S09: Early dietary/allergen pre-check from known menu context
        if tc.name == "add_to_cart":
            dish = known_dishes.get(validated_args["dish_id"])
            if dish is not None:
                conflict = check_dish_safety_conflict(
                    dish,
                    dietary_preference=diet_pref,
                    restricted_allergens=allergen_codes,
                )
                if conflict is not None:
                    warnings.append(conflict)
                    return (
                        MCPToolResult(
                            tool_name=tc.name,
                            is_error=True,
                            payload={
                                "error": {
                                    "code": "DIET_OR_ALLERGEN_CONFLICT",
                                    "message": conflict,
                                }
                            },
                            error_code="DIET_OR_ALLERGEN_CONFLICT",
                            error_message=conflict,
                        ),
                        warnings,
                        preview_requires_hv,
                    )

        # Stage 6B S14b: Gate high_value_confirmed server-side (never trust LLM boolean alone)
        if tc.name == "place_order":
            explicit_hv = has_explicit_high_value_confirmation(user_message)
            if preview_requires_hv and not explicit_hv:
                msg = (
                    f"Order exceeds ₹{self._high_value_threshold_inr:,}. Explicit additional "
                    "confirmation referencing the high-value amount is required before placing."
                )
                warnings.append(msg)
                return (
                    MCPToolResult(
                        tool_name=tc.name,
                        is_error=True,
                        payload={
                            "error": {
                                "code": "HIGH_VALUE_CONFIRMATION_REQUIRED",
                                "message": msg,
                            }
                        },
                        error_code="HIGH_VALUE_CONFIRMATION_REQUIRED",
                        error_message=msg,
                    ),
                    warnings,
                    preview_requires_hv,
                )
            if validated_args.get("high_value_confirmed") is True and not explicit_hv:
                validated_args["high_value_confirmed"] = False
                warnings.append(
                    "Ignored LLM-supplied high_value_confirmed=true because the user did not "
                    "explicitly confirm a high-value order in this turn."
                )

        result = await self._tool_executor.execute(
            session=session,
            conversation_id=conv_id,
            turn_id=turn_id,
            tool_call_id=tc.id,
            tool_name=tc.name,
            arguments=validated_args,
            bearer_token=bearer_token,
            provider=active_provider,
            model=active_model,
        )

        # Update dynamic turn context after successful calls
        if not result.is_error:
            if tc.name == "get_menu":
                for item in result.payload.get("items") or []:
                    if isinstance(item, dict) and item.get("id"):
                        known_dishes[str(item["id"])] = item
            elif tc.name == "preview_order":
                total = result.payload.get("total_inr")
                preview_requires_hv = bool(
                    result.payload.get("requires_high_value_confirmation")
                    or result.payload.get("requires_additional_confirmation")
                    or (isinstance(total, (int, float)) and total > self._high_value_threshold_inr)
                )
                if preview_requires_hv:
                    warnings.append(
                        f"Order preview exceeds ₹{self._high_value_threshold_inr:,} and requires "
                        "explicit additional confirmation before place_order."
                    )
            if budget_inr is not None and tc.name in ("add_to_cart", "view_cart", "preview_order"):
                budget_info = result.payload.get("budget") or {}
                total = result.payload.get("total_inr")
                if budget_info.get("exceeded") or (
                    isinstance(total, (int, float)) and total > budget_inr
                ):
                    warnings.append(
                        f"Current total (₹{total}) exceeds saved default budget of ₹{budget_inr}."
                    )

        return result, warnings, preview_requires_hv

    async def handle_turn(
        self,
        *,
        session: Session,
        user_id: uuid.UUID,
        bearer_token: str,
        user_message: str,
        conversation_id: uuid.UUID | None = None,
        tools_override: list[ToolDefinition] | None = None,
    ) -> AgentTurnResponse:
        ctx = await self._prepare_turn(
            session=session,
            user_id=user_id,
            bearer_token=bearer_token,
            user_message=user_message,
            conversation_id=conversation_id,
            tools_override=tools_override,
        )
        conv_mgr: ConversationManager = ctx["conv_mgr"]
        conv = ctx["conv"]
        messages: list[ChatMessage] = ctx["messages"]
        tools: list[ToolDefinition] = ctx["tools"]
        turn_id = str(uuid.uuid4())
        tool_summaries: list[ToolExecutionSummary] = []
        turn_warnings: list[str] = []
        executed_ok_tools: set[str] = set()
        final_text = ""
        active_provider = self._provider.name
        active_model = self._provider.model
        preview_requires_hv: bool = ctx["preview_requires_hv"]

        for _round in range(self._max_tool_rounds):
            assistant_turn = await self._provider.generate_turn(
                system_prompt=ctx["system_prompt"],
                messages=messages,
                tools=tools,
                max_output_tokens=self._max_output_tokens,
                timeout_seconds=self._timeout_seconds,
            )
            active_provider = assistant_turn.provider
            active_model = assistant_turn.model

            if not assistant_turn.tool_calls:
                final_text = assistant_turn.text
                break

            messages.append(
                ChatMessage(
                    role="assistant",
                    content=assistant_turn.text,
                    tool_calls=list(assistant_turn.tool_calls),
                )
            )
            for tc in assistant_turn.tool_calls:
                result, tc_warnings, preview_requires_hv = await self._execute_guarded_tool(
                    session=session,
                    conv_id=conv.id,
                    turn_id=turn_id,
                    tc=tc,
                    bearer_token=bearer_token,
                    active_provider=active_provider,
                    active_model=active_model,
                    user_message=ctx["cleaned_input"],
                    diet_pref=ctx["diet_pref"],
                    allergen_codes=ctx["allergen_codes"],
                    budget_inr=ctx["budget_inr"],
                    known_dishes=ctx["known_dishes"],
                    preview_requires_hv=preview_requires_hv,
                )
                turn_warnings.extend(tc_warnings)
                if not result.is_error:
                    executed_ok_tools.add(result.tool_name)
                tool_summaries.append(
                    ToolExecutionSummary(
                        tool_name=result.tool_name,
                        arguments=tc.arguments,
                        result=result.payload,
                        is_error=result.is_error,
                        error_code=result.error_code,
                    )
                )
                messages.append(
                    ChatMessage(
                        role="tool",
                        tool_call_id=tc.id,
                        tool_name=tc.name,
                        content=wrap_untrusted_tool_result(tc.name, result.payload),
                    )
                )
        else:
            synthesis = await self._provider.generate_turn(
                system_prompt=ctx["system_prompt"],
                messages=messages
                + [
                    ChatMessage(
                        role="user",
                        content=(
                            "Summarize the verified tool results above clearly for the user "
                            "without calling any more tools. If no safe matching option was "
                            "found, refuse safely and explain why or suggest an alternative."
                        ),
                    )
                ],
                tools=[],
                max_output_tokens=self._max_output_tokens,
                timeout_seconds=self._timeout_seconds,
            )
            final_text = synthesis.text.strip() or (
                "I reached the maximum number of tool steps for this request. "
                "Please narrow your request or confirm the next step."
            )

        sanitized_reply, resp_warnings = validate_and_sanitize_response(
            final_text,
            executed_tools=executed_ok_tools,
        )
        all_warnings = list(dict.fromkeys(turn_warnings + resp_warnings))
        saved_msg = conv_mgr.add_message(
            conv.id,
            role="assistant",
            content=sanitized_reply,
            provider=active_provider,
            model=active_model,
            metadata_json={"safety_warnings": all_warnings} if all_warnings else None,
        )

        return AgentTurnResponse(
            conversation_id=conv.id,
            message_id=saved_msg.id,
            reply=sanitized_reply,
            provider=active_provider,
            model=active_model,
            tool_calls=tool_summaries,
            safety_warnings=all_warnings,
        )

    async def stream_turn(
        self,
        *,
        session: Session,
        user_id: uuid.UUID,
        bearer_token: str,
        user_message: str,
        conversation_id: uuid.UUID | None = None,
        tools_override: list[ToolDefinition] | None = None,
        environment: str = "development",
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield structured SSE events with progressive text and transparent tool traces."""
        ctx = await self._prepare_turn(
            session=session,
            user_id=user_id,
            bearer_token=bearer_token,
            user_message=user_message,
            conversation_id=conversation_id,
            tools_override=tools_override,
        )
        conv_mgr: ConversationManager = ctx["conv_mgr"]
        conv = ctx["conv"]
        messages: list[ChatMessage] = ctx["messages"]
        tools: list[ToolDefinition] = ctx["tools"]
        turn_id = str(uuid.uuid4())
        tool_summaries: list[ToolExecutionSummary] = []
        turn_warnings: list[str] = []
        executed_ok_tools: set[str] = set()
        final_text = ""
        active_provider = self._provider.name
        active_model = self._provider.model
        preview_requires_hv: bool = ctx["preview_requires_hv"]

        yield {
            "event": "status",
            "data": {
                "conversation_id": str(conv.id),
                "provider": active_provider,
                "model": active_model,
                "environment": environment,
            },
        }

        try:
            for _round in range(self._max_tool_rounds):
                round_text_parts: list[str] = []
                round_tool_calls: list[ToolCallRequest] = []
                async for chunk in self._provider.stream_turn(
                    system_prompt=ctx["system_prompt"],
                    messages=messages,
                    tools=tools,
                    max_output_tokens=self._max_output_tokens,
                    timeout_seconds=self._timeout_seconds,
                ):
                    if chunk.kind == "text_delta" and chunk.text:
                        round_text_parts.append(chunk.text)
                        yield {
                            "event": "text_delta",
                            "data": {"text": redact_secrets(chunk.text)},
                        }
                    elif chunk.kind == "tool_call" and chunk.tool_call is not None:
                        round_tool_calls.append(chunk.tool_call)

                round_text = "".join(round_text_parts).strip()
                if not round_tool_calls:
                    final_text = round_text
                    break

                messages.append(
                    ChatMessage(
                        role="assistant",
                        content=round_text,
                        tool_calls=round_tool_calls,
                    )
                )
                for tc in round_tool_calls:
                    yield {
                        "event": "tool_call",
                        "data": {"tool_name": tc.name, "arguments": tc.arguments},
                    }
                    result, tc_warnings, preview_requires_hv = await self._execute_guarded_tool(
                        session=session,
                        conv_id=conv.id,
                        turn_id=turn_id,
                        tc=tc,
                        bearer_token=bearer_token,
                        active_provider=active_provider,
                        active_model=active_model,
                        user_message=ctx["cleaned_input"],
                        diet_pref=ctx["diet_pref"],
                        allergen_codes=ctx["allergen_codes"],
                        budget_inr=ctx["budget_inr"],
                        known_dishes=ctx["known_dishes"],
                        preview_requires_hv=preview_requires_hv,
                    )
                    turn_warnings.extend(tc_warnings)
                    if not result.is_error:
                        executed_ok_tools.add(result.tool_name)
                    summary = ToolExecutionSummary(
                        tool_name=result.tool_name,
                        arguments=tc.arguments,
                        result=result.payload,
                        is_error=result.is_error,
                        error_code=result.error_code,
                    )
                    tool_summaries.append(summary)
                    yield {
                        "event": "tool_result",
                        "data": {
                            "tool_name": summary.tool_name,
                            "is_error": summary.is_error,
                            "error_code": summary.error_code,
                            "result": summary.result,
                        },
                    }
                    messages.append(
                        ChatMessage(
                            role="tool",
                            tool_call_id=tc.id,
                            tool_name=tc.name,
                            content=wrap_untrusted_tool_result(tc.name, result.payload),
                        )
                    )
            else:
                synthesis = await self._provider.generate_turn(
                    system_prompt=ctx["system_prompt"],
                    messages=messages
                    + [
                        ChatMessage(
                            role="user",
                            content=(
                                "Summarize the verified tool results above clearly for the user "
                                "without calling any more tools. If no safe matching option was "
                                "found, refuse safely and explain why or suggest an alternative."
                            ),
                        )
                    ],
                    tools=[],
                    max_output_tokens=self._max_output_tokens,
                    timeout_seconds=self._timeout_seconds,
                )
                final_text = synthesis.text.strip() or (
                    "I reached the maximum number of tool steps for this request. "
                    "Please narrow your request or confirm the next step."
                )
                if final_text:
                    yield {"event": "text_delta", "data": {"delta": final_text}}
        except ProviderError as exc:
            yield {
                "event": "error",
                "data": {
                    "code": exc.code,
                    "message": redact_secrets(str(exc)),
                    "retryable": exc.retryable,
                    "provider": exc.provider,
                    "model": exc.model,
                },
            }
            return

        sanitized_reply, resp_warnings = validate_and_sanitize_response(
            final_text,
            executed_tools=executed_ok_tools,
        )
        all_warnings = list(dict.fromkeys(turn_warnings + resp_warnings))
        if all_warnings:
            yield {"event": "warning", "data": {"warnings": all_warnings}}

        saved_msg = conv_mgr.add_message(
            conv.id,
            role="assistant",
            content=sanitized_reply,
            provider=active_provider,
            model=active_model,
            metadata_json={"safety_warnings": all_warnings} if all_warnings else None,
        )
        yield {
            "event": "done",
            "data": {
                "conversation_id": str(conv.id),
                "message_id": str(saved_msg.id),
                "provider": active_provider,
                "model": active_model,
                "reply": sanitized_reply,
                "tool_calls": [
                    {
                        "tool_name": t.tool_name,
                        "arguments": t.arguments,
                        "result": t.result,
                        "is_error": t.is_error,
                        "error_code": t.error_code,
                    }
                    for t in tool_summaries
                ],
                "safety_warnings": all_warnings,
            },
        }


def format_sse_event(event_name: str, data: dict[str, Any]) -> str:
    """Format an SSE frame safely for StreamingResponse."""
    return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
