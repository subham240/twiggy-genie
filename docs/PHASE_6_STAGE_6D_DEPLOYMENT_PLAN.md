# Twiggy Genie — Phase 6 Stage 6D Deployment Architecture & ₹0/Month Readiness Plan

**Status:** Planning & readiness specification ONLY — **no infrastructure has been deployed, no external accounts created, and ₹0 spent.**  
**Budget Constraint:** Strictly **₹0 / month** (zero paid plans, zero paid APIs, zero surprise overages).  
**Date:** 2026-12-23

> **Cloud AI Provider Update:** Twiggy Genie now defaults to **Google Gemini API** via its OpenAI-compatible interface (`AI_PROVIDER=remote`, `REMOTE_AI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`, `REMOTE_AI_MODEL=gemini-3.5-flash-lite`). See [GEMINI_CLOUD_DEPLOYMENT.md](GEMINI_CLOUD_DEPLOYMENT.md) for the active cloud deployment guide.  
> **Executive Reality Check:**  
> At **₹0/month**, Twiggy Genie's **static React frontend**, **PostgreSQL database (small demo scale)**, and **sleeping FastAPI/MCP web service** can be hosted reliably enough for demos and personal portfolios.  
> **Self-hosted 24×7 GPU inference for `Qwen/Qwen2.5-7B-Instruct` CANNOT be hosted for ₹0/month.** No provider offers a persistent free 16–24 GB VRAM GPU, free CPU containers (512 MB RAM) cannot load the model, and Google Colab forbids persistent web-service hosting/tunnels. A ₹0/month deployment must either use a **usage-limited OpenAI-compatible free API tier** (with strict privacy/quota caveats) via `RemoteInferenceProvider`, or run in **`AI_PROVIDER=mock`** mode for commerce-only demos.

---

## 1. Service Classification: Persistent vs. Sleeping vs. Temporary vs. Quota-Limited

| Category | Meaning | Twiggy Genie Fit |
| --- | --- | --- |
| **Genuinely Persistent Free Hosting** | Always-on static/data tier with no short expiry window | `Cloudflare Pages` (static SPA); `Neon` Free Postgres (with 5-min compute scale-to-zero, persistent storage) |
| **Free-Tier Sleeping Compute** | No bill, spins down when idle, 30–60 s cold start | `Render` Free Web Service (15-min idle sleep), `Koyeb` Free (1-hr sleep, card required) |
| **Temporary / Interactive Free Compute** | Ephemeral notebooks/shared GPU time; **NOT for production** | `Google Colab` (dev/benchmark only, no tunnels), `HF Spaces ZeroGPU` (~5 min/day, Gradio only) |
| **Usage-Limited Free APIs** | External serverless inference with hard RPM/RPD/Neuron caps | `Google AI Studio` (Gemini Flash free), `Groq` free, `OpenRouter :free`, `Cloudflare Workers AI` |
| **Always-Free VM (Conditional)** | Persistent ARM VM, requires credit card & idle reclamation risk | `Oracle Cloud` Always Free Ampere A1 (2 OCPU / 12 GB RAM; card required, capacity scarce) |

---

## 2. Complete Deployment Architecture Diagram (Recommended ₹0/Month Topology)

