# Twiggy Genie — Phase 5 Completion Report

> **Date:** 2026-12-23  
> **Project Location:** `D:\Personal-Software\Twiggy-Genie`  
> **Phase Status:** **Complete — Ready for Review & Approval (STOP before Phase 6)**

---

## 1. Summary of Completed Work

Phase 5 implemented a standalone **Model Context Protocol (MCP)** server (`mcp-server/`) using the **official MCP Python SDK (`mcp 2.4.1`)** over **stateless Streamable HTTP** (`/mcp`), exposing Twiggy Genie's food-commerce backend through **8 standardized, typed, Bearer-JWT-authenticated tools** without duplicating business logic or bypassing security checks:

- Inspected the installed `mcp 2.4.1` SDK API before coding (`FastMCP` was renamed to `MCPServer` in `mcp 2.x`; client results use snake_case `is_error`, `structured_content`, `server_info`, `input_schema`, `output_schema`).
- Built modular `mcp-server/app/` architecture (`server.py`, `auth.py`, `config.py`, `context.py`, `dependencies.py`, `schemas/`, `tools/`, `utils/`) plus `main.py` loader (`twiggy_mcp` alias to prevent collision with `backend/app`).
- Implemented `BearerJWTAuthMiddleware` guarding `/mcp` by reusing the backend's `decode_access_token` (`HS256` pinned) and live PostgreSQL `users` lookup (`is_active` enforcement).
- Applied SDK-native `TransportSecuritySettings` (DNS rebinding protection, `Host` & `Origin` allowlist checks) and CORS configuration driven by `MCP_ALLOWED_ORIGINS`.
- Implemented all **8 standardized tools** reusing backend repositories and services directly (`CartService`, `OrderService`, `RestaurantRepository`, `DishRepository`, `SafetyService`, `PricingService`, `EtaService`).
- Updated `.env.example` with `MCP_HOST`, `MCP_PORT`, `MCP_SERVER_URL`, and `MCP_ALLOWED_ORIGINS`.
- Created all required Phase 5 MCP documentation and `mcp-server/README.md`, and updated root/architecture docs.
- Verified **4 / 4 live official MCP client integration tests** + **42 / 42 full Phase 1–4 regression tests** (**46 / 46 passing tests**) against PostgreSQL 16.15.

**Strict Phase Boundary Honored:** No Genie AI conversational agent, LLM provider SDK, Gemini/Groq/OpenRouter integration, chat streaming UI, full website UI, payment gateway, or real delivery integration were implemented.

---

## 2. MCP Architecture & SDK Details

- **Official SDK:** `mcp==2.4.1` (`from mcp.server.mcpserver import MCPServer`)
- **Transport:** Stateless Streamable HTTP (`streamable_http_path="/mcp"`, `stateless_http=True`, `json_response=True`)
- **Transitive packages installed:** `mcp-types 2.4.1`, `httpx2 2.18.1`, `httpcore2 2.18.1`, `jsonschema 4.26.0`, `cryptography 51.0.1`, `python-multipart 0.0.37`, `pywin32 312`, `sse-starlette 4.0.1`, `truststore 0.10.5`
- **No AI/LLM API keys required** to run or test the MCP server.
- **Health endpoint:** `GET /health` returns `{ "app": "Twiggy Genie MCP Server", "status": "ok", "transport": "streamable-http", "endpoint": "/mcp", "version": "0.5.0" }`.

---

## 3. Authentication & Transport Security

- **Bearer JWT Middleware (`mcp-server/app/auth.py`):**
  - Protects `/mcp` (and subpaths); allows `OPTIONS` preflight and `/health`.
  - Extracts `Authorization: Bearer <JWT>`.
  - Reuses `app.core.security.decode_access_token` (single JWT verifier; zero duplicate auth system).
  - Queries PostgreSQL `users` table (`401` on missing/malformed/expired/unknown user; `403` on inactive user).
  - Stores verified `AuthenticatedPrincipal(user_id, email)` in a per-request `ContextVar` reset in `finally:` — completely independent of MCP session IDs or client headers.
  - Never logs bearer tokens or secrets.
