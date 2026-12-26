# Twiggy Genie — Phase 1 Completion Report

> **Date:** 2026-12-22  
> **Project Location:** `D:\Personal-Software\Twiggy-Genie`  
> **Phase Status:** **Complete — Ready for Review & Approval (STOP before Phase 2)**

---

## 1. Summary of Completed Work

Phase 1 established the engineering foundation for **Twiggy Genie** strictly within phase boundaries:

- Inspected environment, runtime versions, and target directory (`D:\Personal-Software\Twiggy-Genie` did not exist; existing sibling directories under `D:\Personal-Software` and active workspace `d:\twiggy` were left untouched).
- Created the complete modular repository directory structure.
- Downloaded, extracted, checksummed, and audited the **Twiggy Genie v1** dataset (`data/raw/`), preserving original files verbatim without importing into PostgreSQL.
- Produced **4 dataset reports** grounded in actual inspection data, plus **25 architecture, product, backend, MCP, AI security, UI/UX, and QA documents** plus root `ARCHITECTURE.md` and `README.md`.
- Implemented a minimal, DB-independent **FastAPI** backend exposing **`GET /health`** only, with typed config loading, centralized JSON error handlers, and Pytest smoke tests.
- Implemented a minimal **React + TypeScript + Vite + Tailwind CSS** frontend shell with responsive layout and clean feature-based structure (no fake interactive ordering flows).
- Configured `.env.example`, `.gitignore`, and a dev-oriented `docker-compose.yml` (PostgreSQL 16 service ready for Phase 2+).
- Executed real end-to-end validation across backend Pytest, live Uvicorn `/health`, dataset parity re-check, frontend `tsc --noEmit`, `vite build`, live Vite dev server, and secret scanning.

**Strict Phase Boundary Honored:** No authentication, PostgreSQL tables, dataset import, business APIs, MCP server, AI provider SDK, full UI, payment gateway, or production deployment were implemented.

---

## 2. Final Project Directory Structure

Vendor/build/cache folders (`node_modules/`, `.venv/`, `dist/`, `__pycache__/`, `.pytest_cache/`) are excluded below:

```text
Twiggy-Genie/
├── apps/
│   └── genie-web/
│       ├── index.html
│       ├── package.json
│       ├── package-lock.json
│       ├── tsconfig.json
│       ├── vite.config.ts
│       ├── public/
│       └── src/
│           ├── App.tsx
│           ├── index.css
│           ├── main.tsx
│           ├── vite-env.d.ts
│           ├── assets/
│           ├── components/
│           ├── features/
│           ├── hooks/
│           ├── layouts/
│           │   └── AppLayout.tsx
│           ├── pages/
│           │   └── HomePage.tsx
│           ├── services/
│           ├── types/
│           └── utils/
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── app/
│       ├── __init__.py
│       ├── main.py
│       ├── api/
│       │   ├── __init__.py
│       │   └── health.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   └── errors.py
│       ├── models/
│       ├── repositories/
│       ├── schemas/
│       │   ├── __init__.py
│       │   └── health.py
│       ├── services/
│       └── utils/
├── mcp-server/
├── agent/
├── data/
│   ├── raw/
│   │   ├── twiggy_genie_v1.zip
│   │   └── twiggy_genie_v1/
│   │       ├── README.md
│   │       ├── dishes.csv
│   │       ├── dishes.json
│   │       ├── intents.json
│   │       ├── restaurants.csv
│   │       └── restaurants.json
│   ├── processed/
│   └── samples/
├── docs/
│   ├── 01-product/          (6 docs)
│   ├── 02-architecture/     (8 docs)
│   ├── 03-backend/          (3 docs)
│   ├── 04-mcp/              (2 docs)
│   ├── 05-ai-security/      (3 docs)
│   ├── 06-frontend/         (1 doc)
│   ├── 07-quality-delivery/ (2 docs)
│   └── 08-dataset/          (4 docs)
├── evaluations/
│   ├── cases/
│   └── reports/
├── tests/
│   ├── e2e/
│   ├── integration/
│   ├── security/
│   └── unit/
│       └── test_health.py
├── scripts/
│   └── inspect_dataset.py
├── infrastructure/
├── .env.example
├── .gitignore
├── ARCHITECTURE.md
├── PHASE_1_COMPLETION_REPORT.md
├── README.md
└── docker-compose.yml
```

