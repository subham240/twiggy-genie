# Twiggy Genie — Google Gemini Cloud AI Deployment Guide

> **Production Provider:** Google Gemini API via OpenAI-compatible interface (`https://generativelanguage.googleapis.com/v1beta/openai`, default model `gemini-3.5-flash-lite`).  
> **Zero local dependencies:** Production never requires Ollama, local model weights, Google Colab, or your laptop being switched on.

---

## 1. Provider Modes (`AI_PROVIDER`)

| Mode | Purpose | Required Env Vars | Silent Fallback? |
| --- | --- | --- | --- |
| `remote` *(default)* | Google Gemini cloud inference (or any OpenAI-compatible endpoint) | `REMOTE_AI_API_KEY` *(or `GEMINI_API_KEY`)* | **No** — returns visible HTTP `429`/`503`/`504` or SSE `error` |
| `mock` | Deterministic offline automated tests & UI demos without internet | None | N/A |
| `local` | Optional local Ollama experimentation only | `LOCAL_AI_BASE_URL`, `LOCAL_AI_MODEL` | **No** |

---

## 2. Architecture (Works with Laptop Switched Off)

```text
Browser (Desktop / Mobile)
   │
   ├─► Cloudflare Pages (apps/genie-web/ static build)
   │     Public env only: VITE_API_BASE_URL
   │
   └─► Render Web Service (FastAPI /api/* + Agent /api/agent/* + co-mounted /mcp)
         Encrypted server env: DATABASE_URL, JWT_SECRET, REMOTE_AI_API_KEY (or GEMINI_API_KEY)
         │
         ├─► Neon Serverless PostgreSQL (sslmode=require)
         │
         └─► Google Gemini OpenAI-compatible API
               https://generativelanguage.googleapis.com/v1beta/openai
               Model: gemini-3.5-flash-lite
```

---

## 3. Environment Secrets Checklist

### Backend (Render / Cloud Secret Manager — NEVER commit to Git!)
```env
APP_ENV=production
APP_VERSION=0.3.0
DATABASE_URL=postgresql+psycopg://<user>:<password>@<neon-host>/<db>?sslmode=require
JWT_SECRET=<cryptographically-random-64+-char-secret>
CORS_ORIGINS=https://<your-pages-domain>.pages.dev
MCP_ALLOWED_ORIGINS=https://<your-pages-domain>.pages.dev

AI_PROVIDER=remote
AI_ENVIRONMENT=production
REMOTE_AI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
REMOTE_AI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=<your-google-ai-studio-key>
REMOTE_AI_TIMEOUT=60
REMOTE_AI_TEMPERATURE=0.0
AI_MAX_RETRIES=2
AI_MAX_TOOL_ROUNDS=4
AI_MAX_OUTPUT_TOKENS=512
```

### Frontend (Cloudflare Pages Build Environment)
```env
VITE_API_BASE_URL=https://<your-render-service>.onrender.com
```
> **Security Rule:** NEVER place `GEMINI_API_KEY`, `REMOTE_AI_API_KEY`, `JWT_SECRET`, or `DATABASE_URL` in Cloudflare Pages / Vite env vars.

---

## 4. Database Setup & Seeding (One-Time, Non-Destructive)

```bash
cd backend
alembic upgrade head
python -m app.services.dataset_importer --data-dir ../data/raw/twiggy_genie_v1
```
Verifies `120` restaurants, `3,000` dishes, `7` canonical allergens, and all `0001`–`0004` schema tables without destructive resets.

---

## 5. Deployment Steps

1. **Create a Neon Free PostgreSQL database** and copy its TLS connection string (`sslmode=require`).
2. **Run migrations & seed** (Section 4) once using that `DATABASE_URL`.
3. **Create a Google AI Studio API key** and save it as `GEMINI_API_KEY` (or `REMOTE_AI_API_KEY`) in your backend cloud secret store.
4. **Deploy the backend** (Render Free Web Service, root or `backend/`, start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Add all backend secrets from Section 3.
5. **Deploy the frontend** (Cloudflare Pages, root: `apps/genie-web`, build command: `npm run build`, output directory: `dist`, env: `VITE_API_BASE_URL`).
6. **Note on `/api/eval/token`:** Gate or disable `/api/eval/token` before opening a public deployment to untrusted internet traffic.

---

## 6. Post-Deployment Verification (With Laptop Switched Off)

1. `GET https://<backend>/health` → HTTP `200`, `status: "ok"`.
2. `GET https://<backend>/api/agent/status` → `"provider": "remote"`, `"model": "gemini-3.5-flash-lite"`, `"available": true`, zero API key leakage.
3. Open `https://<frontend>` from a **phone on cellular data** (with laptop turned off):
   - Browse restaurants and menus.
   - Sign in, ask Genie: *"Find vegetarian restaurants in Bengaluru under ₹300"*.
   - Confirm MCP tool execution trace, cart add, preview, and safety checks (dietary, allergen, `> ₹2,000` explicit confirmation) all work end-to-end.
4. **Observability:** Monitor Render logs for `twiggy.ai` events (`ai_request_ok`, `ai_stream_ok`, `ai_request_error`, `latency_ms`, `total_tokens`). Logs intentionally omit API keys, prompts, addresses, and PII.

---

## 7. Reliability & Security Summary

- **No silent mock fallback:** Invalid keys (`401`/`403`), missing keys, rate limits (`429`), timeouts, and downtime surface visibly as HTTP `429`/`503`/`504` or SSE `error` frames.
- **Controlled retries:** Exponential backoff on transient `429`/`5xx`/network/timeout errors (honoring `Retry-After` up to 4s cap). Never retries `401`/`403`/`400`, and never retries streams after content chunks have already been yielded.
- **Gemini model ID compatibility:** `health_check()` strips Gemini's leading `models/` prefix so `models/gemini-3.5-flash-lite` matches `gemini-3.5-flash-lite`.
- **Food-ordering safety:** Prices, availability, restaurant open status, allergen filtering, order totals, and confirmation tokens remain 100% enforced by PostgreSQL and backend services.
- **Privacy caveat (Google AI Studio Free Tier):** Do not send real sensitive customer PII through free-tier Gemini API keys; review Google's current data-usage terms before serving real public users.
