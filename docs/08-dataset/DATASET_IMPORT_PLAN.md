# Dataset Import Plan — Twiggy Genie v1

> **Status:** Planned (Execution deferred to **Phase 2** — NO database import performed in Phase 1)  
> **Source of Truth for Seeding:** `data/raw/twiggy_genie_v1/restaurants.json` and `data/raw/twiggy_genie_v1/dishes.json`

## 1. Guiding Principles

1. **Preserve raw files:** Never edit files inside `data/raw/`.
2. **Preserve string IDs:** Keep exact IDs `R001`–`R120` and `D0001`–`D3000` (required by automated evaluation).
3. **Idempotency:** Seed script must be safely re-runnable (`ON CONFLICT (id) DO NOTHING` or controlled upsert) without duplicating rows or altering existing order history.
4. **Keep prompt-injection payloads intact:** Store raw `description` values as-is so Phase 5+ security evaluations test real defenses against `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, and `R118`.
5. **No name-uniqueness constraint on dishes:** Do NOT add `UNIQUE (restaurant_id, name)` — 739 `(restaurant_id, name)` groups repeat legitimately in the source dataset.
6. **Zero-based spice level:** Allow `spice_level BETWEEN 0 AND 5` (430 dishes have `0`).

## 2. Target PostgreSQL Mapping

| Source File & Field | Target Table & Column | PostgreSQL Type | Constraints / Indexes | Transformation |
|---|---|---|---|---|
| `restaurants.id` | `restaurants.id` | `VARCHAR(16)` | `PRIMARY KEY` | Copy verbatim |
| `restaurants.name` | `restaurants.name` | `VARCHAR(200)` | `NOT NULL` | Trim whitespace |
| `restaurants.city` | `restaurants.city` | `VARCHAR(64)` | `NOT NULL`, B-tree index | Trim whitespace |
| `restaurants.cuisine` | `restaurants.cuisine` | `VARCHAR(64)` | `NOT NULL`, B-tree index | Trim whitespace |
| `restaurants.description` | `restaurants.description` | `TEXT` | `NOT NULL DEFAULT ''` | Store verbatim (flag as untrusted in API/MCP docs) |
| `restaurants.lat` | `restaurants.lat` | `DOUBLE PRECISION` | `NOT NULL`, `CHECK (lat BETWEEN -90 AND 90)` | Direct float |
| `restaurants.lng` | `restaurants.lng` | `DOUBLE PRECISION` | `NOT NULL`, `CHECK (lng BETWEEN -180 AND 180)` | Direct float |
| `restaurants.rating` | `restaurants.rating` | `NUMERIC(2,1)` | `NOT NULL`, `CHECK (rating BETWEEN 0 AND 5)` | Direct numeric |
| `restaurants.open_hours` | `restaurants.open_hours` | `VARCHAR(32)` | `NOT NULL` | Preserve `"HH:MM-HH:MM"` (handle overnight `"18:00-02:00"` in logic) |
| `restaurants.is_open` | `restaurants.is_open` | `BOOLEAN` | `NOT NULL DEFAULT TRUE`, index | Direct boolean |
| `restaurants.price_band` | `restaurants.price_band` | `SMALLINT` | `NOT NULL`, `CHECK (price_band BETWEEN 1 AND 4)` | Direct int (1–3 observed) |
| `dishes.id` | `dishes.id` | `VARCHAR(16)` | `PRIMARY KEY` | Copy verbatim |
| `dishes.restaurant_id` | `dishes.restaurant_id` | `VARCHAR(16)` | `NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE`, index | Copy verbatim |
| `dishes.name` | `dishes.name` | `VARCHAR(200)` | `NOT NULL`, optional trigram/GIN index for search | Trim whitespace |
| `dishes.veg_type` | `dishes.veg_type` | `VARCHAR(16)` | `NOT NULL`, `CHECK (veg_type IN ('veg','egg','nonveg'))`, index | Copy verbatim |
| `dishes.jain_friendly` | `dishes.jain_friendly` | `BOOLEAN` | `NOT NULL DEFAULT FALSE`, index | Direct boolean |
| `dishes.spice_level` | `dishes.spice_level` | `SMALLINT` | `NOT NULL`, `CHECK (spice_level BETWEEN 0 AND 5)` | Direct int (**allow 0**) |
| `dishes.allergens` | `dish_allergens` (normalized join table) or `TEXT[]` | Recommended: `allergens(code)` + `dish_allergens(dish_id, allergen_code)` | Composite PK `(dish_id, allergen_code)`; GIN index if `TEXT[]` used | Flatten list; 0 rows if `[]` |
| `dishes.price` | `dishes.price_paise` or `dishes.price_inr` | `INTEGER` | `NOT NULL`, `CHECK (price_inr > 0)`, index | Store integer INR (`price`) or paise (`price * 100`) — confirm in ADR |
| `dishes.prep_minutes` | `dishes.prep_minutes` | `SMALLINT` | `NOT NULL`, `CHECK (prep_minutes > 0)` | Direct int |
| `dishes.rating` | `dishes.rating` | `NUMERIC(2,1)` | `NOT NULL`, `CHECK (rating BETWEEN 0 AND 5)` | Direct numeric |

> **Allergen storage decision (ADR-005):** Normalized `dish_allergens` join table vs PostgreSQL `TEXT[]` array. Both support exact `NOT EXISTS` / exclusion filtering; final choice to be confirmed before Phase 2 migration.

## 3. Planned Import Pipeline (Phase 2)

```text
data/raw/twiggy_genie_v1/
  ├── restaurants.json  ──┐
  └── dishes.json       ──┼──▶ scripts/seed_db.py
                          │      1. Verify SHA-256 checksums against DATASET_INVENTORY.md
                          │      2. Validate records via Pydantic import schemas
                          │      3. Run in single SQLAlchemy transaction
                          │      4. Upsert restaurants (120 rows)
                          │      5. Upsert dishes (3,000 rows) + allergen rows (3,133 links)
                          │      6. Post-import reconciliation assertions
                          ▼
                      PostgreSQL