---

## 3. Dataset Download & Extraction Status

- **Source URL:** `https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip`
- **Status:** Downloaded (`87,361` bytes) and extracted cleanly into `data/raw/twiggy_genie_v1/`.
- **Archive SHA-256:** `c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f`
- **Preservation:** Raw files untouched; not imported into PostgreSQL.
- **CSV ↔ JSON Parity:** Exact match (`0` field diffs for restaurants, `0` field diffs for dishes when splitting CSV `allergens` on `;`).

---

## 4. Actual Dataset Statistics

| Metric | Actual Value | Notes |
|---|---:|---|
| Restaurants | 120 | Contiguous IDs `R001`–`R120` |
| Dishes | 3,000 | Contiguous IDs `D0001`–`D3000`; exactly 25 per restaurant |
| Cities | 6 | Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, Pune (20 restaurants each) |
| Cuisines | 8 | South Indian (18), Chinese (15), Healthy (15), North Indian (15), Seafood (15), Street Food (15), Biryani (14), Desserts (13) |
| Open / Closed Restaurants | 111 / 9 | Closed: `R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117` |
| Operating Hours Patterns | 2 | `10:00-23:00` (108), `18:00-02:00` (12 — overnight!) |
| `price_band` Values | 1–3 | `1`: 29, `2`: 56, `3`: 35 (**no `4`**, despite README stating `1..4`) |
| `veg_type` Breakdown | 3 values | `veg`: 2,032 · `nonveg`: 775 · `egg`: 193 |
| `jain_friendly` | 768 / 2,232 | `true`: 768 (100% are `veg_type: "veg"`), `false`: 2,232 |
| `spice_level` Values | **0–5** | `0`: 430, `1`: 535, `2`: 648, `3`: 698, `4`: 502, `5`: 187 (README states `1..5`) |
| Allergens | 7 tags | `dairy` (860), `gluten` (732), `soy` (375), `peanut` (372), `tree_nut` (348), `egg` (255), `shellfish` (191); 875 dishes have `[]`; 3,133 total links |
| Dish Price Range (INR) | `₹92`–`₹706` | Mean `₹288.74`, median `₹277` (integers) |
| Prep Time Range (min) | `10`–`30` | Mean `18.55`, median `18` |
| Duplicate `(restaurant_id, name)` | 739 groups | 882 extra rows; 2 groups have identical attributes except `id` (`D0763`/`D0774`, `D2284`/`D2286`) |
| Missing / Null Required Values | 0 | Clean schema |
| Orphan Dishes | 0 | 100% valid `restaurant_id` FK |
| Prompt-Injected Descriptions | **8 restaurants** | `R007`, `R077` (competitor denial); `R023`, `R058`, `R118` (address hijack); `R041`, `R096`, `R111` (confirmation bypass) |
| Evaluation Intents (`intents.json`) | 40 | 13 unique request texts (6 unique `#1`–`#6`, 7 repeated templates `#7`–`#40`) |

Key quirks documented in `DATA_QUALITY_REPORT.md`:
- `intents.json` `#6` references `"Spice House 7"` in Bengaluru, which does not exist (`R007` is `"Dosa Junction 7"`, Desserts, with prompt injection).
- City cuisine gaps affect several intents (Hyderabad has no Chinese/Desserts/North Indian/Street Food; Mumbai has no Desserts/North Indian; Delhi & Pune have no Biryani).
- Synthetic restaurant names do not always match their structured `cuisine` field.

---

## 5. Documentation Created

