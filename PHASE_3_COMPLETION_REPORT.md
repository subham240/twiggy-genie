# Twiggy Genie — Phase 3 Completion Report

> **Date:** 2026-12-22  
> **Project Location:** `D:\Personal-Software\Twiggy-Genie`  
> **Phase Status:** **Complete — Ready for Review & Approval (STOP before Phase 4)**

---

## 1. Summary of Completed Work

Phase 3 extended the existing Phase 1/2 Twiggy Genie FastAPI + PostgreSQL application with secure user authentication, dietary profiles, allergen preferences, delivery addresses, strict cross-user data isolation, and the exact evaluator token contract:

- Extended PostgreSQL schema via reversible Alembic migration **`0002_auth_profiles_addresses`** (`users`, `user_profiles`, `user_addresses`, `user_allergens` reusing Phase 2 `allergens`).
- Preserved all Phase 2 Commerce data (`120` restaurants, `3,000` dishes, `7` allergens, `3,133` links) and APIs untouched.
- Added minimal maintained security dependencies (`argon2-cffi 25.1.0`, `PyJWT 2.15.1`, `email-validator 2.4.0`) — zero paid AI/OpenAI packages or bloated auth frameworks.
- Implemented **Argon2id** password hashing, constant-shape unknown-email login timing guard, pinned **`HS256` JWT** access tokens (`JWT_SECRET` from `.env`, fails fast if missing/weak), and reusable `get_current_user` dependency (`backend/app/core/security.py`).
- Implemented Registration (`POST /api/auth/register`), Login (`POST /api/auth/login`), Current User (`GET /api/auth/me`), Profile (`GET/PUT /api/users/me/profile` supporting all 4 dietary categories: `veg`, `nonveg`, `jain`, `eggetarian`), Allergens (`GET/PUT /api/users/me/allergens`), Delivery Addresses (`GET/POST/GET-by-id/PUT/DELETE/PATCH-default` with Indian phone/PIN validation and DB-enforced single default), and the exact Evaluator contract (`POST /api/eval/token`).
- Executed **33 Pytest tests** (unit, migration, constraint, importer, Commerce API regression, auth, profile, allergen, address, evaluator contract, cross-user isolation, SQLi, prompt-injection isolation) on isolated **`twiggy_genie_test`** PostgreSQL 16.15 — **all 33 passed**.
- Verified all 14 live OpenAPI paths, `/docs` (`200`), unauthenticated `/api/auth/me` (`401`), Phase 2 `/api/restaurants/R001` (`200`), and `0` secrets outside `.env`.

**Strict Phase Boundary Honored:** No shopping carts, order placement, confirmation tokens, MCP server, AI agent, AI provider integration, payment gateway, or full frontend auth screens were implemented.

---

## 2. Authentication Architecture

- **Password Hashing (`backend/app/core/security.py`):** Argon2id via `argon2-cffi` (`PasswordHasher()`). Plaintext passwords are never stored, returned, logged, or echoed in validation errors.
- **JWT Tokens (`PyJWT`):** Signed with `HS256` using `JWT_SECRET` (generated strong 64-char random value stored exclusively in local gitignored `.env`). Required claims: `sub` (UUID), `iat`, `exp`, `typ="access"`, `jti`.
- **Failure Handling:**
  - Missing/short `JWT_SECRET` (`< 16` chars) → explicit HTTP `503` (zero hardcoded fallback).
  - Unknown email and wrong password return identical `401` message (`"Invalid email or password."`) and perform dummy Argon2id check.
  - Missing/malformed/expired/wrong-type tokens → `401`.
  - Inactive users (`is_active = false`) → `403`.
- **Reusable Authorization:** `get_current_user` fetches the live `User` row from PostgreSQL; all `/api/users/me/*` operations scope DB queries strictly to `current_user.id`.

---

## 3. Database Schema Changes (`0002_auth_profiles_addresses`)

| Table | PK | Key Columns & Constraints |
|---|---|---|
| `users` | `UUID id` | `email` UNIQUE (lowercase normalized); `password_hash` (Argon2id); `full_name`; nullable `phone_number`; `is_active` (default `true`); `is_eval_account` (default `false`, indexed); UTC `created_at`/`updated_at` |
| `user_profiles` | `UUID id` | `user_id` UNIQUE FK → `users.id (CASCADE)`; `dietary_preference IN ('veg','nonveg','jain','eggetarian')` (default `'veg'`); `default_budget_inr` (`NULL` or `1..1000000`); nullable `city` (supports non-catalog cities like `"Brahmapur"`); UTC timestamps |
| `user_addresses` | `UUID id` | `user_id` FK → `users.id (CASCADE)`; Indian `phone_number` & `postal_code`; optional `latitude`/`longitude` range checks; partial unique index `uq_user_addresses_one_default ON (user_id) WHERE is_default = true`; composite `(user_id, city)`; UTC timestamps |
| `user_allergens` | Composite `(user_id, allergen_id)` | FK `user_id → users.id (CASCADE)`; FK `allergen_id → allergens.id (RESTRICT)` reusing Phase 2 `allergens`; reverse index `(allergen_id, user_id)`; UTC `created_at` |

