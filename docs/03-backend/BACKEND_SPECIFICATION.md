# Backend Specification — Twiggy Commerce API

> **Path:** `backend/`  
> **Stack:** Python · FastAPI · Pydantic v2 · SQLAlchemy 2.x · Alembic · PostgreSQL (`psycopg` v3)  
> **Phase 2 Status:** Database layer, Alembic migration `0001_initial_commerce_schema`, idempotent dataset importer, ETA service, and read-only Restaurant/Menu/Dish Commerce APIs implemented. Auth, cart, and orders remain deferred to Phase 3+.

## 1. Module Structure (`backend/app/`)

```text
backend/
├── alembic.ini
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial_commerce_schema.py
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── app/
    ├── main.py                              # FastAPI factory, CORS, OpenAPI (/docs), routers
    ├── api/
    │   ├── health.py                        # GET /health (DB-independent)
    │   ├── restaurants.py                   # /api/restaurants, /{id}, /{id}/menu
    │   └── dishes.py                        # /api/dishes
    ├── core/
    │   ├── config.py                        # Env-backed Settings (no hardcoded creds)
    │   ├── database.py                      # SQLAlchemy 2.x engine, session lifecycle, get_db()
    │   └── errors.py                        # Structured JSON handlers (HTTP, 422, DB, 500)
    ├── models/
    │   ├── restaurant.py
    │   ├── dish.py
    │   └── allergen.py                      # Allergen + DishAllergen
    ├── schemas/
    │   ├── common.py                        # PaginationMeta, notices, disclaimers
    │   ├── health.py
    │   ├── restaurant.py
    │   └── dish.py
    ├── repositories/
    │   ├── restaurant_repository.py         # Parameterized SQL filters & pagination
    │   └── dish_repository.py               # Conservative SQL dietary & allergen exclusion
    ├── services/
    │   ├── catalog_service.py               # Orchestrates repos, DTO mapping, ETA
    │   ├── eta_service.py                   # Haversine ETA + missing-coords fallback
    │   └── dataset_importer.py              # Reusable idempotent importer
    └── utils/
        ├── hours.py                         # HH:MM-HH:MM parser (overnight wrap-around)
        └── normalization.py                 # Dietary & allergen normalization
```

## 2. Database Configuration & Lifecycle

- `DATABASE_URL` loaded exclusively from environment variables or local gitignored `.env`.
- `get_engine()` and `get_session_factory()` initialize lazily with `pool_pre_ping=True`, `pool_size`, and `max_overflow` from `Settings`.
- `get_db()` yields a `Session` per request and guarantees `session.close()` in a `finally` block.
- `GET /health` remains intentionally decoupled from PostgreSQL availability.

## 3. Conservative Filtering Rules

All filtering executes strictly in PostgreSQL via parameterized SQLAlchemy queries (never loading 3,000 dishes into Python memory):

- **`is_vegetarian=true`:** `dishes.is_vegetarian IS TRUE` (excludes `FALSE` and `NULL`).
- **`jain_friendly=true` or `dietary=jain`:** `veg_type = 'veg' AND is_vegetarian IS TRUE AND jain_friendly IS TRUE` (excludes `FALSE` and `NULL`).
- **`exclude_allergens=...`:** `allergens_known IS TRUE AND NOT EXISTS (...)` against `dish_allergens` joined to `allergens`. Unknown allergen records are never treated as safe.
- **Zero spice level:** `spice_level=0` matches the 430 non-spicy dishes cleanly.

## 4. ETA Foundation (`services/eta_service.py`)

- When both restaurant and destination `(lat, lng)` coordinates are supplied: `eta_minutes = prep_minutes + ceil(haversine_km * detour_factor / avg_speed_kmh * 60) + handoff_buffer_minutes` (`method = "haversine_estimate"`).
- Default configurable constants: `eta_detour_factor = 1.3`, `eta_avg_speed_kmh = 24.0`, `eta_handoff_buffer_minutes = 5`.
- When coordinates are missing: returns `eta_minutes = None`, `distance_km = None`, `travel_minutes = None`, `method = "prep_only_missing_coordinates"` (never invents delivery distances).

## 5. Error Handling & Security

- Centralized handlers map `StarletteHTTPException`, `RequestValidationError` (`422`), `DatabaseConfigError` (`503`), `SQLAlchemyError` (`503`), and unhandled `Exception` (`500`) to `{ "error": { "code", "message" } }`.
- No database credentials, SQL statements, or Python stack traces are ever returned to clients.
- Restaurant `description` text is treated strictly as untrusted external data (`description_trust: "untrusted"` + `data_trust_notice`).