```mermaid
flowchart LR
    subgraph Users["Users & External Clients"]
        Browser["Web Browser (Desktop / Mobile)"]
        ExtMCP["External MCP Clients (ChatGPT / Claude / Gemini)"]
    end

    subgraph Edge["Genuinely Persistent Edge (₹0/mo)"]
        CFPages["Cloudflare Pages\n(apps/genie-web static build)"]
    end

    subgraph Compute["Sleeping Free Compute (₹0/mo, no card)"]
        Render["Render Free Web Service\nFastAPI Commerce API (/api/*)\n+ Agent Orchestrator (/api/agent/*)\n+ Optional Co-Mounted MCP (/mcp)"]
    end

    subgraph Data["Persistent Free DB (₹0/mo, no 30-day wipe)"]
        Neon[("Neon Serverless PostgreSQL\n1 GB storage · TLS required\n100 CU-hrs/mo · 5-min scale-to-zero")]
    end

    subgraph Inference["Remote LLM Layer (Swap via REMOTE_AI_*)"]
        FreeAPI["Option A (₹0/mo): Usage-Limited\nOpenAI-Compatible Free API\n(e.g., Gemini Flash / Groq)"]
        MockMode["Option B (₹0/mo): AI_PROVIDER=mock\n(Always available fallback)"]
        FutureGPU["Future Paid Upgrade Only:\nDedicated Cloud GPU (vLLM)\nQwen/Qwen2.5-7B-Instruct"]
    end

    Browser -->|"HTTPS (unlimited static BW)"| CFPages
    Browser -->|"HTTPS + Bearer JWT\n(REST & SSE /api/agent/chat/stream)"| Render
    ExtMCP -->|"Streamable HTTP + Bearer JWT\n(/mcp + Origin/Host checks)"| Render
    Render -->|"psycopg3 + SSL (sslmode=require)"| Neon
    Render -.->|"Authorization: Bearer REMOTE_AI_API_KEY\n(OpenAI-compatible /v1/chat/completions)"| FreeAPI
    Render -.->|"Offline fallback"| MockMode
    Render -.->|"Future config swap only"| FutureGPU
```