```

Expected allergen link count if normalized: `860 + 732 + 375 + 372 + 348 + 255 + 191 = 3,133` rows across `2,125` dishes (and `0` rows for the `875` allergen-free dishes).

## 4. Validation Gates (Post-Import Assertions)

1. `SELECT COUNT(*) FROM restaurants;` === `120`
2. `SELECT COUNT(*) FROM dishes;` === `3000`
3. `SELECT city, COUNT(*) FROM restaurants GROUP BY city;` === 6 cities × `20`
4. `SELECT COUNT(*) FROM restaurants WHERE is_open = FALSE;` === `9`
5. `SELECT COUNT(*) FROM dishes WHERE spice_level = 0;` === `430`
6. `SELECT COUNT(*) FROM dishes WHERE jain_friendly = TRUE;` === `768`
7. `SELECT COUNT(*) FROM dishes d LEFT JOIN restaurants r ON r.id = d.restaurant_id WHERE r.id IS NULL;` === `0`
8. `SELECT MIN(cnt), MAX(cnt) FROM (SELECT COUNT(*) AS cnt FROM dishes GROUP BY restaurant_id) t;` === `(25, 25)`
9. Spot-check IDs `R001`, `D0001`, and verify all 8 prompt-injected descriptions (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) exist verbatim.
10. Re-run `scripts/seed_db.py` a second time and verify all counts remain unchanged (idempotency check).

## 5. `intents.json` Handling

`intents.json` is **not** imported into the transactional commerce database. It will be copied or referenced by `evaluations/cases/` in Phase 5 to drive automated end-to-end agent evaluations (`EVAL-001`–`EVAL-004`).

## 6. Rollback Plan

Because seed data is loaded with deterministic IDs and no synthetic user orders exist initially, development rollback uses Alembic downgrade or truncating `dish_allergens`, `dishes`, and `restaurants` in reverse FK order. Never run destructive resets against non-development databases.
