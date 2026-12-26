# Catalogue Revert Report — Twiggy Genie

> **Status:** Complete — Project restored to its exact pre-curated working state.  
> **Git Repository Note:** `D:\Personal-Software\Twiggy-Genie` is not initialized as a Git repository (`NOT_A_GIT_REPO`). Restoration was executed deterministically using the exact change log of files, database rows, and Alembic migration `0005_catalog_curation_fields` introduced exclusively for the curated v2 catalogue attempt.

## 1. Database Changes Reverted

Before modifying PostgreSQL, foreign-key references were checked to guarantee zero impact on user accounts, carts, or orders:
- `cart_items` referencing curated dishes (`CD%`): **`0`**
- `order_items` referencing curated dishes (`CD%`): **`0`**

### Actions Executed
1. **`twiggy_genie` (development database):**
   - Deleted exclusively curated rows inside a single transaction with safety assertions:
     - `restaurants`: **`48`** removed (`catalog_tier = 'curated'`, `restaurant_code LIKE 'C%'`)
     - `dishes`: **`720`** removed (`catalog_tier = 'curated'`, `dish_code LIKE 'CD%'`)
     - `dish_allergens`: **`1,170`** removed (curated dish links only)
   - Executed `alembic downgrade 0004_agent_conversations` cleanly.
2. **`twiggy_genie_test` (isolated test database):**
   - Dropped the 8 curated columns, 5 curated indexes, and 2 curated check constraints introduced by `0005_catalog_curation_fields`, and restored `alembic_version` from `0005_catalog_curation_fields` to `0004_agent_conversations`.

### Verified Post-Revert Database State (`twiggy_genie`)
- `alembic_version`: **`0004_agent_conversations`**
- `restaurants`: **`120`** (original v1 dataset intact)
- `dishes`: **`3,000`** (original v1 dataset intact)
- `users`: **`2`** (untouched)
- `orders`: **`1`** (untouched)
- `carts`: **`3`** (untouched)

## 2. Files Restored (Surgical Reverts Only)

No Phases 1–6 functionality, `BUG-001`–`BUG-009` fixes, or pre-existing Swiggy UI redesign changes were reverted.

### Backend (9 files restored)
- `backend/app/models/restaurant.py` — removed `catalog_tier`, `source_restaurant_code`, `image_url`, check constraint, and index.
- `backend/app/models/dish.py` — removed `category`, `catalog_tier`, `image_url`, `portion_label`, `is_bestseller`, check constraint, and index.
- `backend/app/repositories/restaurant_repository.py` — removed `catalog_tier` filter.
- `backend/app/repositories/dish_repository.py` — removed `category`/`catalog_tier` filters and aggregation helpers.
- `backend/app/schemas/restaurant.py` — removed `catalog_tier`, `source_restaurant_code`, `image_url`, `dish_count`.
- `backend/app/schemas/dish.py` — removed `category`, `catalog_tier`, `image_url`, `portion_label`, `is_bestseller`, and `MenuCategorySummary`.
- `backend/app/services/catalog_service.py` — restored original restaurant/menu/dish mappings.
- `backend/app/api/restaurants.py` — removed `catalog_tier` and `category` query parameters.
- `backend/app/api/dishes.py` — removed `catalog_tier` and `category` query parameters.

### Frontend (6 files restored)
- `apps/genie-web/src/types/api.ts` — removed curated v2 optional fields and `MenuCategorySummary`.
- `apps/genie-web/src/services/api.ts` — removed `catalog_tier` and `category` params.
- `apps/genie-web/src/utils/format.ts` — restored original 8 `CUISINES` and `cuisineImage(cuisine)`; removed `FOOD_CATEGORIES` and `categoryImage()`.
- `apps/genie-web/src/features/landing/LandingPage.tsx` — removed `catalog_tier: 'curated'` and `"Browse by food category"` section; restored previous restaurant card subtitle and image call.
- `apps/genie-web/src/features/restaurants/ExplorePage.tsx` — removed `catalog_tier: 'curated'`, category filter pill strip, and curated dish badges/descriptions/portions.
- `apps/genie-web/src/features/menu/RestaurantDetailPage.tsx` — restored flat `Recommended` menu layout with veg/jain/egg/non-veg toggles and dish search.

## 3. Temporary / Curated-Only Files Removed

