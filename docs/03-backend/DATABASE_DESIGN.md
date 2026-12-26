# Database Design — Twiggy Genie (PostgreSQL)

> **Status:** Implemented & Verified in Phase 2 (`alembic` revision `0001_initial_commerce_schema`)  
> **ORM & Migrations:** SQLAlchemy 2.x · Alembic · `psycopg` v3  
> **Accepted ADRs:** ADR-005 (normalized `allergens` + `dish_allergens` join tables), ADR-008 (integer `price_inr`)

## 1. Phase 2 Implemented Entity Relationship Diagram

```mermaid
erDiagram
    RESTAURANTS ||--o{ DISHES : serves
    DISHES ||--o{ DISH_ALLERGENS : tagged_with
    ALLERGENS ||--o{ DISH_ALLERGENS : referenced_by

    RESTAURANTS {
        bigint id PK "Internal surrogate (hidden)"
        varchar restaurant_code UK "Public ID: R001..R120"
        varchar name
        text description "UNTRUSTED external text"
        varchar city
        varchar address "nullable (absent in v1)"
        varchar cuisine
        double lat "nullable (-90..90)"
        double lng "nullable (-180..180)"
        numeric rating "0.0..5.0"
        varchar open_hours "raw HH:MM-HH:MM"
        time opening_time "parsed"
        time closing_time "parsed"
        bool closes_next_day "true for 18:00-02:00"
        bool is_open
        smallint price_band "1..4"
        timestamptz created_at "UTC"
        timestamptz updated_at "UTC"
    }

    DISHES {
        bigint id PK "Internal surrogate (hidden)"
        bigint restaurant_id FK "ON DELETE CASCADE"
        varchar dish_code UK "Public ID: D0001..D3000"
        varchar name "NO unique w/ restaurant_id"
        text description "nullable (absent in v1)"
        integer price_inr "> 0"
        varchar cuisine "denormalized from parent"
        varchar veg_type "veg|egg|nonveg|unknown"
        bool is_vegetarian "nullable (conservative)"
        bool jain_friendly "nullable (conservative)"
        smallint spice_level "nullable, 0..5"
        smallint prep_minutes "> 0"
        numeric rating "0.0..5.0"
        bool allergens_known "false if source null"
        bool is_available "default true"
        timestamptz created_at "UTC"
        timestamptz updated_at "UTC"
    }

    ALLERGENS {
        smallint id PK "Internal surrogate"
        varchar code UK "dairy, gluten, soy, ..."
        varchar display_name
        timestamptz created_at "UTC"
    }

    DISH_ALLERGENS {
        bigint dish_id PK,FK "ON DELETE CASCADE"
        smallint allergen_id PK,FK "ON DELETE RESTRICT"
    }
```

## 2. Key Architectural Decisions

1. **Hidden internal surrogate keys vs public source IDs:** Both `restaurants.id` and `dishes.id` use `BIGINT` surrogate PKs for compact foreign keys and joins, while APIs accept and expose only `restaurant_code` (`R001`–`R120`) and `dish_code` (`D0001`–`D3000`) as `"id"`. This preserves Phase 1 dataset ID compatibility (`ADR-006`) without leaking internal DB sequences.
2. **Normalized allergen join tables (`ADR-005`):** `allergens` + `dish_allergens` provide strict FK integrity, exact `NOT EXISTS` exclusion filtering, and clean metadata (`display_name`).
3. **Integer rupee pricing (`ADR-008`):** `dishes.price_inr` stores positive integer INR matching the v1 dataset (`₹92`–`₹706`).
4. **No `(restaurant_id, name)` unique constraint on `dishes`:** Source dataset contains 739 legitimate duplicate `(restaurant_id, name)` groups differentiated by `dish_code`.
5. **Conservative unknown handling:**
   - `veg_type` permits `'unknown'` → `is_vegetarian = NULL`.
   - `jain_friendly` is nullable (`NULL` excluded when filtering `jain_friendly=true`).
   - `allergens_known` separates verified empty `[]` (`true`) from missing/null allergen arrays (`false`, excluded on any `exclude_allergens` filter).
6. **Zero-based spice level:** `CHECK (spice_level IS NULL OR spice_level BETWEEN 0 AND 5)` accommodates the 430 `spice_level = 0` dishes.
7. **Overnight operating hours:** `open_hours` stores raw text while `opening_time`, `closing_time`, and `closes_next_day` support wrap-around windows (`18:00-02:00`, 12 restaurants).
8. **No fabricated missing columns:** `restaurants.address` and `dishes.description` remain `NULL` when absent in v1 data.

## 3. Indexes & Constraints

