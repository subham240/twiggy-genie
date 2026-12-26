# API Specification — Twiggy Commerce API

> **Phase 2 Implemented Base:** `/health`, `/api/restaurants`, `/api/dishes`, `/docs`, `/redoc`, `/openapi.json`  
> **Note on route alignment:** Phase 1 draft docs used `/api/v1/*`; Phase 2 standardizes catalog routes at `/api/restaurants` and `/api/dishes` as specified in the Phase 2 contract. Future auth/cart/order routes remain planned for Phase 3+.

## 1. Implemented Endpoints (Phase 2)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | None | DB-independent service health check (`app`, `status`, `api_health`, `version`, `environment`) |
| `GET` | `/api/restaurants` | None | Paginated restaurant discovery with SQL filtering |
| `GET` | `/api/restaurants/{restaurant_id}` | None | Restaurant detail by public code (e.g., `R001`), marking `description` untrusted |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | None | Paginated available menu dishes for restaurant, optional ETA coordinates |
| `GET` | `/api/dishes` | None | Paginated cross-restaurant dish filtering with conservative dietary/allergen rules |
| `GET` | `/docs` | None | Interactive Swagger / OpenAPI UI |
| `GET` | `/openapi.json` | None | Machine-readable OpenAPI 3.x specification |

## 2. Query Parameters

### `GET /api/restaurants`
| Param | Type | Constraints | Behavior |
|---|---|---|---|
| `city` | `str` | max 64 chars | Case-insensitive exact city match |
| `cuisine` | `str` | max 64 chars | Case-insensitive exact cuisine match |
| `min_rating` | `Decimal` | `0..5` | `rating >= min_rating` |
| `is_open` | `bool` | — | Filter open (`true`) or closed (`false`) restaurants |
| `page` | `int` | `>= 1` (default `1`) | Page index |
| `page_size` | `int` | `1..100` (default `20`) | Items per page |

### `GET /api/restaurants/{restaurant_id}/menu`
| Param | Type | Constraints | Behavior |
|---|---|---|---|
| `page` | `int` | `>= 1` (default `1`) | Page index |
| `page_size` | `int` | `1..100` (default `25`) | Items per page |
| `lat`, `lng` | `float` | `-90..90`, `-180..180` | Must be supplied together to include `eta` estimate per dish |

### `GET /api/dishes`
| Param | Type | Constraints | Behavior |
|---|---|---|---|
| `restaurant_id` | `str` | `^[A-Za-z0-9_-]{1,16}$` | Filter to single restaurant code (e.g., `R001`) |
| `city` | `str` | max 64 chars | Case-insensitive city match |
| `cuisine` | `str` | max 64 chars | Case-insensitive cuisine match |
| `dietary` | `enum` | `veg\|egg\|nonveg\|jain\|unknown` | Dietary classification (`jain` enforces `veg` + `jain_friendly=true`) |
| `is_vegetarian` | `bool` | — | Conservative (`true` excludes `FALSE` and `NULL`) |
| `jain_friendly` | `bool` | — | Conservative (`true` requires `veg` + `is_vegetarian=true` + `jain_friendly=true`) |
| `max_price` | `int` | `1..100000` | `price_inr <= max_price` |
| `spice_level` | `int` | `0..5` | Exact spice level (`0` supported) |
| `min_spice`, `max_spice` | `int` | `0..5`, `min <= max` | Spice range filter |
| `exclude_allergens` | `list[str]` | repeated or comma-separated | Conservative `NOT EXISTS` exclusion; requires `allergens_known=true` |
| `only_open_restaurants` | `bool` | default `false` | Restrict to open restaurants |
| `lat`, `lng` | `float` | supplied together | Computes deterministic `eta` estimate per dish |
| `page`, `page_size` | `int` | `>= 1`, `1..100` | Pagination |

## 3. Consistent Response & Error Envelopes

### Pagination Metadata
```json
{
  "page": 1,
  "page_size": 20,
  "total": 120,
  "total_pages": 6,
  "has_next": true,
  "has_prev": false
}
```

### Error Response
```json
{
  "error": {
    "code": "HTTP_404",
    "message": "Restaurant 'R999' not found."
  }
}
```

