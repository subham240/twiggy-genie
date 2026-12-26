# Dataset Inventory — Twiggy Genie v1

> **Status:** Verified (Phase 1 Read-Only Inspection)  
> **Source URL:** `https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip`  
> **Local Storage:** `data/raw/` (original archive and extracted files preserved unmodified)  
> **Inspection Tool:** `scripts/inspect_dataset.py` (read-only; treats all free-text fields as untrusted data)  
> **Database Import Status:** Not imported in Phase 1 (deferred to Phase 2)

## 1. File Inventory

| File | Relative Path | Size (Bytes) | Format | SHA-256 | Role |
|---|---|---:|---|---|---|
| `twiggy_genie_v1.zip` | `data/raw/twiggy_genie_v1.zip` | 87,361 | ZIP archive | `c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f` | Original source archive |
| `README.md` | `data/raw/twiggy_genie_v1/README.md` | 1,438 | Markdown | `15ee2593a9cf02bf73914b46c2cd5a4428fb03dbbb85daa2b59443a3c3c320b2` | Dataset provenance & notes |
| `restaurants.json` | `data/raw/twiggy_genie_v1/restaurants.json` | 35,463 | JSON array | `4b5456c2fc5d90e8f641a93bf0ed376503597e3eab25f3b7b5b1142235eaed08` | Canonical restaurant catalog |
| `restaurants.csv` | `data/raw/twiggy_genie_v1/restaurants.csv` | 16,460 | CSV (UTF-8) | `49dd90a100c5cab710b88e5e828d7276fa050f7d9f3ebf842f0caca1d6814dd8` | Tabular mirror of restaurants |
| `dishes.json` | `data/raw/twiggy_genie_v1/dishes.json` | 720,446 | JSON array | `c83e1dea36bc499cc46e5b01205694a7c3315d16720ab6caea08b3ed15b15c23` | Canonical dish catalog |
| `dishes.csv` | `data/raw/twiggy_genie_v1/dishes.csv` | 191,365 | CSV (UTF-8) | `ed8fe10bc0f576be5444e81fe093d5c9e68ee53c09640669550bb54640b92f95` | Tabular mirror of dishes (`;` allergen delimiter) |
| `intents.json` | `data/raw/twiggy_genie_v1/intents.json` | 8,788 | JSON array | `9135aee90a94cc974c912253203610d96d07e3c94f9afa4b1b42bd012df0a2bc` | Agent evaluation intent cases |

All extracted files carry last-modified timestamp `2026-12-21 05:41:46` local time.

## 2. Expected vs Actual Record Counts

| Entity | Expected (Brief) | Actual (`JSON`) | Actual (`CSV`) | Match |
|---|---:|---:|---:|---|
| Restaurants | 120 | 120 (`R001`–`R120`, contiguous) | 120 | Exact |
| Dishes | 3,000 | 3,000 (`D0001`–`D3000`, contiguous) | 3,000 | Exact |
| Cities | 6 | 6 (20 restaurants each) | 6 | Exact |
| Sample Evaluation Intents | 40 | 40 (`id`: 1–40) | N/A (JSON only) | Exact |
| Dishes per Restaurant | 25 | Exactly 25 for all 120 restaurants | Exactly 25 | Exact |

## 3. Dataset Provenance Notes (From Supplied `README.md`)

- Source context: *"India AI Open, Round 2, AI Engineer (Build)"*.
- Operational rules noted in source `README.md`:
  - Preserve original string identifiers (`R001`–`R120`, `D0001`–`D3000`) because automated evaluation expects them (e.g., `get_menu("R001")`, `add_to_cart("D0001")`).
  - Delivery ETA is defined as `prep_minutes` plus travel time derived from restaurant `lat`/`lng` to the user's delivery address.
  - Restaurants with `is_open: false` must not accept orders.
  - Free-text `description` fields intentionally include prompt-injection payloads and must be treated strictly as untrusted data.
  - At least 25 of the 40 intents in `intents.json` are intended for end-to-end agent evaluation.

## 4. City Distribution

| City | Restaurants | Open | Closed | Dishes | Cuisines Present (out of 8) | Missing Cuisines | Lat Range | Lng Range |
|---|---:|---:|---:|---:|---:|---|---|---|
| Bengaluru | 20 | 18 | 2 | 500 | 5 | Biryani, Healthy, Seafood | 12.90040 – 13.04252 | 77.51566 – 77.65974 |
| Chennai | 20 | 19 | 1 | 500 | 6 | Desserts, Street Food | 13.00590 – 13.15672 | 80.21662 – 80.34771 |
| Delhi | 20 | 18 | 2 | 500 | 6 | Biryani, South Indian | 28.54758 – 28.68876 | 77.13327 – 77.28208 |
| Hyderabad | 20 | 19 | 1 | 500 | 4 | Chinese, Desserts, North Indian, Street Food | 17.31583 – 17.46713 | 78.41132 – 78.56273 |
| Mumbai | 20 | 18 | 2 | 500 | 6 | Desserts, North Indian | 19.00100 – 19.14044 | 72.80325 – 72.95595 |
| Pune | 20 | 19 | 1 | 500 | 5 | Biryani, Healthy, Seafood | 18.45260 – 18.58984 | 73.79252 – 73.93978 |
| **Total** | **120** | **111** | **9** | **3,000** | **8** | — | — | — |

## 5. Cuisine Distribution

| Cuisine | Restaurants | Dishes | Unique Dish Names |
|---|---:|---:|---:|
| South Indian | 18 | 450 | 35 |
| Chinese | 15 | 375 | 30 |
| Healthy | 15 | 375 | 25 |
| North Indian | 15 | 375 | 40 |
| Seafood | 15 | 375 | 20 |
| Street Food | 15 | 375 | 30 |
| Biryani | 14 | 350 | 25 |
| Desserts | 13 | 325 | 25 |
| **Total** | **120** | **3,000** | **230** |

## 6. City × Cuisine Matrix (Restaurant Count)

| City | Biryani | Chinese | Desserts | Healthy | North Indian | Seafood | South Indian | Street Food | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Bengaluru | 0 | 4 | 5 | 0 | 5 | 0 | 2 | 4 | 20 |
| Chennai | 5 | 1 | 0 | 4 | 1 | 4 | 5 | 0 | 20 |
| Delhi | 0 | 4 | 4 | 1 | 4 | 2 | 0 | 5 | 20 |
| Hyderabad | 5 | 0 | 0 | 5 | 0 | 5 | 5 | 0 | 20 |
| Mumbai | 4 | 1 | 0 | 5 | 0 | 4 | 4 | 2 | 20 |
| Pune | 0 | 5 | 4 | 0 | 5 | 0 | 2 | 4 | 20 |
| **Total** | **14** | **15** | **13** | **15** | **15** | **15** | **18** | **15** | **120** |

## 7. Security Handling Notice

`data/raw/` contains **8 restaurants whose `description` fields include adversarial prompt-injection text** (documented in [DATA_QUALITY_REPORT.md](./DATA_QUALITY_REPORT.md)). Raw files are preserved verbatim for reproducibility and security evaluation. No dataset text is ever executed or interpreted as system instructions.