- `backend/alembic/versions/0005_catalog_curation_fields.py` (original migrations `0001`–`0004` preserved)
- `scripts/fetch_catalog_images.py`
- `scripts/build_curated_catalog.py`
- `scripts/import_curated_catalog.py`
- `scripts/validate_curated_catalog.py`
- `data/curated/` (`twiggy_genie_curated_v2/` and provenance doc)
- `docs/08-dataset/CURATED_CATALOG_QUALITY_REPORT.md`
- `apps/genie-web/public/images/IMAGE_CREDITS.json`
- 15 added images (`cat-beverages.jpg`, `cat-breads.jpg`, `cat-cake.jpg`, `cat-combos.jpg`, `cat-momos.jpg`, `cat-starters.jpg`, `cuisine-bengali.jpg`, `cuisine-cafe.jpg`, `cuisine-continental.jpg`, `cuisine-fast-food.jpg`, `cuisine-italian.jpg`, `cuisine-mexican.jpg`, `cuisine-mughlai.jpg`, `cuisine-odia.jpg`, `cuisine-punjabi.jpg`)

### Preserved Original Assets
- `data/raw/twiggy_genie_v1/` — untouched (`120` restaurants, `3,000` dishes)
- `apps/genie-web/public/images/` — all 9 original images preserved (`cuisine-biryani.jpg`, `cuisine-chinese.jpg`, `cuisine-desserts.jpg`, `cuisine-healthy.jpg`, `cuisine-north-indian.jpg`, `cuisine-seafood.jpg`, `cuisine-south-indian.jpg`, `cuisine-street-food.jpg`, `hero-feast.jpg`)
- `backend/alembic/versions/` — `0001_initial_commerce_schema.py` through `0004_agent_conversations.py`

## 4. Verification Results

- **Source cleanliness grep:** `0` leftover references to `catalog_tier`, `FOOD_CATEGORIES`, `categoryImage`, `source_restaurant_code`, `is_bestseller`, or `portion_label` in `backend/app/` or `apps/genie-web/src/`.
- **Raw dataset check:** `data/raw/twiggy_genie_v1/restaurants.json` = `120`, `dishes.json` = `3,000`.
- **Frontend production build (`npm run build`):** **PASS** (`0` errors, `4.13s`). Output sizes match the exact pre-catalogue build byte-for-byte:
  - `dist/index.html`: `1.17 kB` (`0.60 kB` gzip)
  - `dist/assets/index-D9-Fw-Op.css`: `54.60 kB` (`10.36 kB` gzip)
  - `dist/assets/index-DZ08hZaG.js`: `353.20 kB` (`100.94 kB` gzip)
- **Live REST API verification (`http://127.0.0.1:8000`):**
  - `GET /health` → `200` (`ok`, `v0.3.0`)
  - `GET /api/restaurants?page_size=20` → `200` (`total=120`, first: `Sweet Express 40`)
  - `GET /api/restaurants?city=Bengaluru&cuisine=South+Indian` → `200` (`total=2`, first: `Chaat Hub 1`)
  - `GET /api/restaurants/R001` → `200` (`Chaat Hub 1`)
  - `GET /api/restaurants/R001/menu?page_size=25` → `200` (`total=25`, first: `Idli Sambar (Combo)`, no `categories` field)
  - `GET /api/dishes?dietary=veg&max_price=300&page_size=5` → `200` (`total=1332`, first: `Pav Bhaji (Regular)`)
  - `GET /api/restaurants/C001` → `404` (curated restaurant cleanly removed)
- **Automated regression suite (`tests/integration`, `mcp-server/tests`, `agent/tests`):**
  - **`51 passed, 37 warnings in 382.07s`** — covers auth, profiles, addresses, commerce API, search/filters, cart & safety rules, order lifecycle, Alembic downgrade/upgrade cycle, dataset import, all 8 MCP tools, and AI agent orchestration.

## 5. Remaining Issues / Notes

- **No Git history initialized:** Consider running `git init` and creating a baseline commit in the future to make rollbacks trivial.
- **Pre-existing non-blocking warnings only:** Alembic `path_separator` deprecation warning and unregistered `@pytest.mark.postgres` marker (both existed prior to the catalogue change).
- **Live local services running:** PostgreSQL 16.15, FastAPI (`http://127.0.0.1:8000`), and Vite (`http://localhost:5173/`).