- **Origin & DNS Rebinding Protection:** `TransportSecuritySettings(enable_dns_rebinding_protection=True, validate_host=True, validate_origin=True)` rejects untrusted `Origin` headers with HTTP `403`.
- **Tool Argument Isolation:** Verified via `list_tools()` that **zero** tools accept `user_id`, `price`, `total`, or `confirmed=true`.

---

## 4. Eight Standardized MCP Tools

| # | Tool Name | Auth | Reuses Backend | Output Schema |
|---|---|---|---|---|
| 1 | `search_restaurants` | Bearer JWT | `Restaurant`, `Dish` PostgreSQL queries (`EXISTS` subquery for diet/budget) | `SearchRestaurantsOutput` |
| 2 | `get_menu` | Bearer JWT | `RestaurantRepository`, `DishRepository` (conservative diet/allergen filtering) | `GetMenuOutput` |
| 3 | `add_to_cart` | Bearer JWT | `CartService.add_item` | `CartOutput` |
| 4 | `view_cart` | Bearer JWT | `CartService.get_active_cart` | `CartOutput` |
| 5 | `preview_order` | Bearer JWT | `OrderService.preview_order` (**does NOT place order**) | `PreviewOrderOutput` |
| 6 | `place_order` | Bearer JWT | `OrderService.place_order` (requires `confirmation_id`; `+ high_value_confirmed` if `> ₹2,000`) | `PlaceOrderOutput` |
| 7 | `track_order` | Bearer JWT | `OrderService.track_order` | `TrackOrderOutput` |
| 8 | `cancel_order` | Bearer JWT | `OrderService.cancel_order` | `CancelOrderOutput` |

All free-text restaurant descriptions are isolated in `untrusted_description` with `data_trust_notice`.

---

## 5. Automated Test & Validation Results

### A. Official MCP Client Integration Tests (`mcp-server/tests/test_mcp_server.py`)
- **Result:** **`4 passed, 1 warning in 15.71s`** (against live uvicorn `/mcp` + isolated `twiggy_genie_test` PostgreSQL 16.15):
  - `test_mcp_auth_and_origin_enforcement` **PASS** (missing/malformed/expired/ghost JWT → `401`; inactive user → `403`; disallowed `Origin` → `403`; `/health` → `200`).
  - `test_mcp_initialize_and_tool_discovery` **PASS** (`initialize()`, exact 8 tools, typed `input_schema` & `output_schema`, zero `user_id` input args).
  - `test_mcp_all_eight_tools_end_to_end_and_confirmation_protocol` **PASS** (full sequence across all 8 tools; preview does not place; reused confirmation rejected with `CONFIRMATION_ALREADY_USED`; re-cancel rejected with `ORDER_NOT_CANCELLABLE`).
  - `test_mcp_safety_high_value_and_cross_user_isolation` **PASS** (`ALLERGEN_CONFLICT`, `ALLERGEN_UNKNOWN`, `RESTAURANT_CLOSED`, `DIETARY_CONFLICT`, `> ₹2,000` `HIGH_VALUE_CONFIRMATION_REQUIRED`, `CONFIRMATION_EXPIRED`, cross-user address/cart/order/confirmation isolation, and concurrent `asyncio.gather` duplicate `place_order` creating **exactly 1 order**).

### B. Full Phase 1–4 Backend Regression Suite (`backend` Pytest)
- **Result:** **`42 passed, 4 warnings in 210.19s`** (exit code `0`) — zero regressions after installing `mcp 2.4.1` and transitive updates.

### C. Live Standalone Server & Secret Scan
- Standalone `uvicorn main:app --host 127.0.0.1 --port 8016`:
  - `GET /health` → `200 OK` (`"transport":"streamable-http","endpoint":"/mcp","version":"0.5.0"`)
  - Unauthenticated `POST /mcp` → `401 Unauthorized`
- Secret scan outside `.env`: **`0` matches**.