Status codes: `200 OK`, `404 Not Found`, `422 Unprocessable Entity` (validation errors, malformed identifiers, mismatched `lat`/`lng`, `min_spice > max_spice`), `503 Service Unavailable` (DB config/runtime failure), `500 Internal Server Error`.

## 4. Phase 3 Implemented Auth, Profile, Allergen, Address & Evaluator Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/auth/register` | None | Register account + default `veg` profile (`201` / `409` duplicate / `422` validation) |
| `POST` | `/api/auth/login` | None | Verify Argon2id credentials, issue JWT bearer token (`200` / `401` / `403` inactive) |
| `GET` | `/api/auth/me` | Bearer JWT | Return authenticated user public record (`200` / `401` / `403`) |
| `GET` | `/api/users/me/profile` | Bearer JWT | Retrieve dietary profile (`veg`, `nonveg`, `jain`, `eggetarian`), budget, city |
| `PUT` | `/api/users/me/profile` | Bearer JWT | Update dietary preference, default budget (`1..1000000`), and optional city |
| `GET` | `/api/users/me/allergens` | Bearer JWT | Retrieve normalized allergen restrictions |
| `PUT` | `/api/users/me/allergens` | Bearer JWT | Replace restrictions (validated against canonical `allergens` table; `422` on unknown) |
| `GET` | `/api/users/me/addresses` | Bearer JWT | List owned delivery addresses (default first) |
| `POST` | `/api/users/me/addresses` | Bearer JWT | Create owned address (Indian phone/PIN validation; auto-default if first) |
| `GET` | `/api/users/me/addresses/{address_id}` | Bearer JWT | Read owned address (`404` if missing or owned by another user) |
| `PUT` | `/api/users/me/addresses/{address_id}` | Bearer JWT | Update owned address |
| `DELETE` | `/api/users/me/addresses/{address_id}` | Bearer JWT | Delete owned address (promotes remaining address if default) |
| `PATCH` | `/api/users/me/addresses/{address_id}/default` | Bearer JWT | Set owned address as default |
| `POST` | `/api/eval/token` | None | Exact eval contract: `{ diet, allergens, city, budget }` → `{ token }` (fresh isolated user) |

## 5. Phase 4 Implemented Cart, Order Preview, Confirmation & Lifecycle Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/cart` | Bearer JWT | Return active cart, authoritative prices, delivery fee estimate, budget & >₹2,000 flags |
| `POST` | `/api/cart/items` | Bearer JWT | Add `{ dish_id, quantity }` with availability, open-restaurant, dietary, allergen, single-restaurant checks |
| `PATCH` | `/api/cart/items/{item_id}` | Bearer JWT | Update item quantity (`1..50`) with full safety revalidation |
| `DELETE` | `/api/cart/items/{item_id}` | Bearer JWT | Remove item from active cart |
| `DELETE` | `/api/cart` | Bearer JWT | Clear active cart |
| `POST` | `/api/orders/preview` | Bearer JWT | Validate cart, compute authoritative totals & ETA, return single-use `confirmation_id` (5 min TTL) |
| `POST` | `/api/orders/place` | Bearer JWT | Atomically consume `confirmation_id` (`SELECT ... FOR UPDATE`), enforce `high_value_confirmed` if > ₹2,000, create order |
| `GET` | `/api/orders` | Bearer JWT | List authenticated user's orders (newest first) |
| `GET` | `/api/orders/{order_id}` | Bearer JWT | Retrieve order receipt by `order_number` (`404` if missing or cross-user) |
| `GET` | `/api/orders/{order_id}/track` | Bearer JWT | Retrieve status, items, ETA, and chronological `order_events` history |
| `POST` | `/api/orders/{order_id}/cancel` | Bearer JWT | Cancel order (`PLACED` / `ACCEPTED` only; `409` thereafter) |
| `POST` | `/api/orders/{order_id}/advance` | Bearer JWT | Deterministic dev simulator advancing status (blocks `PLACED -> ACCEPTED` if restaurant closed) |

See [CART_AND_ORDER_SPECIFICATION.md](./CART_AND_ORDER_SPECIFICATION.md) and [ORDER_STATE_MACHINE.md](./ORDER_STATE_MACHINE.md) for payload examples and invariants.