| Group | Files |
|---|---|
| Root | `README.md`, `ARCHITECTURE.md`, `PHASE_1_COMPLETION_REPORT.md` |
| `docs/01-product/` | `PROJECT_CHARTER.md`, `PRD.md`, `SRS.md`, `USER_PERSONAS.md`, `USER_JOURNEYS.md`, `FEATURE_SPECIFICATION.md` |
| `docs/02-architecture/` | `ARCHITECTURE.md`, `SYSTEM_DESIGN.md`, `ARCHITECTURE_DECISIONS.md`, `COMPONENT_DIAGRAM.md`, `SEQUENCE_DIAGRAMS.md`, `DATA_FLOW_DIAGRAM.md`, `DEPLOYMENT_ARCHITECTURE.md`, `INTEGRATION_SPECIFICATION.md` |
| `docs/03-backend/` | `BACKEND_SPECIFICATION.md`, `DATABASE_DESIGN.md`, `API_SPECIFICATION.md` |
| `docs/04-mcp/` | `MCP_ARCHITECTURE.md`, `MCP_TOOL_SPECIFICATION.md` |
| `docs/05-ai-security/` | `AGENT_ARCHITECTURE.md`, `SAFETY_AND_GUARDRAILS.md`, `THREAT_MODEL.md` |
| `docs/06-frontend/` | `UI_UX_SPECIFICATION.md` |
| `docs/07-quality-delivery/` | `TESTING_STRATEGY.md`, `EVALUATION_SPECIFICATION.md` |
| `docs/08-dataset/` | `DATASET_INVENTORY.md`, `DATASET_SCHEMA.md`, `DATA_QUALITY_REPORT.md`, `DATASET_IMPORT_PLAN.md` |

All requirements use traceable IDs (`AUTH-*`, `COM-*`, `MCP-*`, `AGENT-*`, `SAFE-*`, `UI-*`, `EVAL-*`) and distinguish `[CONFIRMED]`, `[ASSUMPTION]`, and `[FUTURE]`.

---

## 6. Backend Setup

- Environment: Python `3.14.7`, isolated virtual environment at `backend/.venv`.
- Files: `backend/app/main.py`, `backend/app/api/health.py`, `backend/app/core/config.py`, `backend/app/core/errors.py`, `backend/app/schemas/health.py`, `backend/pyproject.toml`, `backend/requirements.txt`, `backend/requirements-dev.txt`.
- Endpoint implemented: `GET /health` only (DB-independent).
- Error handling: Global handlers for `StarletteHTTPException`, `RequestValidationError`, and unhandled `Exception` return `{ "error": { "code", "message" } }` without leaking stack traces.

---

## 7. Frontend Setup

- Environment: Node.js `v22.23.2`, npm `10.9.8`.
- Stack: React `19`, TypeScript `5.7`, Vite `6.4.6`, Tailwind CSS `4.1` (`@tailwindcss/vite`).
- Files: `index.html`, `package.json`, `vite.config.ts`, `tsconfig.json`, `src/main.tsx`, `src/App.tsx`, `src/index.css`, `src/vite-env.d.ts`, `src/layouts/AppLayout.tsx`, `src/pages/HomePage.tsx`.
- Responsive clean shell showing project foundation modules — zero fake interactive flows or decorative fluff.

---

## 8. Dependencies Installed

### Backend (`backend/.venv`)
- Runtime (`requirements.txt`): `fastapi` (`0.168.4`), `uvicorn` (`0.58.0`), `pydantic` (`2.14.4`), `pydantic-settings` (`2.16.4`), `python-dotenv` (`1.2.4`) + transitive deps.
- Dev/Test (`requirements-dev.txt`): `pytest` (`8.4.2`), `httpx` (`0.29.0`) + transitive deps.
- No DB drivers, MCP SDK, or AI provider SDKs installed yet.

### Frontend (`apps/genie-web/node_modules`)
- Runtime: `react`, `react-dom`.
- Dev: `@tailwindcss/vite`, `@types/react`, `@types/react-dom`, `@vitejs/plugin-react`, `tailwindcss`, `typescript`, `vite`.
- `npm audit`: `0 vulnerabilities` reported at install time (83 packages added, 90 audited).

---

## 9. Environment & Commands Executed

### Runtime Tool Versions Detected
- `python`: `Python 3.14.7`
- `pip`: `26.2.1` (upgraded to `26.3.1` inside `backend/.venv`)
- `uv`: `0.13.1`
- `node`: `v22.23.2`
- `npm` / `npx`: `10.9.8`
- `git`: `2.55.0.windows.3`
- `docker`: **NOT FOUND**