### Errors Encountered & Resolved During Testing
1. **`mcp 2.x` renamed `FastMCP` → `MCPServer`:** Caught during pre-implementation SDK inspection; implemented directly against `mcp.server.mcpserver.MCPServer`.
2. **`mcp 2.4.1` client uses snake_case fields:** Initial test run hit `AttributeError` on `serverInfo`, `isError`, `structuredContent`, `inputSchema`, `outputSchema`. Updated test assertions to `server_info`, `is_error`, `structured_content`, `input_schema`, `output_schema`.
3. **`mcp 2.4.1` prefixes `ToolError` text with `Error executing tool ...:`:** Updated test error parser to extract the embedded JSON error object cleanly.

---

## 6. External Client Compatibility Status

- **Verified:** Official Python MCP SDK `2.4.1` client (`streamable_http_client` + `ClientSession`) over real HTTP `/mcp`.
- **Not yet live-tested:** Commercial hosted assistants (ChatGPT, Claude, Gemini) require public HTTPS deployment and host-specific connector configuration (e.g., OAuth 2.1 / RFC 9728 metadata where required). Documented honestly in `docs/04-mcp/MCP_CLIENT_INTEGRATION.md`.

---

## 7. Documentation Created / Updated

- Created: `mcp-server/README.md`
- Created: `docs/04-mcp/MCP_AUTHENTICATION.md`
- Created: `docs/04-mcp/MCP_TRANSPORT_SPECIFICATION.md`
- Created: `docs/04-mcp/MCP_CONFIRMATION_PROTOCOL.md`
- Created: `docs/04-mcp/MCP_CLIENT_INTEGRATION.md`
- Created: `docs/04-mcp/MCP_ERROR_SPECIFICATION.md`
- Updated: `docs/04-mcp/MCP_ARCHITECTURE.md`
- Updated: `docs/04-mcp/MCP_TOOL_SPECIFICATION.md`
- Updated: `docs/02-architecture/ARCHITECTURE.md`
- Updated: `ARCHITECTURE.md`
- Updated: `.env.example`
- Created: `PHASE_5_COMPLETION_REPORT.md`

---

## 8. Known Limitations

- No OAuth 2.1 authorization server / RFC 9728 protected-resource metadata endpoint yet (uses direct Bearer JWT; add OAuth wrapper if required by specific external MCP hosts in deployment).
- No application-level rate limiting on `/mcp`.
- `mcp-server/requirements.txt` relies on the shared `backend/.venv` in local development (cleanly separated packages for containerization in deployment phase).
- Docker is not installed locally; PostgreSQL 16.15 runs via `scripts/manage_local_pg.py serve`.

---

## 9. Local Startup Commands

### Terminal 1 — PostgreSQL 16
```powershell
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe scripts\manage_local_pg.py serve
```

### Terminal 2 — Commerce API (`http://127.0.0.1:8000`)
```powershell
cd D:\Personal-Software\Twiggy-Genie\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Terminal 3 — MCP Server (`http://127.0.0.1:8001/mcp`)
```powershell
cd D:\Personal-Software\Twiggy-Genie\mcp-server
..\backend\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001
```

### Run All Tests
```powershell
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe -m pytest mcp-server\tests\test_mcp_server.py -v
cd D:\Personal-Software\Twiggy-Genie\backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 10. Phase 6 Prerequisites

1. Select the LLM provider (e.g., Gemini, Groq, OpenRouter, Cloudflare) and configure the provider-independent agent adapter (`agent/`).
2. Wire the agent strictly through the verified MCP Streamable HTTP server (`/mcp`) with untrusted-data framing around `untrusted_description`.
3. Implement end-to-end evaluations against `data/raw/twiggy_genie_v1/intents.json` (≥ 25 / target 40 intents) plus all 8 prompt-injected restaurant probes (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).
4. Prepare full frontend integration (`apps/genie-web/`) when approved.

---

**STOP:** Phase 5 is complete and verified. Waiting for your explicit approval before starting Phase 6.
