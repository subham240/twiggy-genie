# User Profile & Allergen Specification — Twiggy Genie (Phase 3)

> **Status:** Implemented & Verified in Phase 3 (`backend/app/api/users.py`, `backend/app/services/user_service.py`)

## 1. Supported Dietary Preferences

Per the Phase 3 evaluator contract, `user_profiles.dietary_preference` strictly validates against:

| Profile Value | Catalog Compatibility Rule (Used in Phase 4+ Cart/Search) |
|---|---|
| `veg` | Allows `dishes.veg_type == 'veg'` only |
| `eggetarian` | Allows `dishes.veg_type IN ('veg', 'egg')` |
| `jain` | Allows `dishes.veg_type == 'veg' AND jain_friendly IS TRUE` |
| `nonveg` | Allows `dishes.veg_type IN ('veg', 'egg', 'nonveg')` |

> **Doc alignment note:** Earlier Phase 1 product notes referenced `"egg"` alongside `"veg"`/`"nonveg"`/`"jain"`. The canonical **user profile & evaluator** enum is `veg`, `nonveg`, `jain`, `eggetarian`, while the raw **dataset dish** column `dishes.veg_type` remains `veg`, `egg`, `nonveg`, `unknown`.

## 2. Profile Fields & Validation

- `dietary_preference`: required enum (`veg | nonveg | jain | eggetarian`). Default on registration: `veg`.
- `default_budget_inr`: optional integer (`1` to `1,000,000`). Negative, zero, or unreasonable values return `422`.
- `city`: optional non-empty string (max 64 chars). Accepts any valid city string (not restricted to the 6 catalog cities — supports evaluator inputs such as `"Brahmapur"`).

## 3. Allergen Preference Semantics (`user_allergens`)

- Reuses the canonical Phase 2 `allergens` table (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`) via the `user_allergens` join table (zero duplicate allergen name strings).
- `PUT /api/users/me/allergens` accepts `{ "allergens": [...] }`:
  - Normalizes tokens to lowercase snake_case and deduplicates cleanly.
  - Validates every code against `allergens`. Any unknown code returns `422` listing the unrecognized code(s) — never silently ignored or treated as safe.
  - Replaces the user's links transactionally without affecting other users.

## 4. Endpoints

| Method | Path | Auth | Response |
|---|---|---|---|
| `GET` | `/api/users/me/profile` | Bearer JWT | `UserProfileResponse` (`id`, `dietary_preference`, `default_budget_inr`, `city`, timestamps) |
| `PUT` | `/api/users/me/profile` | Bearer JWT | Updated `UserProfileResponse` |
| `GET` | `/api/users/me/allergens` | Bearer JWT | `{ "allergens": [...], "details": [{ "code", "display_name" }] }` |
| `PUT` | `/api/users/me/allergens` | Bearer JWT | Updated allergen list & details |
