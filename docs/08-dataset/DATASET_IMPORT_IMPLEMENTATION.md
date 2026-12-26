# Dataset Import Implementation — Twiggy Genie v1

> **Module:** `backend/app/services/dataset_importer.py`  
> **CLI Entry Point:** `scripts/seed_db.py`  
> **Source Files (Immutable):** `data/raw/twiggy_genie_v1/restaurants.json` and `dishes.json`

## 1. Design & Guarantees

- **Reusable & Callable:** `import_records(session, restaurants_raw, dishes_raw)` works identically for production CLI seeding and isolated Pytest fixtures.
- **Idempotent:** Matches existing rows by `restaurant_code` (`R001`–`R120`) and `dish_code` (`D0001`–`D3000`). Inserts new rows, updates only changed fields, skips unchanged rows, and synchronizes `dish_allergens` links by exact set diff.
- **Transaction-Safe:** Caller owns commit/rollback (`scripts/seed_db.py` commits once at the end and rolls back completely on unexpected errors). Partial DB corruption cannot occur.
- **No Silent Discards:** Every rejected row is appended to `ImportStats.invalid_records` with `entity`, `source_id`, and `reason`.
- **Untrusted Text Preserved Verbatim:** All 8 prompt-injected restaurant `description` fields (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) are stored verbatim and never executed or sanitized out.

## 2. Field Normalization & Validation Rules

| Entity | Field | Rule |
|---|---|---|
| Restaurant | `id` → `restaurant_code` | Required non-empty string; intra-batch duplicates rejected & counted |
| Restaurant | `name`, `city`, `cuisine` | Required trimmed non-empty strings |
| Restaurant | `rating` | Decimal quantized to 1dp, `0.0..5.0` |
| Restaurant | `lat`, `lng` | Optional floats validated within `-90..90` / `-180..180` |
| Restaurant | `price_band` | Required integer `1..4` |
| Restaurant | `is_open` | Required boolean (or `"true"`/`"false"`) |
| Restaurant | `open_hours` | Parsed into `opening_time`, `closing_time`, `closes_next_day` (`18:00-02:00` → `closes_next_day=True`) |
| Restaurant | `address` | Optional; remains `NULL` when absent (never fabricated) |
| Restaurant | `description` | Stored verbatim (untrusted) |
| Dish | `id` → `dish_code` | Required non-empty string; duplicate `(restaurant_id, name)` pairs are **preserved** |
| Dish | `restaurant_id` | Must resolve to an existing/imported restaurant (broken refs rejected explicitly) |
| Dish | `price` → `price_inr` | Positive integer INR (`> 0`) |
| Dish | `prep_minutes` | Positive integer (`> 0`) |
| Dish | `rating` | Decimal quantized to 1dp, `0.0..5.0` |
| Dish | `spice_level` | Optional integer **`0..5`** (`0` explicitly permitted) |
| Dish | `veg_type` / `is_vegetarian` | Normalized (`veg`, `egg`, `nonveg`, `unknown`); `is_vegetarian` derived conservatively (`None` for `unknown`) |
| Dish | `jain_friendly` | Nullable boolean; coerced to `false` if contradictory with `veg_type != 'veg'` |
| Dish | `allergens` | `null` → `allergens_known=False`; `[]` → `allergens_known=True` with 0 links; list or `;`-string normalized lowercase snake_case into `allergens` + `dish_allergens` |
| Dish | `cuisine` | Optional in source; inherits parent restaurant `cuisine` when absent |
| Dish | `description` | Optional; remains `NULL` when absent |
| Dish | `is_available` | Optional; defaults `true` when absent |

## 3. Running Migrations & Seeding

```powershell
# From D:\Personal-Software\Twiggy-Genie\backend
.\.venv\Scripts\alembic.exe upgrade head

# From D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe scripts\seed_db.py
```

`scripts/seed_db.py` prints a JSON `ImportStats` summary including `total_restaurant_records`, `total_dish_records`, `restaurants_inserted/updated/skipped`, `dishes_inserted/updated/skipped`, `allergens_inserted`, `dish_allergen_links_synced`, `invalid_count`, `invalid_records`, and `duration_seconds`.
