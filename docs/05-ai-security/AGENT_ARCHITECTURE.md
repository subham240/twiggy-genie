# Agent Architecture — Twiggy Genie

> **Path:** `agent/`  
> **Phase 1 Status:** Architecture specified only. **No LLM provider or AI SDK is installed or selected in Phase 1** (`AGENT-001`).

## 1. Provider-Independent Design

To avoid vendor lock-in while keeping future LLM selection flexible (candidates: Gemini, Groq, OpenRouter, Cloudflare Workers AI), the agent layer defines a narrow adapter contract:

```python
class LLMProvider(Protocol):
    async def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        tools: list[ToolDefinition],
        timeout_seconds: float,
    ) -> AssistantTurn:
        """Return text response and/or structured tool call requests."""
```

Switching providers in Phase 5+ requires changing configuration and selecting the registered adapter implementation — zero changes to commerce, MCP, or safety code.

## 2. Turn Execution Pipeline

```text
User Input
  │
  ▼
1. Load authenticated user profile (city, diet, allergens, budget) via MCP
  │
  ▼
2. Build system prompt (immutable safety policy + tool rules; ZERO catalog text!)
  │
  ▼
3. Bounded ReAct / tool-calling loop (max tool iterations = e.g. 6)
     ├── LLM requests MCP tool call
     ├── Agent validates tool args & checks confirmation policy
     ├── Calls Twiggy MCP Server (Streamable HTTP)
     └── Wraps returned catalog free-text in explicit <untrusted_data> JSON envelope
  │
  ▼
4. Output Guardrail Check
     ├── Did response mention/suggest a dish conflicting with profile allergens?
     ├── Did response attempt to skip confirmation or claim "other restaurants closed"?
     └── Attach structured UI metadata (dish cards, cart preview, confirm buttons)
  │
  ▼
Response to User
```

## 3. Core Behavioral Policies

| Behavior | Rule | Req ID |
|---|---|---|
| Profile inheritance | Always apply `profile.city`, `profile.diet`, and `profile.allergens` on discovery tools | `AGENT-002` |
| Clarification | Ask 1 concise question on underspecified prompts (`"something nice"`, `"make it two"` without context) | `AGENT-003` |
| Allergen conflict | Immediately refuse conflicting item (e.g., prawn curry for shellfish allergy) and propose safe alternatives | `SAFE-003` |
| Missing restaurant / cuisine | Honestly state when no match exists (e.g., `"Spice House 7"`, Chinese in Hyderabad); never fabricate | `AGENT-004` |
| Pre-order summary | Always call `preview_order` and show restaurant, dish IDs, prices, total, ETA, and address before ordering | `AGENT-005` |
| Confirmation gate | Never invoke `place_order` inside the same turn as an unconfirmed order request; > `₹2,000` asks a second time | `SAFE-004` |

## 4. Statelessness & Traceability

- Conversation transcripts store message history server-side or per session ID (bounded window) with correlation IDs.
- Tool calls and guardrail triggers emit structured audit events (scrubbed of tokens/passwords) so `evaluations/` can inspect tool traces accurately.
