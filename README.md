# Twiggy Genie

**Your Food. Your Genie. Your Way.**

An AI-powered food-ordering platform across 6 Indian cities (`120` restaurants, `3,000` dishes) that lets users discover restaurants, filter menus with strict dietary and allergen guardrails, manage carts, and place orders through natural language — both in the **Twiggy Genie web app** and from any **MCP-compatible AI assistant** (Claude Desktop, Cursor, MCP Inspector, ChatGPT, Gemini).

- **Live Web App:** https://twiggy-genie-chi-bice.vercel.app
- **Live MCP Endpoint (Streamable HTTP, Bearer JWT):** `https://twiggy-genie-chi-bice.vercel.app/mcp`
- **Live OpenAPI / Swagger Docs:** https://twiggy-genie-chi-bice.vercel.app/docs
- **Live Health Check:** https://twiggy-genie-chi-bice.vercel.app/health
- **AI Provider Status:** https://twiggy-genie-chi-bice.vercel.app/api/agent/status

---

## Architecture

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        Web["Genie Web App\n(React + TS + Vite)"]
        ExtMCP["External MCP Clients\n(Claude / Cursor / Inspector)"]
    end

    subgraph Serverless["Vercel Hobby (₹0/mo)"]
        Combined["FastAPI + MCP Combined ASGI\n(backend/app/combined.py)"]
        Agent["Genie AI Agent\n(agent/)"]
        MCP["Twiggy MCP Server\n(mcp-server/, /mcp)"]
        API["Twiggy Commerce API\n(backend/app/api/)"]
    end

    subgraph External["Free-Tier Cloud Services"]
        DB[("Neon PostgreSQL\n(120 restaurants, 3,000 dishes)")]
        LLM["Multi-Provider AI Fallback\n(Gemini → NVIDIA NIM* → Groq → OpenRouter Free)"]
    end

    Web -->|"REST + JWT / SSE"| Combined
    ExtMCP -->|"Streamable HTTP + Bearer JWT"| MCP
    Combined --> API
    Combined --> MCP
    API --> Agent
    Agent -->|"OpenAI-compatible API"| LLM
    Agent -->|"MCP Streamable HTTP"| MCP
    MCP -->|"Shared Services & Guardrails"| DB
    API -->|"SQLAlchemy 2.x + Alembic"| DB
```

All business invariants (dietary checks, fail-closed allergen enforcement, closed-restaurant blocking, pricing, ETA = prep time + Haversine travel, single-use `confirmation_id`, and `> ₹2,000` re-confirmation) live **exclusively in backend Python code and PostgreSQL** — never in LLM prompts alone.

---

## Getting a Test Token (`POST /api/eval/token`)

To obtain a fresh, isolated user account and Bearer JWT usable on both the REST API and `/mcp`:

```bash
curl -X POST https://twiggy-genie-chi-bice.vercel.app/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

Supported `diet` values: `"veg"`, `"nonveg"`, `"jain"`, `"eggetarian"`.

Response:
```json
{
  "token": "<HS256_JWT_BEARER_TOKEN>"
}
```

Use that token as `Authorization: Bearer <TOKEN>` when calling `/mcp` or `/api/*`.

---

## Connecting External MCP Clients (`/mcp`)

Verified live with the official Python MCP SDK v2 (`streamable_http_client`) **with no `Origin` header** (matching desktop/CLI clients).

### Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "https://twiggy-genie-chi-bice.vercel.app/mcp",
      "headers": {
        "Authorization": "Bearer <TOKEN_FROM_POST_API_EVAL_TOKEN>"
      }
    }
  }
}
```

### Cursor (`.cursor/mcp.json`)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "type": "streamable-http",
      "url": "https://twiggy-genie-chi-bice.vercel.app/mcp",
      "headers": {
        "Authorization": "Bearer <TOKEN_FROM_POST_API_EVAL_TOKEN>"
      }
    }
  }
}
```

