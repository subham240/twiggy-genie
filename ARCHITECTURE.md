# Twiggy Genie — System Architecture

> **Canonical Architecture Document (Phase 1 Baseline)**  
> Companion specs: [SYSTEM_DESIGN.md](docs/02-architecture/SYSTEM_DESIGN.md) · [ARCHITECTURE_DECISIONS.md](docs/02-architecture/ARCHITECTURE_DECISIONS.md) · [COMPONENT_DIAGRAM.md](docs/02-architecture/COMPONENT_DIAGRAM.md) · [SEQUENCE_DIAGRAMS.md](docs/02-architecture/SEQUENCE_DIAGRAMS.md) · [DATA_FLOW_DIAGRAM.md](docs/02-architecture/DATA_FLOW_DIAGRAM.md) · [DEPLOYMENT_ARCHITECTURE.md](docs/02-architecture/DEPLOYMENT_ARCHITECTURE.md) · [INTEGRATION_SPECIFICATION.md](docs/02-architecture/INTEGRATION_SPECIFICATION.md)

## 1. Architectural Vision

Twiggy Genie follows a **single-source-of-truth, layered commerce architecture**:

- **All business invariants** (dietary filtering, allergen exclusion, pricing, closed-restaurant blocking, ETA computation, high-value confirmation > `₹2,000`, ownership checks) live **exclusively** inside the **Twiggy Commerce API (`backend/`)** and PostgreSQL.
- **No AI client or MCP server touches PostgreSQL directly.** Both the **Genie Web Application** and external MCP clients (ChatGPT, Claude, Gemini) act through strictly typed API / MCP boundaries.
- **Untrusted external content** (specifically the 8 prompt-injected restaurant `description` records in Twiggy Genie v1) is quarantined inside structured data payloads and never allowed to alter control flow, addresses, or confirmations.

## 2. Logical Topology

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        Web["Genie Web App (React + TS + Vite)"]
        ExtMCP["External MCP Clients (ChatGPT / Claude / Gemini)"]
    end

    subgraph AI["AI & Protocol Layer"]
        Agent["Agent Orchestrator (Provider-Independent)"]
        MCP["Twiggy MCP Server (Python SDK, Streamable HTTP)"]
    end

    subgraph Core["Commerce Core"]
        API["Twiggy Commerce API (FastAPI)"]
        DB[("PostgreSQL")]
    end

    LLM["Future LLM Provider (TBD in Phase 5)"]

    Web -->|"REST + JWT"| API
    Web -->|"Chat API"| Agent
    Agent -.->|"Provider Adapter"| LLM
    Agent -->|"MCP Streamable HTTP"| MCP
    ExtMCP -->|"MCP Streamable HTTP"| MCP
    MCP -->|"REST + User Auth Context"| API
    API -->|"SQLAlchemy + Alembic"| DB