### `restaurants`
- PK: `id`; Unique: `restaurant_code`
- Checks: `lat BETWEEN -90 AND 90`, `lng BETWEEN -180 AND 180`, `rating BETWEEN 0 AND 5`, `price_band BETWEEN 1 AND 4`
- Indexes: `ix_restaurants_restaurant_code` (unique), `ix_restaurants_city`, `ix_restaurants_cuisine`, `ix_restaurants_is_open`, `ix_restaurants_rating`, `ix_restaurants_city_open_cuisine (city, is_open, cuisine)`

### `dishes`
- PK: `id`; Unique: `dish_code`; FK: `restaurant_id -> restaurants.id (ON DELETE CASCADE)`
- Checks: `price_inr > 0`, `veg_type IN ('veg','egg','nonveg','unknown')`, `spice_level IS NULL OR spice_level BETWEEN 0 AND 5`, `prep_minutes > 0`, `rating BETWEEN 0 AND 5`
- Indexes: `ix_dishes_dish_code` (unique), `ix_dishes_restaurant_id`, `ix_dishes_name`, `ix_dishes_price_inr`, `ix_dishes_cuisine`, `ix_dishes_veg_type`, `ix_dishes_is_vegetarian`, `ix_dishes_jain_friendly`, `ix_dishes_spice_level`, `ix_dishes_is_available`, `ix_dishes_rest_avail_diet (restaurant_id, is_available, veg_type)`, `ix_dishes_price_spice (price_inr, spice_level)`, `ix_dishes_cuisine_jain_veg (cuisine, jain_friendly, is_vegetarian)`

### `allergens` & `dish_allergens`
- `allergens`: PK `id`, unique `code` (`ix_allergens_code`)
- `dish_allergens`: composite PK `(dish_id, allergen_id)`, FK `dish_id -> dishes.id (CASCADE)`, FK `allergen_id -> allergens.id (RESTRICT)`, reverse index `ix_dish_allergens_allergen_dish (allergen_id, dish_id)`

## 4. Phase 3 Tables (`0002_auth_profiles_addresses`)

| Table | Primary Key | Key Foreign Keys & Constraints |
|---|---|---|
| `users` | `UUID id` | `email` UNIQUE (normalized lowercase); `password_hash` (Argon2id); `is_active`; `is_eval_account` (indexed); UTC timestamps |
| `user_profiles` | `UUID id` | `user_id` UNIQUE FK → `users.id (CASCADE)`; `dietary_preference IN ('veg','nonveg','jain','eggetarian')`; `default_budget_inr` (`NULL` or `1..1000000`); nullable `city` |
| `user_addresses` | `UUID id` | `user_id` FK → `users.id (CASCADE)`; `lat`/`lng` range checks; PostgreSQL partial unique index `uq_user_addresses_one_default ON (user_id) WHERE is_default = true`; composite `(user_id, city)` |
| `user_allergens` | Composite `(user_id, allergen_id)` | FK `user_id → users.id (CASCADE)`; FK `allergen_id → allergens.id (RESTRICT)`; reverse index `(allergen_id, user_id)` |

## 5. Phase 4 Tables (`0003_carts_orders_confirmations`)

| Table | Primary Key | Key Foreign Keys, Constraints & Indexes |
|---|---|---|
| `carts` | `UUID id` | `user_id` FK → `users.id (CASCADE)`; `status IN ('ACTIVE','CHECKED_OUT','ABANDONED')`; partial unique index `uq_carts_one_active_per_user ON (user_id) WHERE status = 'ACTIVE'` |
| `cart_items` | `UUID id` | `cart_id` FK → `carts.id (CASCADE)`; `dish_id` FK → `dishes.id (RESTRICT)`; `UNIQUE (cart_id, dish_id)`; `quantity 1..50`; `unit_price_inr > 0` (snapshot) |
| `orders` | `UUID id` | `order_number` UNIQUE (`TWG-YYYYMMDD-XXXXXXXX`); `user_id` FK → `users.id (CASCADE)`; nullable `restaurant_id`/`address_id` (`SET NULL`); JSON `address_snapshot`; `total_inr = subtotal_inr + delivery_fee_inr`; `status` check |
| `order_items` | `UUID id` | `order_id` FK → `orders.id (CASCADE)`; nullable `dish_id` (`SET NULL`); immutable dish/restaurant name & price snapshots; `line_total_inr = quantity * unit_price_inr` |
| `order_confirmations` | `UUID id` | `confirmation_id` UNIQUE (256-bit `token_urlsafe(32)`); `user_id`, `cart_id`, `address_id` FKs; SHA-256 `cart_hash` (items + prices + address fingerprint + totals); `requires_high_value_confirmation`; `expires_at` (5 min); `used_at` (single-use) |
| `order_events` | `UUID id` | `order_id` FK → `orders.id (CASCADE)`; `previous_status`, `new_status` checks; `event_description`; UTC `created_at`; index `(order_id, created_at)` |

All Phase 1–4 tables are now live (`alembic` revision `0003_carts_orders_confirmations`).