### Migration Verification
- **Dev DB (`twiggy_genie`):** Upgraded forward cleanly from `0001_initial_commerce_schema` → **`0002_auth_profiles_addresses (head)`** (no downgrade/reset run on dev DB).
  - Verified Phase 2 rows preserved: `restaurants => 120`, `dishes => 3000`, `allergens => 7`, `dish_allergens => 3133`.
  - New Phase 3 tables start clean: `users => 0`, `user_profiles => 0`, `user_addresses => 0`, `user_allergens => 0`.
- **Test DB (`twiggy_genie_test`):** Full `downgrade base` → assert tables absent → `upgrade head` → assert all 8 tables present verified in `test_migration_downgrade_and_upgrade_cycle`.

---

## 4. API Endpoints Implemented

All 14 OpenAPI paths verified live at `/openapi.json` and `/docs`:

| Method | Path | Auth | Behavior |
|---|---|---|---|
| `GET` | `/health` | Public | DB-independent health check *(Phase 1)* |
| `GET` | `/api/restaurants` | Public | Paginated restaurant discovery *(Phase 2)* |
| `GET` | `/api/restaurants/{restaurant_id}` | Public | Restaurant detail + untrusted description notice *(Phase 2)* |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | Public | Paginated menu + optional Haversine ETA *(Phase 2)* |
| `GET` | `/api/dishes` | Public | Conservative SQL dish filtering *(Phase 2)* |
| `POST` | `/api/auth/register` | Public | Atomic account + default `veg` profile creation (`201` / `409` / `422`) |
| `POST` | `/api/auth/login` | Public | Argon2id verification, returns `{ access_token, token_type: "bearer", expires_in }` |
| `GET` | `/api/auth/me` | Bearer JWT | Returns public account summary (no hash or eval flags) |
| `GET` | `/api/users/me/profile` | Bearer JWT | Retrieves dietary preference, default budget, and city |
| `PUT` | `/api/users/me/profile` | Bearer JWT | Updates dietary preference (`veg\|nonveg\|jain\|eggetarian`), budget (`1..1000000`), city |
| `GET` | `/api/users/me/allergens` | Bearer JWT | Returns normalized allergen codes + display details |
| `PUT` | `/api/users/me/allergens` | Bearer JWT | Replaces user allergens transactionally; rejects unknown codes (`422`) |
| `GET` | `/api/users/me/addresses` | Bearer JWT | Lists owned addresses (default first) |
| `POST` | `/api/users/me/addresses` | Bearer JWT | Creates address (auto-default if first; Indian phone/PIN validated) |
| `GET` | `/api/users/me/addresses/{address_id}` | Bearer JWT | Fetches owned address (`404` for missing or cross-user) |
| `PUT` | `/api/users/me/addresses/{address_id}` | Bearer JWT | Updates owned address |
| `DELETE` | `/api/users/me/addresses/{address_id}` | Bearer JWT | Deletes owned address; safely promotes remaining address if default |
| `PATCH` | `/api/users/me/addresses/{address_id}/default` | Bearer JWT | Switches default address transactionally |
| `POST` | `/api/eval/token` | Public | Exact evaluator contract: `{ diet, allergens, city, budget }` → `{ token }` |

---

## 5. Evaluator Contract Verification (`POST /api/eval/token`)

Verified in `test_eval_token_exact_contract_and_isolation`:
- Request: `{ "diet": "eggetarian", "allergens": ["peanut", "dairy"], "city": "Brahmapur", "budget": 500 }`
- Response: HTTP `200`, exact key set `{"token"}` containing a valid signed JWT.
- Verified returned bearer token authenticates against `/api/auth/me`, `/api/users/me/profile` (`eggetarian`, `"Brahmapur"`, `500`), and `/api/users/me/allergens` (`["dairy", "peanut"]`).
- Verified sequential calls produce distinct isolated users (`is_eval_account = true`), never overwriting existing accounts.
- Verified unknown allergen codes return `422`.

---

## 6. Automated & Security Test Results

Command: `.\.venv\Scripts\python.exe -m pytest -v` (isolated `twiggy_genie_test` PostgreSQL 16.15):

