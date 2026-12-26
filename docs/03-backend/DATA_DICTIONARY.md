# Data Dictionary — Twiggy Genie Commerce Database (Phase 2)

> Matches Alembic revision `0001_initial_commerce_schema` and SQLAlchemy models in `backend/app/models/`.

## 1. `restaurants`

| Column | Type | Null | Default | Constraint / Index | Source Mapping (`restaurants.json`) | API Field |
|---|---|---|---|---|---|---|
| `id` | `BIGINT` | No | Identity | PK | Generated internal surrogate | *(Hidden)* |
| `restaurant_code` | `VARCHAR(16)` | No | — | Unique, Index | `id` (`R001`–`R120`) | `id` |
| `name` | `VARCHAR(200)` | No | — | — | `name` | `name` |
| `description` | `TEXT` | No | `''` | — | `description` (**untrusted**; verbatim) | `description` (detail only) |
| `city` | `VARCHAR(64)` | No | — | Index, Composite | `city` | `city` |
| `address` | `VARCHAR(500)` | Yes | `NULL` | — | Absent in v1 (`NULL`; not fabricated) | `address` |
| `cuisine` | `VARCHAR(64)` | No | — | Index, Composite | `cuisine` | `cuisine` |
| `lat` | `DOUBLE PRECISION` | Yes | `NULL` | `CHECK (-90..90)` | `lat` | `lat` |
| `lng` | `DOUBLE PRECISION` | Yes | `NULL` | `CHECK (-180..180)` | `lng` | `lng` |
| `rating` | `NUMERIC(2,1)` | No | — | `CHECK (0..5)`, Index | `rating` | `rating` |
| `open_hours` | `VARCHAR(32)` | Yes | `NULL` | — | `open_hours` (raw string) | `open_hours` |
| `opening_time` | `TIME` | Yes | `NULL` | — | Parsed start time from `open_hours` | `opening_time` |
| `closing_time` | `TIME` | Yes | `NULL` | — | Parsed end time from `open_hours` | `closing_time` |
| `closes_next_day` | `BOOLEAN` | No | `false` | — | Derived (`closing_time <= opening_time`) | `closes_next_day` |
| `is_open` | `BOOLEAN` | No | `true` | Index, Composite | `is_open` | `is_open` |
| `price_band` | `SMALLINT` | No | — | `CHECK (1..4)` | `price_band` (`1`–`3` observed) | `price_band` |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | UTC | Generated | `created_at` (detail) |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | UTC | Updated on row mutation | `updated_at` (detail) |

## 2. `dishes`

| Column | Type | Null | Default | Constraint / Index | Source Mapping (`dishes.json`) | API Field |
|---|---|---|---|---|---|---|
| `id` | `BIGINT` | No | Identity | PK | Generated internal surrogate | *(Hidden)* |
| `restaurant_id` | `BIGINT` | No | — | FK `restaurants.id` (`CASCADE`), Index | Resolved via `restaurant_id` (`R001`…) | *(Exposed as parent code)* |
| `dish_code` | `VARCHAR(16)` | No | — | Unique, Index | `id` (`D0001`–`D3000`) | `id` |
| `name` | `VARCHAR(200)` | No | — | Index (non-unique) | `name` | `name` |
| `description` | `TEXT` | Yes | `NULL` | — | Absent in v1 (`NULL`; not fabricated) | `description` |
| `price_inr` | `INTEGER` | No | — | `CHECK (> 0)`, Index | `price` | `price_inr` |
| `cuisine` | `VARCHAR(64)` | No | — | Index, Composite | Inherited from parent restaurant `cuisine` | `cuisine` |
| `veg_type` | `VARCHAR(16)` | No | — | `CHECK IN ('veg','egg','nonveg','unknown')`, Index | Normalized `veg_type` | `veg_type` |
| `is_vegetarian` | `BOOLEAN` | Yes | `NULL` | Index, Composite | `true` if `veg`, `false` if `egg`/`nonveg`, else `NULL` | `is_vegetarian` |
| `jain_friendly` | `BOOLEAN` | Yes | `NULL` | Index, Composite | `jain_friendly` (forced `false` if `veg_type != 'veg'`) | `jain_friendly` |
| `spice_level` | `SMALLINT` | Yes | `NULL` | `CHECK (0..5)`, Index | `spice_level` (`0`–`5` observed) | `spice_level` |
| `prep_minutes` | `SMALLINT` | No | — | `CHECK (> 0)` | `prep_minutes` | `prep_minutes` |
| `rating` | `NUMERIC(2,1)` | No | — | `CHECK (0..5)` | `rating` | `rating` |
| `allergens_known` | `BOOLEAN` | No | `true` | — | `true` if list/str supplied (incl. `[]`); `false` if `null` | `allergens_known` |
| `is_available` | `BOOLEAN` | No | `true` | Index, Composite | Optional in source; defaults `true` | `is_available` |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | UTC | Generated | `created_at` |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | UTC | Updated on row mutation | `updated_at` |

## 3. `allergens`

| Column | Type | Null | Default | Constraint / Index | Purpose |
|---|---|---|---|---|---|
| `id` | `SMALLINT` | No | Identity | PK | Internal surrogate |
| `code` | `VARCHAR(32)` | No | — | Unique, Index | Canonical lowercase snake_case token (`dairy`, `gluten`, `soy`, `peanut`, `tree_nut`, `egg`, `shellfish`) |
| `display_name` | `VARCHAR(64)` | No | — | — | Human-readable label |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | UTC | Generated |

## 4. `dish_allergens`

| Column | Type | Null | Constraint / Index | Purpose |
|---|---|---|---|---|
| `dish_id` | `BIGINT` | No | PK, FK `dishes.id` (`CASCADE`) | Dish containing allergen |
| `allergen_id` | `SMALLINT` | No | PK, FK `allergens.id` (`RESTRICT`), Reverse Index `(allergen_id, dish_id)` | Allergen tag |