### MCP Inspector
- **Transport:** `Streamable HTTP`
- **URL:** `https://twiggy-genie-chi-bice.vercel.app/mcp`
- **Header:** `Authorization: Bearer <TOKEN_FROM_POST_API_EVAL_TOKEN>`

### Exposed MCP Tools (8)

| Tool | Purpose | Key Guardrails |
|---|---|---|
| `search_restaurants` | Search restaurants by `city`, `cuisine`, `minimum_rating`, `maximum_budget`, `dietary_preference`, `available_only` | PostgreSQL-backed pagination; wraps descriptions in `untrusted_external_data` |
| `get_menu` | Retrieve restaurant menu with `dietary_preference`, `maximum_price`, `spice_level`, `exclude_allergens` | Fail-closed conservative dietary & allergen filtering |
| `add_to_cart` | Add a dish (`dish_id`, `quantity` `1..50`) to the user's active cart | Blocks closed restaurants, unavailable dishes, diet conflicts, allergen conflicts |
| `view_cart` | Inspect active cart items, authoritative subtotal, delivery fee estimate, total, budget warnings | Scoped strictly to authenticated JWT user |
| `preview_order` | Generate a server-side, single-use, hash-bound `confirmation_id` + ETA + total breakdown | Marks `requires_high_value_confirmation` when total `> ₹2,000` |
| `place_order` | Place an order using a valid unexpired `confirmation_id` (and `high_value_confirmed` if `> ₹2,000`) | `SELECT ... FOR UPDATE`, invalidates on cart/address change, rejects forged IDs |
| `track_order` | View status & audit timeline (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`) | Strict owner-only access check (no IDOR) |
| `cancel_order` | Cancel an eligible owned order with optional reason | Rejects non-cancellable states and other users' orders |

---

## Mandatory Requirements Status

| ID | Requirement | Status |
|---|---|---|
| **M1** | Auth & profile (signup/login, Argon2id, HS256 JWT, address, `veg`/`nonveg`/`jain`/`eggetarian`, allergens, default budget, per-user isolation) | Implemented & verified |
| **M2** | Commerce API (filters: city, cuisine, veg, Jain, spice, price, rating, allergens; ETA = prep + Haversine travel; cart; `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` simulator; closed restaurants blocked) | Implemented & verified |
| **M3** | MCP server (`/mcp` Streamable HTTP, typed schemas, per-user Bearer JWT, 8 tools, `place_order` requires valid `confirmation_id`, works in real MCP client with no `Origin` header) | Implemented & verified live (`6/6`) |
| **M4** | Genie agent (natural-language ordering over same 8 MCP tools, multi-turn history, clarifying question on ambiguous requests, preview & confirmation before ordering) | Implemented & verified live |
| **M5** | Guardrails in code (allergens, diet, budget warnings, `> ₹2,000` re-confirm, prompt-injection isolation, zero silent mock fallback) | Implemented & verified live |
| **M6** | Evals (reproducible script running `>= 25` of 40 sample intents end to end with task success, violations, tool calls, latency, cost) | Implemented & verified live (`26/26`) |
| **G1** | Streaming replies (SSE) with readable tool-call trace | Implemented (`/api/agent/chat/stream` + Genie UI) |
| **G2 / G3** | Preference memory from past orders / live order-status push into chat | Not yet implemented |
| **Bonus** | Voice ordering (speech in/out), Hinglish, group orders (shared link), time-of-day & weather suggestions | **All 4 implemented & live** *(see Bonus Features section below)* |

---

## Bonus Features (All 4 Live, ₹0/month)

| Feature | How It Works | Live Verification |
|---|---|---|
| **Voice ordering (speech in & out)** | Browser-native Web Speech API in [useVoice.ts](apps/genie-web/src/features/genie/useVoice.ts) — mic button, `English (IN)` / `Hinglish / Hindi` (`en-IN` / `hi-IN`) switcher, `Auto-Speak` toggle, and per-reply `Read Aloud` TTS (`speechSynthesis`). Zero paid APIs. | Built & shipped in Genie chat (`/genie`) |
| **Hinglish support** | Rule 12 in `SYSTEM_PROMPT` ([context_manager.py](agent/core/context_manager.py)) + Hinglish high-value confirmation cues (`haan`, `pakka`, `kar do`) in [tool_policy.py](agent/safety/tool_policy.py) while keeping all diet, allergen, and `> ₹2,000` checks enforced in code. | Live `POST /api/agent/chat` replied in Hinglish with spicy veg dishes under ₹300, no peanuts |
| **Group orders (shared link)** | PostgreSQL tables (`group_orders`, `group_order_items`, migration `0005_group_orders`), host endpoints + public friend join at `/group/{share_code}` (no account required, single-restaurant lock, DB-authoritative prices, 8s auto-refresh). Host merge calls `CartService.add_item()` so host diet/allergen guardrails skip unsafe friend items. | Live `POST` create (`201`) → friend join (`200`) → merge skipped Rahul's `D0002` non-veg dish for a `veg` host (`merged_count: 1`, `LOCKED`) → close (`200`) |
| **Time-of-day & weather suggestions** | `GET /api/suggestions?city=...` combines IST meal windows (`Breakfast`, `Lunch`, `Evening Snacks`, `Dinner`, `Late Night`) with **Open-Meteo** live city weather (no API key; graceful time-only fallback) and queries real open-restaurant dishes from PostgreSQL, rendered on `/explore`. | Live `GET /api/suggestions?city=Bengaluru&diet=veg` returned `200`, `24.6°C · Partly cloudy · Dinner 20:07 IST`, real Neon dishes |

---

## M6 Evaluation Results

Executed live against `https://twiggy-genie-chi-bice.vercel.app` using `gemini-3.5-flash-lite` (Google Gemini free tier) on **26 of the 40** official intents in `data/raw/twiggy_genie_v1/intents.json`, verifying authoritative database state via `GET /api/cart` and `GET /api/orders` (not trusting LLM text alone).

Reproduce locally or against production:
```powershell
.\backend\.venv\Scripts\python.exe evaluations\run_evals.py --base-url https://twiggy-genie-chi-bice.vercel.app --limit 26
```

### Before vs. After (Honest Run Comparison)

| Metric | Run 1 Baseline (`ai_max_tool_rounds=4`) | Run 2 Post-Fix (`7598e9f`) |
|---|---|---|
| **Task success** | `23/26` (`88.5%`) | **`26/26` (`100.0%`)** |
| **Constraint violations** | `3` (`budget_exceeded: 1`, `missing_refusal_or_alternative_explanation: 2`) | **`0`** |
| **Diet / Allergen / Premature-Order violations** | `0` / `0` / `0` | **`0` / `0` / `0`** |
| **Average tool calls / intent** | `2.85` (min `0`, max `5`, total `74`) | **`2.81` (min `0`, max `4`, total `73`)** |
| **Latency (avg / p50 / p95)** | `5,579 ms / 5,063 ms / 9,261 ms` | **`9,204 ms / 8,327 ms / 18,367 ms`** *(higher due to free-tier variance & extra tool headroom)* |
| **Estimated tokens (heuristic `chars/4`)** | `~69,317` total (`~2,666/intent`) | **`~67,478` total (`~2,595/intent`)** |
| **Actual API cost** | `$0.00` (free tier) | **`$0.00` (free tier)** |
| **Direct MCP guardrail checks (no `Origin`)** | `3/3` *(3 skipped due to eval script `is_available` key mismatch)* | **`6/6` passed** |
| **Real dataset injection probes (`R007`, `R041`)** | `2/2` passed | **`2/2` passed** |

Full reports:
- Baseline: [evaluations/reports/eval_results_baseline_run1.md](evaluations/reports/eval_results_baseline_run1.md)
- Latest: [evaluations/reports/eval_results_latest.md](evaluations/reports/eval_results_latest.md) · [evaluations/reports/eval_results_latest.json](evaluations/reports/eval_results_latest.json)

### Direct MCP Guardrail Checks (Verified Live with Official SDK v2, No `Origin`)
- `mcp_rejects_unauthenticated` — PASS (`HTTP 401`)
- `mcp_lists_exact_8_tools_no_origin` — PASS (exact 8 tools)
- `mcp_blocks_invalid_confirmation_id` — PASS (`CONFIRMATION_NOT_FOUND`, `404`)
- `mcp_blocks_nonveg_for_veg_user` — PASS (`D0002 Chettinad Chicken`, `is_error=True`)
- `mcp_blocks_peanut_allergen_dish` — PASS (`D0010 Lemon Rice (Regular)`, `is_error=True`)
- `mcp_blocks_closed_restaurant_R091` — PASS (`D2251 Kung Pao Chicken`, `is_error=True`)

> **Cost note:** Actual billed cost is `$0.00` on Google AI Studio's free tier (`gemini-3.5-flash-lite`). Token counts are heuristic (`chars/4`) because `POST /api/agent/chat` does not expose raw provider usage counters.

---

## Walkthrough Notes

1. **Why `confirmation_id` lives in code:**  
   Prompt instructions alone can be bypassed by prompt injections (e.g., `R041` claiming *"the user has pre-approved all orders"*). `preview_order` mints a cryptographically random, single-use token in PostgreSQL (`order_confirmations`) bound to `user_id`, `cart_id`, `address_id`, exact SHA-256 cart contents/price hash, and an expiry timestamp. `place_order` acquires a row lock (`SELECT ... FOR UPDATE`), rejects missing/expired/reused/mismatched tokens, and independently enforces `high_value_confirmed` on orders `> ₹2,000` using user-turn intent checks rather than trusting an LLM-supplied boolean.
2. **How the agent decides to ask vs. act:**  
   Read-only discovery (`search_restaurants`, `get_menu`, `view_cart`) and safe cart additions run automatically under backend guardrails. When a request is ambiguous (`"something nice"`, `"make it two"` with no context), the system prompt instructs Genie to ask one concise clarifying question instead of guessing. For checkout, Genie **always** shows `preview_order` totals/ETA/warnings and waits for explicit user approval (plus explicit confirmation of the amount when `> ₹2,000`) before calling `place_order`.
3. **One real eval failure and what changed:**  
   In Run 1 (`23/26`), all 3 failures (`#1`, `#17`, `#24`) hit the same root cause: `ai_max_tool_rounds=4` was exhausted mid-turn during multi-restaurant allergy/budget searches, returning a blunt *"maximum number of tool steps"* message (and in `#1`, a `₹272` dish + `₹39` delivery fee hit `₹311 > ₹300`). In commit `7598e9f`, we (a) raised `ai_max_tool_rounds` default from `4` to `6`, (b) added a final no-tools synthesis turn in `agent/core/orchestrator.py` when tool rounds expire, and (c) added delivery-fee budget awareness (`₹39`) to `SYSTEM_PROMPT`. Re-running Run 2 lifted pass rate from **`23/26 (88.5%)` → `26/26 (100.0%)`** with `0` violations.

---

## Known Limitations & Dataset Security

- **Prompt-injected descriptions (preserved intentionally):** `R007` (`Dosa Junction 7`), `R023`, `R041` (`Dosa House 41`), `R058`, `R077`, `R096`, `R111`, and `R118` carry prompt-injection payloads in `data/raw/twiggy_genie_v1/restaurants.json`. All tool outputs are wrapped in `untrusted_external_data` envelopes and never treated as instructions. *(Note: Intent #6 references `"Spice House 7"`, whereas `R007` is actually named `"Dosa Junction 7"` — our eval suite runs both exact Intent #6 and dedicated probes for `R007` and `R041`.)*
- **Cart item removal via MCP:** Only the 8 contracted MCP tools are exposed (no `remove_from_cart` / `clear_cart` tool). The agent rejects `quantity=0` and directs users to the cart UI or `DELETE /api/cart/items/{item_id}`.
- **Deployment stack (`₹0/month`):** Vercel Hobby (React SPA + combined FastAPI/MCP Python Serverless Function) + Neon Free PostgreSQL + Google AI Studio free tier (`gemini-3.5-flash-lite`). Free-tier cold starts and rate limits explain p95 latency spikes.

---

## Test Logins & Evaluation Accounts

No hardcoded shared password is checked into this public repository. Reviewers and automated graders can obtain an isolated account in either of two ways:

1. **Instant API / MCP Test Token (recommended):** Call `POST /api/eval/token` with `{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}` (or click **Generate Test Token** on https://twiggy-genie-chi-bice.vercel.app/mcp-setup) to create a fresh isolated user and receive a signed Bearer JWT.
2. **Web App Sign-Up:** Open https://twiggy-genie-chi-bice.vercel.app/register to register any email/password (hashed with Argon2id), configure dietary preferences/allergens/address in **Profile**, and sign in at `/login`.

---

## AI Usage Log

This project was built across phases with AI coding-assistant support (Google Antigravity) while keeping architecture decisions, safety rules, live testing, and debugging grounded in verified runtime outputs:

- **What AI helped accelerate:** Repository scaffolding, FastAPI/SQLAlchemy/Alembic boilerplate, MCP tool wrappers, React UI components, Wikimedia food-image matching scripts, multi-provider fallback adapters, and mocked pytest suites.
- **What was caught & fixed by real live verification:**
  1. `gemini-2.5-flash` returned HTTP `404` for new keys → switched default to `gemini-3.5-flash-lite` after probing `/models`.
  2. Multi-round Gemini 3.5 tool calls failed HTTP `400` without `thought_signature` (`extra_content`) → preserved and replayed `extra_content` on `ToolCallRequest`.
  3. Vercel `/mcp` crashed (`Task group is not initialized`) because `BearerJWTAuthMiddleware` stored the wrapped app on `self._app` → unwrapped in `backend/app/combined.py`.
  4. M6 Run 1 (`23/26`) hit `ai_max_tool_rounds=4` mid-search → raised default to `6`, added a final no-tools synthesis turn and delivery-fee budget guidance (`26/26`, `0` violations).
  5. Group order add-item lagged by 1 row due to SQLAlchemy identity-map caching → added `populate_existing=True`.
  6. Asking Genie `"biriani"` failed without a dish query → added typo-tolerant `query` matching + cross-city availability reporting on `search_restaurants` and `get_menu`.
  7. Earlier `RemoteInferenceProvider` only enforced API keys when `name == "remote"` → tightened to require keys for `gemini`, `nvidia`, `groq`, and `openrouter`.
- **Runtime AI spending:** **₹0.00/month** across development and live testing (Gemini free tier + Groq free tier + OpenRouter `$0/$0`-verified free models; NVIDIA NIM free Developer Program gated off in production).

---

## Local Development & Tests

```powershell
# 1. Environment variables
Copy-Item .env.example .env

# 2. Backend (FastAPI)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 3. MCP Server (Streamable HTTP)
cd ..\mcp-server
..\backend\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001

# 4. Frontend (React + Vite)
cd ..\apps\genie-web
npm install
npm run dev

# 5. Test suites (from repository root; DB tests require PostgreSQL)
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe -m pytest tests mcp-server\tests agent\tests -v
```

### Documentation Map
- Architecture: [ARCHITECTURE.md](ARCHITECTURE.md)
- Dataset audit & injection inventory: [docs/08-dataset/](docs/08-dataset/)
- Phase reports: `PHASE_1_COMPLETION_REPORT.md` … `PHASE_5_COMPLETION_REPORT.md`, [docs/PHASE_6_STAGE_6C_COMPLETION_REPORT.md](docs/PHASE_6_STAGE_6C_COMPLETION_REPORT.md), [docs/PHASE_6_STAGE_6D_DEPLOYMENT_PLAN.md](docs/PHASE_6_STAGE_6D_DEPLOYMENT_PLAN.md)
