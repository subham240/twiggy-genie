# Twiggy Genie — Phase 6 Implementation Plan

> **Date:** 2026-12-23  
> **Directory:** `D:\Personal-Software\Twiggy-Genie`  
> **Delivery Strategy:** Controlled staged rollout — **Stage 6A** (Agent Foundation) → **Stage 6B** (Multi-Provider Routing & Fallback) → **Stage 6C** (SSE Streaming & Frontend Integration).

---

## 1. Current Architecture Summary (Inspected Before Coding)

| Layer | Current State | Reusable Assets |
|---|---|---|
| **Database (`PostgreSQL 16.15`)** | Alembic head `0003_carts_orders_confirmations` (14 tables: catalog, users/profiles/addresses/allergens, carts, orders, confirmations, events) | SQLAlchemy 2.x engine/session lifecycle (`backend/app/core/database.py`), UTC timestamps, partial unique indexes, `SELECT ... FOR UPDATE` row locks |
| **Commerce API (`backend/`)** | FastAPI app with 24 OpenAPI routes (`health`, `restaurants`, `dishes`, `auth`, `users`, `eval`, `cart`, `orders`), `APP_VERSION=0.3.0` | `get_current_user` Bearer JWT dependency, `decode_access_token` (`HS256` pinned), `UserProfile`/`UserAllergen`/`UserAddress` models, `SafetyService`, `PricingService`, `CartService`, `OrderService`, `EtaService` |
| **MCP Server (`mcp-server/`)** | Standalone `mcp 2.4.1` (`MCPServer`) over stateless Streamable HTTP (`/mcp`) with `BearerJWTAuthMiddleware` & `TransportSecuritySettings` | All 8 typed tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) with snake_case `mcp 2.4.1` client contract |
| **Frontend (`apps/genie-web/`)** | Minimal Phase 1 React 19 + TypeScript + Vite + Tailwind CSS v4 shell (`AppLayout.tsx`, `HomePage.tsx`). **Note:** No full restaurant/cart UI exists yet; Stage 6C will integrate streaming chat, cart sync, order preview/confirm, and provider status cleanly on top of this shell. | Tailwind v4 design baseline, `vite.config.ts`, `tsconfig.json` |
| **Environment (`.env`)** | `DATABASE_URL`, `TEST_DATABASE_URL`, `JWT_SECRET` set. **All LLM provider keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CLOUDFLARE_API_TOKEN`) are currently empty.** | Gitignored `.env`, `.env.example` |
| **Agent (`agent/`)** | Empty placeholder directory | Clean target for Phase 6 agent package |

### Compatibility Notes Discovered
1. **`mcp 2.4.1` uses snake_case client properties** (`server_info`, `is_error`, `structured_content`, `input_schema`, `output_schema`) and prefixes `ToolError` strings with `Error executing tool <name>: `. Our MCP client wrapper must parse structured JSON cleanly.
2. **Import namespace:** Like `mcp-server/app`, `agent/` will avoid colliding with `backend/app` by using its own package root (`agent/core`, `agent/providers`, `agent/mcp`, `agent/safety`) imported cleanly when `D:\Personal-Software\Twiggy-Genie` is on `sys.path`.
3. **Zero paid API assumption:** Automated tests and Stage 6A run deterministically with `MockProvider` (no paid APIs, no GPU, no local LLM downloads, zero quota consumption).

---

## 2. Proposed Architecture (Full Phase 6)

```mermaid
flowchart TB
    UI["Genie Web UI (Stage 6C)"] -->|"REST / SSE + Bearer JWT"| AgentAPI["Backend /api/agent/* Routes"]
    AgentAPI --> ConvMgr["ConversationManager (PostgreSQL)"]
    AgentAPI --> Orch["AgentOrchestrator"]
    Orch --> SafetyIn["Input Validation & Prompt-Injection Framing"]
    Orch --> Classifier["TaskClassifier (simple | standard | complex)"]
    Classifier --> Router["ModelRouter + QuotaTracker (Stage 6B)"]
    Router --> Providers["Provider Adapters (Mock | Gemini | Groq | OpenRouter)"]
    Orch --> ToolExec["ToolExecutor (Idempotency + Policy Checks)"]
    ToolExec --> MCPClient["TwiggyMCPClient (Streamable HTTP + User JWT)"]
    MCPClient --> MCP["Twiggy MCP Server (/mcp, 8 tools)"]
    MCP --> PG[("PostgreSQL 16")]
    Orch --> SafetyOut["Response Validation & Redaction"]
