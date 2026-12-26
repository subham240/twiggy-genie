# Twiggy Genie — Phase 2 Completion Report

> **Date:** 2026-12-22  
> **Project Location:** `D:\Personal-Software\Twiggy-Genie`  
> **Phase Status:** **Complete — Ready for Review & Approval (STOP before Phase 3)**

---

## 1. Summary of Completed Work

Phase 2 implemented the PostgreSQL database architecture, Alembic migrations, reusable idempotent dataset importer, ETA foundation service, and read-only Restaurant/Menu/Dish Commerce APIs inside the existing Phase 1 project:

- Provisioned a **real local PostgreSQL 16.15 server** (no SQLite, no in-memory substitutes, zero admin required) via `pixeltable-pgserver==0.7.2` managed by `scripts/manage_local_pg.py`, persisting data in gitignored `postgres_data/`.
- Confirmed **ADR-005** (normalized `allergens` + `dish_allergens` join tables) and **ADR-008** (integer `price_inr`).
- Implemented SQLAlchemy 2.x models with hidden internal surrogate PKs (`BIGINT`) and public source identifiers (`restaurant_code` `R001`–`R120`, `dish_code` `D0001`–`D3000`).
- Created and verified reversible Alembic migration `0001_initial_commerce_schema` against live PostgreSQL (`upgrade head` → `downgrade base` → `upgrade head`).
- Built reusable, transaction-safe, idempotent importer (`backend/app/services/dataset_importer.py` + `scripts/seed_db.py`) and verified repeated runs against `twiggy_genie`.
- Implemented dedicated ETA calculation service (`backend/app/services/eta_service.py`) and overnight opening-hours parser (`backend/app/utils/hours.py`).
- Implemented modular Commerce APIs (`/api/restaurants`, `/api/restaurants/{restaurant_id}`, `/api/restaurants/{restaurant_id}/menu`, `/api/dishes`) with conservative PostgreSQL filtering, pagination metadata, structured errors, and OpenAPI docs (`/docs`, `/openapi.json`).
- Preserved Phase 1 `GET /health` endpoint (remains DB-independent).
- Executed **24 Pytest tests** (unit, migration/constraint integration, importer integration, API integration, security) against the isolated `twiggy_genie_test` database — **all 24 passed**.

**Strict Phase Boundary Honored:** No user signup/login, JWT authentication, user profile management, cart management, order placement, MCP server, AI integration, full frontend UI, or payment integration were implemented.

---

## 2. Database Architecture & Tables

**Engine:** `PostgreSQL 16.15 on x86_64-pc-mingw64, compiled by gcc.exe (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0, 64-bit`  
**Driver / ORM:** `psycopg 3.3.10` (`psycopg-binary`) · `sqlalchemy 2.1.10` · `alembic 1.20.1`  
**Databases:** `twiggy_genie` (development, seeded) and `twiggy_genie_test` (isolated automated tests)