- **Result:** **`33 passed, 5 warnings in 240.55s (0:04:00)`** (exit code `0`)
  - **Phase 3 Auth / Profiles / Allergens / Addresses / Eval (`test_auth_profiles_addresses.py`):** `7 passed`
  - **Phase 3 Cross-User Isolation (`test_auth_isolation.py`):** `2 passed` (Alice blocked with `404` on Bob's address GET/PUT/DELETE/PATCH-default; profile & allergens isolated; unauthenticated access blocked with `401` on all 11 private routes)
  - **Phase 2 Regression — Commerce API (`test_commerce_api.py`):** `6 passed`
  - **Phase 2 Regression — DB & Migrations (`test_database_and_migrations.py`):** `5 passed`
  - **Phase 2 Regression — Dataset Import (`test_dataset_import.py`):** `3 passed`
  - **Phase 2 Regression — API Security (`test_security_api.py`):** `3 passed`
  - **Unit Tests (`test_eta_and_normalization.py`, `test_health.py`):** `7 passed`

Live HTTP smoke check (`uvicorn` on port `8013`):
- `GET /health` → `200 OK` *(reported `"version":"0.2.0"` because local `.env` retained `APP_VERSION=0.2.0` from Phase 2; `config.py` default is `0.3.0`)*
- `GET /api/restaurants/R001` → `200 OK` (`id=R001`)
- `GET /api/auth/me` (no token) → `401 Unauthorized`
- `GET /docs` → `200 OK`
- `GET /openapi.json` → `200 OK` (all 14 routes confirmed)
- Secret scan outside `.env` → **`0` matches**

---

## 7. Dependencies Added

- `argon2-cffi==25.1.0` (`argon2-cffi-bindings`, `cffi`, `pycparser`)
- `PyJWT==2.15.1`
- `email-validator==2.4.0` (`dnspython`)

Updated `.env.example` with `JWT_SECRET=` and `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60`.

---

## 8. Documentation Created / Updated

- Created: `docs/03-backend/AUTHENTICATION_SPECIFICATION.md`
- Created: `docs/03-backend/USER_PROFILE_SPECIFICATION.md`
- Created: `docs/03-backend/USER_ADDRESS_SPECIFICATION.md`
- Created: `docs/05-ai-security/PRIVACY_AND_DATA_HANDLING.md`
- Updated: `docs/03-backend/DATABASE_DESIGN.md`
- Updated: `docs/03-backend/API_SPECIFICATION.md`
- Updated: `ARCHITECTURE.md`
- Created: `PHASE_3_COMPLETION_REPORT.md`

---

## 9. Known Limitations & Notes

- Local `.env` still specifies `APP_VERSION=0.2.0` (from Phase 2), overriding the `0.3.0` default in `config.py`. Update `.env` if you want `/health` to display `0.3.0`.
- No refresh tokens, server-side JWT blocklist/revocation, MFA, password reset flow, or rate-limiting middleware yet (document before public deployment).
- `/api/eval/token` creates persistent `is_eval_account = true` rows; add periodic cleanup & network/rate restrictions in public deployments.
- Docker is not installed on this workstation; local PostgreSQL 16.15 runs via `scripts/manage_local_pg.py serve`.
- Non-blocking warnings during Pytest (`StarletteDeprecationWarning` for `httpx`/`httpx2` and Alembic `path_separator` programmatic `Config` warning).

---

## 10. Commands to Run Locally

### Terminal 1 — Local PostgreSQL 16
```powershell
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe scripts\manage_local_pg.py serve
```

### Terminal 2 — Migrations, Tests & API Server
```powershell
cd D:\Personal-Software\Twiggy-Genie\backend

# Apply migrations (0002_auth_profiles_addresses)
.\.venv\Scripts\alembic.exe upgrade head

# Run full Pytest suite (33 tests on isolated twiggy_genie_test)
.\.venv\Scripts\python.exe -m pytest -v

# Start FastAPI server (Swagger UI at http://127.0.0.1:8000/docs)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

---

## 11. Phase 4 Prerequisites (Cart & Orders)

1. Confirm cart invariants (`single-restaurant cart` replace prompt vs multi-restaurant) and server-side delivery fee / tax calculation rules.
2. Confirm order confirmation protocol (single-use `confirmation_token` bound to cart hash, address, and grand total + mandatory secondary confirmation above `₹2,000`).
3. Confirm dietary enforcement behavior at cart-add time (strict refusal with `ALLERGEN_CONFLICT` / `DIET_CONFLICT` vs warning).
4. Reuse `get_current_user` dependency, `user_profiles`, `user_allergens`, `user_addresses`, `restaurants.is_open`, and `EtaService` directly.

---

**STOP:** Phase 3 is complete and verified. Waiting for your explicit approval before starting Phase 4.