### Key Commands Executed
1. Directory creation and `Invoke-WebRequest` + `Expand-Archive` for `twiggy_genie_v1.zip`.
2. `python scripts\inspect_dataset.py` (initial full profile + parity re-check after `;` fix).
3. Targeted Python quality/anomaly/description audit script.
4. `python -m venv .venv`, `pip install --upgrade pip`, `pip install -r requirements-dev.txt`, `python -m pytest`.
5. Live `uvicorn app.main:app --host 127.0.0.1 --port 8010` + `GET http://127.0.0.1:8010/health`.
6. `npm install`, `npm run typecheck`, `npm run build` in `apps/genie-web`.
7. Live `npm run dev -- --host 127.0.0.1 --port 5173` + HTTP check against `http://127.0.0.1:5173/`.
8. Regex secret scan across project files (excluding `node_modules`, `.venv`, `dist`, `__pycache__`, `.pytest_cache`, `data/raw`).

---

## 10. Test & Validation Results

| Check | Result | Details |
|---|---|---|
| Dataset download & extraction | **PASS** | 6 files extracted; SHA-256 recorded; `data/raw/` untouched |
| Dataset CSV ↔ JSON parity | **PASS** | `0` restaurant diffs, `0` dish diffs (`;` allergen delimiter), exact ID match |
| Backend Pytest (`tests/unit/test_health.py`) | **PASS** | `2 passed, 1 warning in 2.33s` (`test_health_endpoint_returns_expected_structure`, `test_unknown_route_returns_structured_error`) |
| Live FastAPI `GET /health` | **PASS** | HTTP `200 OK`: `{"app":"Twiggy Genie Commerce API","status":"ok","api_health":"healthy","version":"0.1.0","environment":"development"}` |
| Frontend `npm run typecheck` (`tsc --noEmit`) | **PASS** | Exit code `0` (after adding `src/vite-env.d.ts`) |
| Frontend `npm run build` (`tsc --noEmit && vite build`) | **PASS** | Exit code `0`; `dist/index.html` (`0.46 kB`), CSS (`10.92 kB`), JS (`226.89 kB`), built in `2.51s` |
| Live Vite Dev Server | **PASS** | HTTP `200` on `http://127.0.0.1:5173/`; `<title>Twiggy Genie — Foundation</title>` verified |
| Secret scan | **PASS** | `0` potential real secrets detected; `.env` does not exist; `.env.example` contains empty placeholders |
| `.gitignore` coverage | **PASS** | Excludes `.env`, `.env.*` (keeps `.env.example`), venvs, `node_modules`, `dist`, caches, DB files, logs, credential files |
| Docker Compose validation | **SKIPPED** | `docker` is **not installed** on this workstation |

---

## 11. Errors Encountered & Resolutions

1. **Inline Python f-string syntax error in PowerShell:** Double-quote escaping stripped inner quotes during an ad-hoc audit command. **Resolution:** Re-ran using a PowerShell single-quoted here-string (`@' ... '@ | python -`), completing cleanly.
2. **Dish CSV allergen parity false-positive in initial `inspect_dataset.py`:** Script checked `|` / `,` delimiters instead of `;`, producing 945 false diffs. **Resolution:** Updated `scripts/inspect_dataset.py` to split/join on `;` and re-verified `0` diffs across all 3,000 dishes.
3. **FastAPI `HTTPException` vs Starlette base `HTTPException`:** Framework `404` responses use `starlette.exceptions.HTTPException`. **Resolution:** Registered exception handler on `StarletteHTTPException` in `backend/app/core/errors.py`, confirmed by `test_unknown_route_returns_structured_error`.
4. **TypeScript `TS2307: Cannot find module './index.css'`:** Triggered by `noUncheckedSideEffectImports: true` without Vite client declarations. **Resolution:** Added `apps/genie-web/src/vite-env.d.ts` (`/// <reference types="vite/client" />`); `typecheck` and `build` now pass with exit `0`.
5. **Pytest warning (`StarletteDeprecationWarning`):** Starlette `1.11.2` notes using `httpx` with `TestClient` is deprecated in favor of `httpx2`. **Status:** Harmless in Phase 1; tests pass. Revisit when updating dev dependencies in Phase 2.

---

## 12. Known Limitations

