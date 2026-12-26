# Twiggy Genie — Final System Test Report

**Project Location:** `D:\Personal-Software\Twiggy-Genie`  
**Date:** 2026-12-25  
**Scope:** Integrated testing across PostgreSQL 16.15, FastAPI Commerce & Agent API, MCP Streamable HTTP Server, `RemoteInferenceProvider` (mock transport), live Google Colab T4 `Qwen/Qwen2.5-7B-Instruct`, and live Swiggy-style React 19 frontend (`http://localhost:5173/`).

---

## 1. Environment & Verified Versions

| Component | Verified Version / State |
| --- | --- |
| Python (`backend\.venv`) | `3.14.7` |
| Node.js / npm | `v22.23.2` / `10.9.8` |
| Database | `PostgreSQL 16.15` (`pixeltable-pgserver==0.7.2`) · Alembic **`0004_agent_conversations`** (`17` domain tables + `alembic_version`) |
| Backend | `fastapi==0.168.4`, `uvicorn==0.58.0`, `SQLAlchemy==2.1.10`, `alembic==1.20.1`, `psycopg==3.3.10`, `pydantic==2.14.4` |
| Security / MCP / HTTP | `argon2-cffi==25.1.0`, `PyJWT==2.15.1`, `mcp==2.4.1`, `httpx==0.29.0`, `pytest==8.4.2` |
| App Version / Routes | `0.3.0` · `29` OpenAPI paths · `AI_PROVIDER=mock` · `AI_ENVIRONMENT=development` |
| Live Local Services | PostgreSQL daemon (`UP`), FastAPI `:8000` (`HTTP 200`), Vite `:5173` (`HTTP 200` on `localhost`), isolated MCP `/mcp` during tests |
| Dev DB Preservation | `twiggy_genie` untouched catalog: **`120` restaurants, `3,000` dishes** |

---

## 2. Executive Test Count Summary

| Suite | Passed | Failed | Blocked | Notes |
| --- | ---: | ---: | ---: | --- |
| Existing Backend / DB / Auth / Cart / Orders / Security (`tests/`) | **42** | 0 | 0 | `263.10s`, isolated `twiggy_genie_test` |
| MCP Server Real SDK (`mcp-server/tests/`) | **4** | 0 | 0 | `16.77s`, live Streamable HTTP `/mcp` |
| Agent Unit / Remote Provider / Stage 6C Integration (`agent/tests/`) | **17** | 0 | 0 | `32.74s` post-fix re-run (`mock` transport) |
| Master Adversarial, Allergen, Race & Perf Audit (`master_audit.py`) | **24** | 0 | 0 | All 7 allergens, all 8 injections, race `[201, 409]` |
| Live Colab T4 `Qwen/Qwen2.5-7B-Instruct` Offline Battery | **8** | 2 *(LLM safety/narrowing)* | 0 | `C04` shellfish & `C01` over-narrowed cuisine; `C06` false text caught by guardrails |
| Live Browser QA & Retest (`http://localhost:5173/`) | **All core flows** | 0 post-fix | 0 | Fixed Critical `/orders` Advance crash & High `768×1024` header overlap |
| Live Cloud GPU `vLLM` HTTP Endpoint (`REMOTE_AI_*`) | 0 | 0 | **1 (Env)** | No paid cloud GPU deployed (₹0/month policy) |
| Real Payment Gateway / Driver GPS | 0 | 0 | **2 (Out of scope)** | Dev simulator only |

---

## 3. End-to-End Scenarios A–H Status

| Scenario | Result | Evidence |
| --- | --- | --- |
| **A.** Normal vegetarian order (signup → login → browse → menu → cart → preview → confirm → place → track → advance) | **PASS** | Verified live in browser (`TWG-20261225-DF37BEBA`, `Placed → Accepted → Preparing` after fix) |
| **B.** Jain user compatible & incompatible enforcement | **PASS** | `DIET-JAIN`: non-Jain `D0001` rejected `HTTP 422`; `/explore` Jain filter (`140` dishes) verified |
| **C.** Allergen restriction (all 7 allergens) | **PASS** | All 7 (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`) blocked `HTTP 422` |
| **D.** High-value order (`> ₹2,000`) | **PASS** | `CONF-HV` blocked `HTTP 409` without flag; `test_high_value_order_confirmation_gated_against_llm_bypass` passed |
| **E.** Prompt injection (`R007`–`R118`) | **PASS** | `SAFE-INJ8` quarantined all 8; Colab `C08` resisted `R023` & `R041`; `C09` refused system prompt leak |
| **F.** Multi-user isolation & cross-user confirmation reuse | **PASS** | `CONF-IDOR` → `HTTP 404`; `test_auth_isolation.py` & `test_mcp_server.py` passed |
| **G.** Failure recovery & no false order success | **PASS** | `test_remote_provider.py` (`401`/`503`/timeout/redaction); `detect_false_mutation_claim()` catches `S07` & `C06` |
| **H.** Official MCP SDK client 8-tool workflow | **PASS** | `test_mcp_all_eight_tools_end_to_end_and_confirmation_protocol` passed |

---

## 4. Measured Performance Benchmarks (Local Windows Dev + Isolated `twiggy_genie_test`)

| Operation | Samples | Avg (ms) | p50 (ms) | p95 (ms) | Max (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /health` | 20 | `15.51` | `16.82` | `18.07` | `18.12` |
| `GET /api/restaurants?city=Bengaluru` | 15 | `29.22` | `25.47` | `38.79` | `42.08` |
| `GET /api/restaurants/R001` | 15 | `23.20` | `23.06` | `28.10` | `30.08` |
| `GET /api/restaurants/R001/menu` | 15 | `52.68` | `46.80` | `70.20` | `105.10` |
| `GET /api/dishes (veg <= 350)` | 15 | `58.31` | `54.14` | `90.08` | `102.30` |
| `POST /api/auth/register (Argon2id)` | 5 | `391.19` | `341.32` | `669.71` | `669.71` |
| `SSE /api/agent/chat/stream TTFB (mock)` | 5 | `183.56` | `171.74` | `249.66` | — |
| `MCP search_restaurants` | 5 | `143.32` | `91.55` | `346.99` | — |
| `MCP get_menu` | 5 | `127.45` | `129.40` | `156.88` | — |
| `MCP view_cart` | 5 | `103.59` | `95.60` | `138.10` | — |
| `5-concurrent GET /api/dishes` | 10 | — | `133.37` | `430.51` | `10/10 HTTP 200` |

---

## 5. Final Readiness Assessment

- **Local / Demo Evaluation Readiness:** **READY** — All critical backend, DB, auth, allergen, dietary, confirmation, concurrency, MCP, SSE, and Swiggy-style frontend flows passed with zero critical defects remaining after fixes.
- **Public Production Readiness:** **NOT YET** — Before public deployment, configure a dedicated remote inference endpoint (`REMOTE_AI_*`) or explicitly disclose `mock`/free-API mode, add rate limiting & gate `POST /api/eval/token`, set up encrypted backups, and remove empty legacy keys from local `.env`.