```

---

## 3. Database Changes (`0004_agent_conversations`)

New tables added via reversible Alembic migration without modifying Phases 2–4 tables:

- **`agent_conversations`**: `id` (`UUID` PK), `user_id` (`UUID` FK → `users.id CASCADE`, indexed), `title` (`VARCHAR(200)`), `summary` (`TEXT` nullable — rolling summary of older turns), `created_at`, `updated_at`.
- **`agent_messages`**: `id` (`UUID` PK), `conversation_id` (`UUID` FK → `agent_conversations.id CASCADE`, indexed), `role` (`user | assistant | tool | system`), `content` (`TEXT`), `provider` (`VARCHAR(64)` nullable), `model` (`VARCHAR(128)` nullable), `task_category` (`VARCHAR(32)` nullable), `metadata_json` (`JSON` nullable — **never** stores JWTs or API keys!), `created_at`.
- **`agent_tool_invocations`**: `id` (`UUID` PK), `conversation_id` (`UUID` FK → `agent_conversations.id CASCADE`, indexed), `invocation_key` (`VARCHAR(128)` UNIQUE — idempotency guard against duplicate mutating calls on retries/fallbacks!), `tool_name` (`VARCHAR(64)`), `arguments_json` (`JSON`), `result_json` (`JSON` nullable), `is_error` (`BOOLEAN`), `error_code` (`VARCHAR(64)` nullable), `provider` (`VARCHAR(64)` nullable), `model` (`VARCHAR(128)` nullable), `duration_ms` (`INTEGER` nullable), `created_at`.

---

## 4. Agent Workflow & MCP Integration

1. Authenticate request via existing `get_current_user` (never accept `user_id` in payloads).
2. Load/create user-owned `agent_conversations` row (`404` if another user's ID).
3. Persist incoming user message (sanitizing/validating length and blocking secret storage).
4. Build bounded context (`ContextManager`): immutable safety system prompt (zero catalog free-text!) + rolling summary + recent N messages + user's non-sensitive dietary/city context.
5. Loop up to `AI_MAX_TOOL_ROUNDS` (default `4`):
   - Call active `LLMProvider.generate_turn(...)`.
   - If tool calls returned:
     - Validate against **strict 8-tool allowlist** and strip any forbidden spoofed args (`user_id`, `price`, `total`, `confirmed`).
     - Compute/check idempotency `invocation_key` so a retry or future provider fallback **never** re-executes a completed `add_to_cart`, `place_order`, or `cancel_order`.
     - Execute via real **MCP Streamable HTTP client** (`mcp.client.streamable_http.streamable_http_client`) forwarding the caller's exact Bearer JWT (never persisted in DB!).
     - Wrap untrusted catalog outputs (`untrusted_description`) inside labeled untrusted-data JSON envelopes before sending back to the model.
     - Persist `agent_tool_invocations` record.
6. Validate final assistant text (`response_validation.py`: redact secrets/keys/JWTs; flag suspicious prompt-injection compliance patterns).
7. Persist assistant message and return structured response (Stage 6C adds SSE events).

---

## 5. Safety Controls

- **Never bypass MCP:** Agent performs zero direct SQL reads/writes against `restaurants`, `dishes`, `carts`, `orders`, or `order_confirmations`.
- **Mandatory confirmation gate:** `place_order` requires a valid `confirmation_id` from `preview_order` (+ `high_value_confirmed=true` above `₹2,000`). Tool policy explicitly rejects `confirmed=true` shortcuts.
- **Prompt injection quarantine:** Restaurant/dish descriptions are strictly wrapped as untrusted data; system prompts never interpolate catalog text.
- **No secret leakage:** API keys, `JWT_SECRET`, and bearer tokens are scrubbed from persisted messages, tool logs, and error responses.

---

## 6. Staged Rollout Plan

- **Stage 6A (Current):**
  - `docs/PHASE_6_IMPLEMENTATION_PLAN.md`
  - Migration `0004_agent_conversations` (`agent_conversations`, `agent_messages`, `agent_tool_invocations`)
  - `agent/` core (`agent.py`, `orchestrator.py`, `conversation_manager.py`, `context_manager.py`, `response_builder.py`)
  - `agent/providers/` (`base.py`, `mock_provider.py`, `registry.py`)
  - `agent/mcp/` (`client.py`, `tool_executor.py`)
  - `agent/safety/` (`input_validation.py`, `tool_policy.py`, `response_validation.py`)
  - Backend routes: `POST/GET /api/agent/conversations`, `GET/DELETE /api/agent/conversations/{id}`, `POST /api/agent/chat`
  - Comprehensive Stage 6A unit, MCP orchestration, conversation, idempotency, and prompt-injection tests + full Phase 1–5 regression check
  - **Stop and report (`docs/PHASE_6_STAGE_6A_COMPLETION_REPORT.md`).**
- **Stage 6B (Awaiting approval):** `task_classifier.py`, `model_router.py`, quota identity tracker, verified Gemini/Groq/OpenRouter adapters, multi-key support, automatic fallback & cooldowns, `/api/agent/providers/status`, `/api/agent/models/status`.
- **Stage 6C (Awaiting approval):** SSE `POST /api/agent/chat/stream`, frontend streaming chat, conversation history, tool indicators, cart sync, order preview/confirm UI, provider status panel, and E2E tests.