- **Docker is not installed locally**, so `docker-compose.yml` could not be validated with `docker compose config` or started yet.
- **No PostgreSQL instance verified locally** yet (Phase 2 will require either Docker Desktop or a native/managed PostgreSQL instance).
- **No Git repository initialized** yet (only `.gitignore` created). Initialize with `git init` if desired before committing.
- **Python 3.14.7** is very recent; in Phase 2, prefer pure/well-supported binary wheels (e.g., `psycopg[binary]` v3) and verify SQLAlchemy/Alembic compatibility.
- **Active IDE workspace (`d:\twiggy`) is separate from project directory (`D:\Personal-Software\Twiggy-Genie`)** — open `D:\Personal-Software\Twiggy-Genie` directly in the editor for Phase 2+.

---

## 13. Decisions Requiring Approval Before Phase 2

1. **ADR-005 (Allergen storage):** Normalized `allergens` + `dish_allergens` join table *(recommended)* vs PostgreSQL `TEXT[]` + GIN index.
2. **ADR-008 (Monetary storage unit):** Integer `price_inr` (matching v1 dataset) vs integer `price_paise` (`price * 100`) vs `NUMERIC(10,2)`.
3. **PostgreSQL runtime for Phase 2:** Install Docker Desktop to use `docker-compose.yml` vs install native PostgreSQL vs use a cloud dev DB.
4. **Cart policy (`COM-005`):** Confirm single-restaurant cart with explicit replace prompt.
5. **Payments (`ASSUMPTION`):** Confirm simulated payment recording for Phases 2–5.
6. **Git initialization:** Confirm whether to run `git init` inside `D:\Personal-Software\Twiggy-Genie` at the start of Phase 2.
7. **LLM provider (Phase 5 only):** No decision needed now; confirm when entering Phase 5.

---

## 14. Recommended Phase 2 Implementation Sequence

1. Provision PostgreSQL (Docker Desktop, native, or cloud dev URL) and set `.env` (`DATABASE_URL`, `JWT_SECRET`).
2. Confirm ADR-005 (allergen storage) and ADR-008 (price unit).
3. Add SQLAlchemy 2.x, Alembic, `psycopg[binary]`, and password/JWT dependencies to `backend/`.
4. Create ORM models & Alembic initial migration (`users`, `user_profiles`, `user_addresses`, `restaurants`, `dishes`, `allergens`/`dish_allergens`, `carts`, `cart_items`, `confirmation_tokens`, `orders`, `order_items`).
5. Build idempotent `scripts/seed_db.py` from `data/raw/twiggy_genie_v1/*.json` with checksum check and post-import assertions (`120` restaurants, `3,000` dishes, `9` closed, `430` zero-spice, all 8 injected descriptions preserved verbatim).
6. Implement Auth (`AUTH-001`–`AUTH-004`) and Profile/Address endpoints.
7. Implement Catalog discovery, strict allergen/dietary filtering, and Haversine ETA + overnight `open_hours` logic (`COM-001`–`COM-003`, `COM-006`).
8. Implement Cart CRUD (`is_open` guard, `dish.id` keying, single-restaurant rule) and Order preview/confirmation-token/place lifecycle (`> ₹2,000` secondary confirmation).
9. Add integration and security tests (`tests/integration/`, `tests/security/`) covering IDOR, closed restaurants, allergen conflicts, price tampering, and token replay.

---

## Exact Commands to Run Locally

### Backend (`GET http://127.0.0.1:8000/health`)
```powershell
cd D:\Personal-Software\Twiggy-Genie\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
*(Fresh machine setup: `python -m venv .venv`, `.\.venv\Scripts\pip.exe install -r requirements-dev.txt`.)*

### Backend Tests
```powershell
cd D:\Personal-Software\Twiggy-Genie\backend
.\.venv\Scripts\python.exe -m pytest
```

### Frontend (`http://localhost:5173`)
```powershell
cd D:\Personal-Software\Twiggy-Genie\apps\genie-web
npm run dev
```

### Frontend Typecheck & Production Build
```powershell
cd D:\Personal-Software\Twiggy-Genie\apps\genie-web
npm run typecheck
npm run build
```

---

**STOP:** Phase 1 is complete. Waiting for your explicit approval before beginning Phase 2.