*Why co-mount `/mcp` inside the single Render FastAPI service at ₹0/month?*  
Running `backend/` and `mcp-server/` as **two separate** sleeping free web services doubles cold-start failures (a user's chat call wakes service A, which times out calling sleeping service B) and consumes twice the free instance-hour budget. Because `mcp-server/app/server.py` already builds a standard Starlette ASGI app and reuses `backend/app`, mounting it at `/mcp` inside one ASGI process eliminates inter-service cold-start cascades while preserving strict `BearerJWTAuthMiddleware` and `TransportSecuritySettings`. *(Standalone dual-service deployment remains valid once on non-sleeping infrastructure.)*

---

## 3. Free-Tier Infrastructure Comparison

### 3.1 React Frontend (`apps/genie-web/`, Vite Static Build)

| Option | Category | Free Limits | Card Required? | Commercial Use? | Verdict |
| --- | --- | --- | :---: | :---: | --- |
| **Cloudflare Pages** | Genuinely persistent | Unlimited bandwidth & static requests, 500 builds/mo, 25 MiB max file, 20,000 files | No | Yes | **Recommended** |
| **Vercel Hobby** | Genuinely persistent | Bandwidth & build caps; 10 s serverless function cap | No | **No** (personal only) | Alternative (non-commercial demos only) |

### 3.2 FastAPI Backend + MCP Streamable HTTP (`backend/` + `mcp-server/` + `agent/`)

| Option | Category | Specs / Limits | Sleep / Cold Start | Card Required? | Verdict |
| --- | --- | --- | --- | :---: | --- |
| **Render Free Web Service** | Sleeping compute | 750 instance-hrs/mo, no persistent disk | **15 min idle** → ~1 min wake | **No** | **Recommended** (no card, simple HTTPS) |
| **Koyeb Free** | Sleeping compute | 1 service, 512 MB RAM, **0.1 vCPU**, 2 GB disk, no custom domain | **1 hr idle** | **Yes** | Avoid unless card & EU/US region OK |
| **Oracle Cloud Always Free** | Always-free VM | Ampere A1 (2 OCPU, 12 GB RAM, 200 GB block, 10 TB egress) | Reclaimed if `< 20%` CPU for 7 days | **Yes** (non-prepaid) | Strongest free compute, but high setup/capacity friction |
| **Fly.io Free** | Trial/limited | Small trial; $5/mo credit requires card, rolls into PAYG | Machine stop/start | **Yes** (for $5 credit) | Not strictly zero-risk ₹0/mo |
| **HF Spaces CPU / ZeroGPU** | Temporary / demo | CPU dynamic requires PRO ($9/mo); ZeroGPU Gradio-only | 48 hr sleep | No | **Not suitable** for FastAPI/MCP API |

### 3.3 PostgreSQL Database (`twiggy_genie` — 17 tables, 120 restaurants, 3,000 dishes)

| Option | Category | Storage & Compute | Expiry / Pause | Backups | Verdict |
| --- | --- | --- | --- | --- | --- |
| **Neon Free** | Genuinely persistent storage | **1 GB** storage, **100 CU-hrs/mo** | Auto-suspend **5 min idle** (auto-wakes on query); **no 30-day wipe** | Limited branch/PITR window on free | **Recommended** |
| **Supabase Free** | Persistent storage (pauses) | **500 MB** DB, shared Nano (~500 MB RAM), 5 GB egress | **Pauses after 7 days** zero activity (manual dashboard restore) | **None** | Viable backup option |
| **Render Free Postgres** | **Temporary / expiring** | 1 GB SSD, 1 DB per workspace | **Expires after 30 days** (+14-day grace → deleted!) | None | **Rejected** for persistence |

*Sizing note:* Our entire seeded dataset (`120` restaurants, `3,000` dishes, `7` allergens, `3,133` links + schema/indexes) is well under **50 MB**, leaving > 90% headroom inside Neon's 1 GB free cap for demo users, carts, orders, and conversations.

### 3.4 Remote LLM Inference (`REMOTE_AI_*`)

| Option | Category | Model / Endpoint | Key Free Limits & Caveats | Production Fit |
| --- | --- | --- | --- | --- |
| **Google AI Studio (Gemini Flash)** | Usage-limited API | OpenAI-compatible (`/v1beta/openai/`) | No card; free-tier prompts may be used by Google to improve products (**no PII!**) | Best ₹0/mo demo API (non-sensitive data) |
| **Groq Free Tier** | Usage-limited API | OpenAI-compatible LPUs (`openai/gpt-oss-*`, `qwen/qwen3.8-27b`, etc.) | No card; ~10–30 RPM, 100–1,000 RPD, 8k TPM / 200k TPD | Good fast ₹0/mo demo API (tight rate caps) |
| **OpenRouter `:free`** | Usage-limited API | OpenAI-compatible aggregator | 20 RPM, **50 RPD** free (1,000 RPD requires $10 lifetime spend) | Low-volume testing only |
| **Cloudflare Workers AI** | Usage-limited API | Edge serverless inference | **10,000 Neurons/day**; fails cleanly when exhausted | Needs thin adapter or compatible route |
| **`AI_PROVIDER=mock`** | Local deterministic | Built-in `MockProvider` | Unlimited, zero latency, zero quota | Always-on fallback for UI/commerce |
| **Google Colab Tesla T4** | **Temporary interactive** | `Qwen/Qwen2.5-7B-Instruct` (Drive-cached) | ToS forbids web services/tunnels; disconnects & resets | **DEV/BENCHMARK ONLY — NEVER PROD** |
| **Self-hosted Cloud GPU (`vLLM`)** | Paid infrastructure | `Qwen/Qwen2.5-7B-Instruct` (≥ 24 GB VRAM) | Requires paid GPU (typically $0.30–$1+/hr) | **NOT available at ₹0/month** |

---

## 4. Environment Variable & Secrets Strategy

- **Frontend (`apps/genie-web/` on Cloudflare Pages):**
  - Only **public** build-time variables prefixed with `VITE_` (e.g., `VITE_API_BASE_URL=https://<render-service>.onrender.com`).
  - **NEVER** place `JWT_SECRET`, `DATABASE_URL`, or `REMOTE_AI_API_KEY` in frontend env vars or git.
- **Backend + MCP (`Render` Environment Secrets):**
  - Store all secrets strictly in Render's encrypted environment variable manager (never committed to `.env` or Git):
    - `APP_ENV=production`, `APP_VERSION=0.3.0`
    - `DATABASE_URL=postgresql+psycopg://...sslmode=require` (Neon pooled/direct URL)
    - `JWT_SECRET=<cryptographically-random-64+-char-secret>` (distinct from local dev)
    - `CORS_ORIGINS=https://<pages-domain>.pages.dev` (exact origin; never `*`)
    - `MCP_ALLOWED_ORIGINS=https://<pages-domain>.pages.dev`
    - `MCP_ALLOWED_HOSTS=<render-service>.onrender.com`
    - `AI_PROVIDER=remote` *(or `mock` for pure commerce demo)*
    - `AI_ENVIRONMENT=production` *(enforces non-empty `REMOTE_AI_API_KEY`!)*
    - `REMOTE_AI_BASE_URL`, `REMOTE_AI_API_KEY`, `REMOTE_AI_MODEL`
    - `REMOTE_AI_TIMEOUT=90`, `REMOTE_AI_TEMPERATURE=0.0`
- **Secret Rotation:** Rotate `JWT_SECRET` and `REMOTE_AI_API_KEY` immediately if exposed; keep local `.env` gitignored.

---

## 5. Database Persistence & Backup Strategy

1. **Primary DB:** Neon Serverless PostgreSQL (1 GB storage, TLS enforced via `sslmode=require`, migrations via `alembic upgrade head` run from CI/operator CLI using Neon's direct non-pooled URL).
2. **Idempotent Catalog Recovery:** `data/raw/twiggy_genie_v1/` stays versioned/preserved; `scripts/seed_db.py` can re-seed all 120 restaurants, 3,000 dishes, 7 allergens, and 3,133 links cleanly if ever needed.
3. **Zero-Cost Off-Site Backups:** Because free managed tiers offer minimal or no long-term backups, schedule a manual/GitHub-Actions weekly `pg_dump --format=custom` (encrypted with `age`/GPG, **never** storing plaintext user PII in a public repo!) to private encrypted storage or local workstation backup.
4. **Migration Discipline:** Run `alembic upgrade head` safely before switching traffic; never run destructive downgrades against production data.

---

## 6. Security & Networking Plan

- **HTTPS Everywhere:** Managed TLS on Cloudflare Pages, Render, and Neon (`sslmode=require`).
- **Strict CORS & Origin Checks:** Exact allowlist matching the deployed Cloudflare Pages domain on both FastAPI `CORS_ORIGINS` and MCP `TransportSecuritySettings` (`validate_host=True`, `validate_origin=True`, DNS rebinding protection enabled).
- **Authentication & Authorization Preserved:** Existing Argon2id hashing, HS256 JWT bearer tokens, DB-enforced user ownership checks (carts, orders, addresses, conversations), and `BearerJWTAuthMiddleware` on `/mcp` remain completely unchanged.
- **Safety Invariants Preserved:** Authoritative backend dietary/allergen filtering (fail-closed on unknown allergens), single-use SHA-256 hash-bound `confirmation_id` protocol, `> ₹2,000` explicit high-value confirmation gate, `untrusted_external_data` framing for prompt-injection defense, and Stage 6C `tool_policy` / `response_validation` guardrails remain intact.
- **Rate Limiting & Abuse Protection (Required Before Public Launch):**
  - Add per-IP/per-user rate limiting on `/api/auth/*`, `/api/eval/token`, `/api/agent/chat*`, and `/api/orders/*` (protecting free LLM quotas and preventing account-spam abuse!).
  - Restrict or disable public `POST /api/eval/token` in public production unless gated behind an evaluator header/secret.
- **Zero Secret Leakage:** `REMOTE_AI_API_KEY`, `JWT_SECRET`, and `DATABASE_URL` redacted from logs, SSE error events, and `GET /api/agent/status`.
- **Free-Tier Privacy Caveat:** If using Gemini AI Studio free tier, display a clear UI notice advising users not to enter real personal/medical data (free tier allows provider model-improvement review).

---

## 7. Inference Hosting Strategy (Honest ₹0/Month Path)

1. **Now (Stage 6D → Initial ₹0/mo Demo):**
   - Keep `RemoteInferenceProvider` unchanged (pure OpenAI-compatible HTTP client).
   - Point `REMOTE_AI_*` at either a **usage-limited free API** (Groq or Gemini Flash OpenAI-compatible endpoint) **or** `AI_PROVIDER=mock` when quotas hit HTTP 429 or privacy rules prohibit sending user text.
   - Surface honest `GET /api/agent/status` state in the UI (`connected` / `unavailable` / `mock`) so users always know whether real or mock inference is answering.
2. **Development & Benchmarking:**
   - Continue using Google Colab Tesla T4 with persistent Google Drive cache (`CACHE_HIT` 11/11 verified in Stage 6B) **strictly interactively** — zero tunnels, zero public URLs.
3. **Future Upgrade Path (When Budget > ₹0/mo):**
   - Deploy `Qwen/Qwen2.5-7B-Instruct` on a dedicated ≥ 24 GB cloud GPU (`vLLM`) behind TLS + Bearer auth.
   - Flip 3 environment variables (`REMOTE_AI_BASE_URL`, `REMOTE_AI_API_KEY`, `REMOTE_AI_MODEL`) — **zero agent code changes required**.

---

## 8. Deployment Prerequisites & Risks (Pre-Stage 6E Checklist)

### Concrete Code/Config Prerequisites Discovered
1. **Add `httpx>=0.27.0,<1.0.0` explicitly to `backend/requirements.txt`** (currently used by `RemoteInferenceProvider` & `TwiggyMCPClient` via transitive install only).
2. **Pin Python version** (e.g., `PYTHON_VERSION=3.12` or `Dockerfile` — Render/PaaS defaults may lag Python 3.14).
3. **Optional single-service ASGI wrapper** mounting `mcp-server` at `/mcp` inside the FastAPI app for single-instance ₹0/mo Render hosting (avoiding dual sleeping services).
4. **Rate limiting & `/api/eval/token` protection** before exposing any public URL.
5. **SSE proxy timeout & buffering check:** Verify `X-Accel-Buffering: no` works cleanly through Render's edge proxy for `POST /api/agent/chat/stream`.
6. **Frontend API base URL wiring** (Stage 6D/future UI implementation: `apps/genie-web/` is still the minimal Phase 1 shell).
7. **Free-tier LLM prompt-compatibility test** (when a specific free API key is chosen, re-run the Stage 6B 18-scenario safety suite against it before enabling for users).

### Key Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
| --- | :---: | :---: | --- |
| Render 15-min idle sleep (~1 min cold start) | High | Medium | Show friendly "Waking server..." loading state in UI; keep `/mcp` co-mounted |
| Neon 100 CU-hrs/mo exhaustion | Medium | High | Use 5-min scale-to-zero; avoid aggressive uptime pingers that burn CU-hours! |
| Free LLM quota exhaustion (HTTP 429) | High | Medium | Graceful 503/SSE error + `AI_PROVIDER=mock` fallback message; rate-limit chat |
| Free LLM privacy terms (training on prompts) | High | High | Clear UI privacy notice; strip PII/secrets; never log real addresses to LLM |
| No automated free DB backups | Medium | High | Weekly encrypted `pg_dump` + reproducible `seed_db.py` |
| Render Free Postgres 30-day wipe (if misused) | Avoided | Critical | Use Neon, NOT Render Free Postgres |

---

## 9. Estimated Operational Limitations at ₹0/Month

- **Availability / SLA:** **None** (no uptime SLA; ~1 min cold start after 15 min idle on Render; ~1–3 s wake on Neon after 5 min idle).
- **Concurrency:** Low demo scale (~1–5 concurrent users comfortably; heavy burst traffic hits Render CPU/RAM and free LLM RPM limits immediately).
- **AI Chat Volume:** Bounded strictly by free API quotas (e.g., ~50–1,000 requests/day depending on provider; `0` guaranteed SLA).
- **Self-Hosted Qwen2.5-7B 24×7:** **Not possible at ₹0/month.**
- **Database Capacity:** 1 GB max (Neon free) — plenty for catalog + small demo history (~50 MB seeded).
- **Real Payments / Delivery / WebSockets:** Not implemented (development simulator only; out of scope for free tier demo).