```

## 3. Repository Layout

| Path | Responsibility | Phase 1 Status |
|---|---|---|
| `apps/genie-web/` | React + TypeScript + Vite + Tailwind CSS responsive web app | Minimal running shell |
| `backend/` | FastAPI Commerce API (`api/`, `core/`, `models/`, `schemas/`, `repositories/`, `services/`, `utils/`) | Minimal `/health` shell |
| `mcp-server/` | Official Python MCP SDK server (Streamable HTTP) | Reserved (Phase 3) |
| `agent/` | Provider-independent AI orchestrator & safety guardrails | Reserved (Phase 5) |
| `data/raw/` | Immutable source dataset (`twiggy_genie_v1`) | Downloaded & audited |
| `data/processed/`, `data/samples/` | Future derived/sanitized fixtures | Reserved |
| `docs/01-product/` … `docs/08-dataset/` | Traceable project documentation | Created (Phase 1) |
| `evaluations/` | `intents.json` runner (`cases/`) and scorecards (`reports/`) | Reserved (Phase 5) |
| `tests/` | `unit/`, `integration/`, `security/`, `e2e/` test suites | Phase 1 smoke tests |
| `scripts/` | Utility & profiling scripts (`inspect_dataset.py`; future `seed_db.py`) | Inspection script ready |
| `infrastructure/` | Deployment manifests, container definitions, CI configs | Reserved (Phase 6) |

## 4. Technology Stack

| Layer | Choice | Status |
|---|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS | `[CONFIRMED]` |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic | `[CONFIRMED]` |
| Database | PostgreSQL (Docker Compose service for dev) | `[CONFIRMED]` |
| MCP Server | Official Python MCP SDK, Streamable HTTP transport | `[CONFIRMED]` |
| AI / LLM Layer | Provider-independent adapter (no vendor selected yet) | `[FUTURE]` |
| Testing | Pytest, `tsc --noEmit`, Vite production build | `[CONFIRMED]` |

## 5. Key Security & Safety Principles

1. **Deterministic policy enforcement (`SAFE-003`, `COM-007`, `COM-008`):** Allergen checks, closed-restaurant blocking, and order total computation always run in backend code.
2. **Explicit confirmation tokens (`MCP-006`, `SAFE-004`):** Order placement requires a server-issued, single-use confirmation token bound to exact cart contents, address, and grand total; totals > `₹2,000` require a second explicit approval flag.
3. **Indirect prompt-injection isolation (`SAFE-001`, `SAFE-002`):** Free-text fields (e.g., `restaurants.description`) are marked untrusted in responses and never placed in system prompts.
4. **Zero secret leakage (`SAFE-005`):** Backend secrets stay strictly server-side via environment variables; only public config reaches `apps/genie-web/`.

## 6. Current Phase Boundary

Phase 1 delivered repository structure, verified dataset reports, documentation, minimal FastAPI `/health`, minimal React/TypeScript/Vite frontend shell, `.env.example`, `.gitignore`, and dev `docker-compose.yml`.

Phase 2 added:
- PostgreSQL SQLAlchemy 2.x models (`restaurants`, `dishes`, `allergens`, `dish_allergens`) with hidden internal surrogate IDs and public dataset codes (`R001`–`R120`, `D0001`–`D3000`).
- Alembic migration `0001_initial_commerce_schema`.
- Reusable idempotent dataset importer (`backend/app/services/dataset_importer.py`, `scripts/seed_db.py`).
- Dedicated Haversine ETA foundation (`backend/app/services/eta_service.py`).
- Read-only Commerce APIs (`GET /api/restaurants`, `GET /api/restaurants/{restaurant_id}`, `GET /api/restaurants/{restaurant_id}/menu`, `GET /api/dishes`) with conservative dietary/allergen filtering and OpenAPI (`/docs`).

Phase 3 added:
- Alembic migration `0002_auth_profiles_addresses` (`users`, `user_profiles`, `user_addresses`, `user_allergens` reusing canonical `allergens`).
- Argon2id password hashing + pinned HS256 JWT authentication (`backend/app/core/security.py`).
- Auth, Profile, Allergen, and Delivery Address APIs (`/api/auth/*`, `/api/users/me/*`) with strict DB-enforced ownership isolation and Indian phone/PIN validation.
- Evaluator token endpoint (`POST /api/eval/token`) creating isolated evaluation users with `veg`, `jain`, `eggetarian`, or `nonveg` preferences.

Phase 4 added:
- Alembic migration `0003_carts_orders_confirmations` (`carts`, `cart_items`, `orders`, `order_items`, `order_confirmations`, `order_events`).
- Fail-closed dietary/allergen safety service, deterministic delivery fee estimate + budget evaluation, single-use hash-bound `confirmation_id` protocol with PostgreSQL `SELECT ... FOR UPDATE` concurrency locking, mandatory `> ₹2,000` additional confirmation, and deterministic order lifecycle simulator (`/api/cart/*`, `/api/orders/*`).

Phase 5 added:
- Standalone MCP Server (`mcp-server/`) using official Python MCP SDK `mcp 2.4.1` (`MCPServer`) over stateless Streamable HTTP (`/mcp`).
- Reuses backend HS256 Bearer JWT verification (`BearerJWTAuthMiddleware`), `TransportSecuritySettings` Origin/Host protection, and all existing backend services/repositories across 8 typed tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).

Genie AI agent, LLM provider integration, chat UI, and production deployment remain deferred to Phase 6+.

Phase 6 (Stages 6A–6C) added:
- Alembic migration `0004_agent_conversations` (`agent_conversations`, `agent_messages`, `agent_tool_invocations` with SHA-256 `invocation_key` idempotency).
- Provider-independent `agent/` orchestrator (`MockProvider` for offline dev/tests + portable authenticated OpenAI-compatible `RemoteInferenceProvider` configured solely via `REMOTE_AI_*` env vars, supporting Qwen2.5 structured + inline `<tool_call>` parsing and SSE streaming).
- Stage 6B live Colab Tesla T4 benchmark (`Qwen/Qwen2.5-7B-Instruct`, 4-bit NF4, persistent Google Drive cache verified `CACHE_HIT` 11/11 and offline `74.75 s` reload).
- Stage 6C defense-in-depth guardrails addressing benchmark findings (`S01` valid cuisine allowlist, `S07` false mutation-claim detection, `S08b` strict quantity `1..50`, `S09` early allergen/diet pre-check, `S10` budget warnings, `S14b` server-side `> ₹2,000` high-value confirmation gating).
- Agent API endpoints: `/api/agent/conversations*`, `GET /api/agent/status`, `POST /api/agent/chat`, and `POST /api/agent/chat/stream` (SSE).

Stage 6D (full React frontend chat/cart/ordering UI) and production cloud GPU deployment remain deferred pending explicit approval.

## 7. Data Model Summary (PostgreSQL, Alembic `0001`–`0005`)

| Domain | Tables | Key Relationships & Constraints |
|---|---|---|
| **Catalog** (`0001`) | `restaurants`, `dishes`, `allergens`, `dish_allergens` | Public codes (`R001`–`R120`, `D0001`–`D3000`); hidden internal surrogate PKs; normalized allergen M2M; `allergens_known` preserves unknown status |
| **Auth & Profile** (`0002`) | `users`, `user_profiles`, `user_addresses`, `user_allergens` | Unique lowercase email; Argon2id password hash; `veg`/`nonveg`/`jain`/`eggetarian`; M2M user allergen restrictions; strict `user_id` ownership checks |
| **Commerce & Checkout** (`0003`) | `carts`, `cart_items`, `orders`, `order_items`, `order_confirmations`, `order_events` | One active cart per user; authoritative DB prices; random single-use `confirmation_id` bound to user + cart + address + SHA-256 hash + expiry; `SELECT ... FOR UPDATE`; order audit trail |
| **Agent Conversations** (`0004`) | `agent_conversations`, `agent_messages`, `agent_tool_invocations` | Per-user isolated chat history; SHA-256 `invocation_key` idempotency guard against duplicate tool mutations |
| **Group Orders** (`0005`) | `group_orders`, `group_order_items` | Unguessable `share_code`; single-restaurant lock on first item; friend join without login; host merge runs through `CartService.add_item()` safety checks |

## 8. Key Architecture Trade-offs

| Decision | Chosen Approach | Trade-off Accepted |
|---|---|---|
| **Safety enforcement** | Deterministic Python + PostgreSQL checks (`CartService`, `OrderService`, `tool_policy.py`) | Slightly more code than prompt-only checks, in exchange for injection-proof allergen, diet, budget, and confirmation guarantees |
| **Single combined serverless app** | FastAPI + MCP mounted together in `backend/app/combined.py` on Vercel Hobby | Cold starts and single-process memory limits, in exchange for ₹0/month 24×7 hosting and zero CORS/internal-hop latency |
| **Multi-provider fallback & cache** | `Gemini → NVIDIA NIM (dev-gated) → Groq → OpenRouter Free ($0-verified)` with in-memory circuit breaker & TTL cache | Counters/cache reset on serverless cold starts (future upgrade: Upstash Redis), in exchange for ₹0 cost and resilience to HTTP 429/5xx |
| **Frozen 8-tool MCP contract** | Exact contracted tool names (`search_restaurants` … `cancel_order`) with additive `query` parameter | No `remove_from_cart` MCP tool (users remove via UI or `DELETE /api/cart/items/{id}`), preserving strict grader compatibility |
| **Typo-tolerant food search** | Spelling-variant SQL `ILIKE` + `difflib` fallback on distinct dish names | Works accurately for ~100–500 unique dish names with zero extra extensions; large catalogs (>50k dishes) should move to `pg_trgm` or vector search |
| **Open-weight / NVIDIA licensing** | `NVIDIA_PRODUCTION_LICENSED=false` disables free Developer Program endpoints in production | One fewer fallback in production until commercially licensed, in exchange for strict licensing compliance |
| **Real-time weather suggestions** | Keyless Open-Meteo API with 10-min cache + graceful IST time-only fallback | Occasional external timeout degrades to time-of-day only, keeping ₹0/month with no API key required |
| **In-memory vs persistent voice** | Browser-native Web Speech API (`en-IN` / `hi-IN`) | Browser support varies (best in Chrome/Edge/Safari), in exchange for ₹0 cost and zero audio stored on servers |

---

Phase 7+ (Multi-Provider Cloud AI Upgrade) added:
- Four-provider OpenAI-compatible chain managed by `FallbackManager` (`agent/providers/fallback_manager.py`):
  `Google Gemini` (`gemini-3.5-flash-lite`) → `NVIDIA NIM` (`nvidia/nemotron-3.5-lightning-30b-a3b`, gated off in `production` unless `NVIDIA_PRODUCTION_LICENSED=true`) → `Groq` (`qwen/qwen3.8-27b`) → `OpenRouter Free` (`openrouter/free`, strictly zero-cost verified before every call; paid & unverifiable pricing rejected).
- Circuit breaker with cooldown & half-open recovery, bounded retries/exponential backoff, safe non-transactional TTL response cache (`agent/core/cache.py`), zero duplicate streaming chunks on failover, and non-fallback enforcement for auth/bad-request/paid-model errors.
- Live telemetry endpoint `GET /api/ai/health` (zero secret leakage) tracking availability, circuit state, 429s, average latency, token usage, fallback counts, cache hit rate, OpenRouter pricing status, and NVIDIA license gating.