| Table | Purpose | Key Constraints & Indexes |
|---|---|---|
| `restaurants` | 120 restaurants (`R001`–`R120`) | `BIGINT id` PK (hidden); `restaurant_code` UNIQUE + index; `lat`/`lng`/`rating`/`price_band` checks; composite `(city, is_open, cuisine)`; `opening_time`, `closing_time`, `closes_next_day`; nullable `address`; verbatim untrusted `description` |
| `dishes` | 3,000 dishes (`D0001`–`D3000`) | `BIGINT id` PK (hidden); `dish_code` UNIQUE + index; FK `restaurant_id -> restaurants.id (CASCADE)`; **no** unique constraint on `(restaurant_id, name)`; `price_inr > 0`; `spice_level IS NULL OR 0..5`; `veg_type` enum incl. `'unknown'`; nullable `is_vegetarian`/`jain_friendly`; `allergens_known`; composite diet/price/spice indexes |
| `allergens` | Canonical allergen catalog (7 codes) | `SMALLINT id` PK; `code` UNIQUE + index (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`) |
| `dish_allergens` | Normalized dish↔allergen join (`ADR-005`) | Composite PK `(dish_id, allergen_id)`; FK `dish_id (CASCADE)`, FK `allergen_id (RESTRICT)`; reverse index `(allergen_id, dish_id)` |

All tables carry UTC `TIMESTAMPTZ` `created_at` (and `updated_at` on mutable entities).

Full details: [DATABASE_DESIGN.md](docs/03-backend/DATABASE_DESIGN.md) and [DATA_DICTIONARY.md](docs/03-backend/DATA_DICTIONARY.md).

---

## 3. Migration Details

- **Config:** `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`
- **Revision:** `0001_initial_commerce_schema` (`backend/alembic/versions/0001_initial_commerce_schema.py`)
- **Verified cycle:**
  - `alembic upgrade head` on `twiggy_genie` → `0001_initial_commerce_schema (head)`
  - Automated `downgrade base` → assert tables removed → `upgrade head` → assert all 4 tables restored on `twiggy_genie_test`

---

## 4. Dataset Import Statistics (Actual Runs)

Source files under `data/raw/twiggy_genie_v1/` remain unmodified.

### First Run (`scripts/seed_db.py` → `twiggy_genie`)
- `total_restaurant_records`: `120`
- `total_dish_records`: `3000`
- `restaurants_inserted`: `120` (`updated: 0`, `skipped: 0`)
- `dishes_inserted`: `3000` (`updated: 0`, `skipped: 0`)
- `allergens_inserted`: `7`
- `dish_allergen_links_synced`: `3133`
- `invalid_count`: `0` (`invalid_records: []`)
- `duration_seconds`: `11.4873`

### Second Run (Idempotency Check → `twiggy_genie`)
- `restaurants_inserted`: `0`, `restaurants_updated`: `0`, `restaurants_skipped`: `120`
- `dishes_inserted`: `0`, `dishes_updated`: `0`, `dishes_skipped`: `3000`
- `allergens_inserted`: `0`, `dish_allergen_links_synced`: `0`
- `invalid_count`: `0`
- `duration_seconds`: `0.4247`

### Verified Live PostgreSQL Record Counts (`twiggy_genie`)
- `restaurants`: `120` (`is_open = FALSE`: `9`, `closes_next_day = TRUE`: `12`)
- `dishes`: `3000` (`spice_level = 0`: `430`, `jain_friendly = TRUE`: `768`, `allergens_known = TRUE`: `3000`)
- `allergens`: `7`
- `dish_allergens`: `3133`
- Prompt-injected restaurant descriptions preserved verbatim: all `8` (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).

---

## 5. API Endpoints Implemented

| Method | Path | Purpose | Status |
|---|---|---|---|
| `GET` | `/health` | DB-independent health check (version `0.2.0`) | Verified (`200`) |
| `GET` | `/api/restaurants` | Paginated listing (`city`, `cuisine`, `min_rating`, `is_open`, `page`, `page_size`) | Verified (`200`) |
| `GET` | `/api/restaurants/{restaurant_id}` | Restaurant detail + `description_trust: "untrusted"` notice | Verified (`200` / `404`) |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | Paginated available menu dishes + optional Haversine ETA (`lat`, `lng`) | Verified (`200`) |
| `GET` | `/api/dishes` | Conservative SQL filtering (`restaurant_id`, `city`, `cuisine`, `dietary`, `is_vegetarian`, `jain_friendly`, `max_price`, `spice_level`, `min_spice`, `max_spice`, `exclude_allergens`, `only_open_restaurants`, `lat`, `lng`, `page`, `page_size`) | Verified (`200`) |
| `GET` | `/docs` | Interactive Swagger UI | Verified (`200`) |
| `GET` | `/openapi.json` | OpenAPI schema covering all 5 paths | Verified (`200`) |

---

## 6. Actual Live API Example Responses

### `GET /api/restaurants?city=Bengaluru&page=1&page_size=2` (`200 OK`)
```json
{
  "items": [
    {
      "id": "R001",
      "name": "Chaat Hub 1",
      "city": "Bengaluru",
      "address": null,
      "cuisine": "South Indian",
      "rating": "4.7",
      "open_hours": "10:00-23:00",
      "opening_time": "10:00:00",
      "closing_time": "23:00:00",
      "closes_next_day": false,
      "is_open": true,
      "price_band": 2,
      "lat": 13.04221,
      "lng": 77.61355
    },
    {
      "id": "R031",
      "name": "Biryani Express 31",
      "city": "Bengaluru",
      "address": null,
      "cuisine": "Desserts",
      "rating": "4.7",
      "open_hours": "10:00-23:00",
      "opening_time": "10:00:00",
      "closing_time": "23:00:00",
      "closes_next_day": false,
      "is_open": true,
      "price_band": 2,
      "lat": 13.03664,
      "lng": 77.59841
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 2,
    "total": 20,
    "total_pages": 10,
    "has_next": true,
    "has_prev": false
  }
}
```

### `GET /api/restaurants/R001/menu?page=1&page_size=2&lat=12.9716&lng=77.5946` (`200 OK`)
```json
{
  "restaurant_id": "R001",
  "restaurant_name": "Chaat Hub 1",
  "restaurant_city": "Bengaluru",
  "restaurant_is_open": true,
  "open_hours": "10:00-23:00",
  "items": [
    {
      "id": "D0011",
      "restaurant_id": "R001",
      "restaurant_name": "Chaat Hub 1",
      "restaurant_city": "Bengaluru",
      "restaurant_is_open": true,
      "name": "Idli Sambar (Combo)",
      "description": null,
      "price_inr": 343,
      "cuisine": "South Indian",
      "veg_type": "veg",
      "is_vegetarian": true,
      "jain_friendly": true,
      "spice_level": 2,
      "allergens": [],
      "allergens_known": true,
      "prep_minutes": 25,
      "rating": "4.9",
      "is_available": true,
      "eta": {
        "prep_minutes": 25,
        "distance_km": 10.55,
        "travel_minutes": 27,
        "buffer_minutes": 5,
        "eta_minutes": 57,
        "method": "haversine_estimate"
      }
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 2,
    "total": 25,
    "total_pages": 13,
    "has_next": true,
    "has_prev": false
  },
  "allergen_disclaimer": "Dietary and allergen labels are sourced from restaurant catalog data and are provided for informational filtering only; verify critical allergies directly with the restaurant."
}
```

### `GET /api/dishes?city=Bengaluru&dietary=veg&exclude_allergens=peanut,dairy&max_price=300&only_open_restaurants=true&page=1&page_size=2` (`200 OK`)
- Returned `pagination.total: 74`, top match `D1066` (*Chole Bhature (Combo)*, `R043`, `price_inr: 286`, `allergens: ["gluten"]`, `restaurant_is_open: true`, `veg_type: "veg"`), plus `allergen_disclaimer`.

---

## 7. Automated Test Results

Command: `.\.venv\Scripts\python.exe -m pytest -v` (executed against isolated `twiggy_genie_test` PostgreSQL 16.15):

- **Result:** **`24 passed, 5 warnings in 105.77s`** (exit code `0`)
  - **Unit (7):** `test_health.py` (2) + `test_eta_and_normalization.py` (5)
  - **Database & Migrations (5):** `test_database_and_migrations.py` (live `SELECT 1`, `downgrade base` → `upgrade head`, relationships & duplicate dish names, unique/check constraints incl. `spice_level=6` rejected, FK cascade delete)
  - **Dataset Import (3):** `test_dataset_import.py` (valid + idempotent rerun, invalid/duplicate/broken-ref reporting, full v1 120/3000/7/3133/430/9/8-injected parity)
  - **Commerce API (6):** `test_commerce_api.py` (pagination/filters, detail/404, menu + ETA, zero-spice & allergen exclusions, conservative unknown diet/allergen exclusion, validation 422 & OpenAPI docs)
  - **Security (3):** `test_security_api.py` (SQL injection parameterization, all 8 untrusted prompt-injection descriptions isolated, malformed params hide stack traces/DB details)

Warnings noted (all non-blocking):
- `StarletteDeprecationWarning` regarding `httpx` vs `httpx2` with `TestClient`.
- Alembic `DeprecationWarning` regarding `path_separator` when `cmd_opts` is instantiated programmatically in `conftest.py`.

---

## 8. Security Measures Verified

- **No hardcoded credentials:** `DATABASE_URL` and `TEST_DATABASE_URL` live strictly in gitignored `.env`. Secret scan outside `.env` returned **`0`** matches.
- **Hidden internal IDs:** Surrogate `BIGINT id` columns never appear in JSON payloads.
- **Conservative dietary & allergen filtering:** Unknown `veg_type`/`is_vegetarian`/`jain_friendly` (`NULL`) and `allergens_known=False` rows are strictly excluded when safety filters are active.
- **No SQL injection:** All queries use parameterized SQLAlchemy ORM bindings.
- **Untrusted description isolation:** All 8 prompt-injected descriptions are returned verbatim inside `description` tagged with `description_trust: "untrusted"` and `data_trust_notice`.
- **Safe error envelopes:** Global handlers mask DB errors and stack traces (`503` / `500` / `422` / `404`).

---

## 9. Environment Notes, Known Issues & Resolutions

1. **EDB PostgreSQL Windows installer (`winget install PostgreSQL.PostgreSQL.16`) returned `403 Forbidden`:** `get.enterprisedb.com` blocked automated download requests (`0x80190193`). **Resolution:** Installed official PyPI `pixeltable-pgserver==0.7.2` (bundles real native `PostgreSQL 16.15` for Python 3.14 Windows amd64) with zero admin/bypass needed, wrapped by `scripts/manage_local_pg.py`.
2. **Windows subprocess cleanup stopped `pgserver` after one-shot shell exit:** **Resolution:** Added `serve` mode to `scripts/manage_local_pg.py` to keep the PostgreSQL server running cleanly while developing/testing (persisted in `postgres_data/`).
3. **`test_health.py` version assertion mismatch (`0.1.0` vs `0.2.0`):** Updated to assert against `get_settings().app_version`.
4. **Known limitation:** `restaurants.address` and `dishes.description` do not exist in the v1 dataset and are preserved as `NULL`.
5. **Known limitation:** Docker is not installed locally; `docker-compose.yml` remains available for containerized environments.

---

## 10. Documentation Updated / Created

- Created: `docs/03-backend/DATA_DICTIONARY.md`
- Created: `docs/08-dataset/DATASET_IMPORT_IMPLEMENTATION.md`
- Updated: `docs/03-backend/DATABASE_DESIGN.md`
- Updated: `docs/03-backend/BACKEND_SPECIFICATION.md`
- Updated: `docs/03-backend/API_SPECIFICATION.md`
- Updated: `ARCHITECTURE.md`
- Created: `PHASE_2_COMPLETION_REPORT.md`

---

## 11. Commands to Run Locally

### Terminal 1 — Start Local PostgreSQL 16 (No Docker/Admin Needed)
```powershell
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe scripts\manage_local_pg.py serve
```
*(Alternatively, with Docker Desktop installed: `docker compose up -d postgres` and update `.env`.)*

### Terminal 2 — Migrations, Seed, Tests & API Server
```powershell
# Run Alembic migrations
cd D:\Personal-Software\Twiggy-Genie\backend
.\.venv\Scripts\alembic.exe upgrade head

# Seed database idempotently
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe scripts\seed_db.py

# Run all 24 Pytest tests (isolated twiggy_genie_test DB)
cd D:\Personal-Software\Twiggy-Genie\backend
.\.venv\Scripts\python.exe -m pytest -v

# Start FastAPI server (Swagger UI at http://127.0.0.1:8000/docs)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

---

## 12. Remaining Work & Phase 3 Prerequisites

Remaining for future phases:
- User signup/login, password hashing (`argon2`/`bcrypt`), JWT auth & ownership guards.
- User profiles (`city`, `diet`, `allergens`, `default_budget_inr`) and delivery address book (`lat`, `lng`).
- Persistent carts (`is_open = false` blocking, single-restaurant rule, `dish_code` keying).
- Server-issued `confirmation_token`, `> ₹2,000` secondary confirmation, simulated orders & history.
- Twiggy MCP Server (official Python MCP SDK, Streamable HTTP).
- Full Genie Web UI, provider-independent AI agent, prompt-injection evals (`intents.json`), and deployment hardening.

**Phase 3 prerequisites before starting:**
1. Confirm Phase 3 scope (Authentication + Profile + Cart + Orders vs MCP Server).
2. Set `JWT_SECRET` in local `.env` (generate strong random secret).
3. Keep `postgres_data/` running via `scripts/manage_local_pg.py serve` (or Docker/managed Postgres).

---

**STOP:** Phase 2 is complete and verified. Waiting for your explicit approval before beginning Phase 3.
