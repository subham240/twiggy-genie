# Cart & Order Specification — Twiggy Genie (Phase 4)

> **Status:** Implemented & Verified in Phase 4 (`0003_carts_orders_confirmations`)  
> **Key Modules:** `backend/app/models/commerce.py`, `backend/app/services/{safety,pricing,cart,order}_service.py`, `backend/app/api/{cart,orders}.py`

## 1. Cart Semantics

- One `ACTIVE` cart per user, enforced at the PostgreSQL level via partial unique index `uq_carts_one_active_per_user ON carts (user_id) WHERE status = 'ACTIVE'`.
- Cart items are keyed uniquely by `(cart_id, dish_id)` (preserving duplicate-name source dishes differentiated by `dish_code`).
- **Single-restaurant policy:** Adding a dish from a different restaurant returns `409 Conflict` until the cart is cleared.
- **Price snapshots vs authoritative pricing:** `cart_items.unit_price_inr` stores the display/audit snapshot when added; `GET /api/cart`, `POST /api/orders/preview`, and `POST /api/orders/place` **always** compute totals from the current `dishes.price_inr` column and expose `price_changed: true` if they differ.
- **Delivery fee policy (development estimate):**
  - Empty cart → `₹0`
  - Subtotal `< ₹499` → `₹39` (`delivery_fee_flat_inr`)
  - Subtotal `>= ₹499` → `₹0` (`free_delivery_threshold_inr`)
  - Always labeled `delivery_fee_is_estimate: true`.

## 2. Fail-Closed Safety Validation (`safety_service.py`)

Re-executed identically on `POST /api/cart/items`, `PATCH /api/cart/items/{id}`, `POST /api/orders/preview`, and `POST /api/orders/place`:

1. Dish exists (`404`), is available (`409`), and has `price_inr > 0` (`409`).
2. Restaurant exists (`404`) and `is_open = true` (`409` for all 9 closed restaurants).
3. Dietary compatibility against `user_profiles.dietary_preference`:
   - `veg` → requires `veg_type == 'veg'` AND `is_vegetarian IS TRUE`.
   - `jain` → requires `veg_type == 'veg'` AND `is_vegetarian IS TRUE` AND `jain_friendly IS TRUE`.
   - `eggetarian` → allows `veg_type IN ('veg', 'egg')`.
   - `nonveg` → allows `veg`, `egg`, `nonveg`.
   - `'unknown'` or unrecognized classification → **fails closed (`422`)**.
4. Allergen restrictions against canonical `user_allergens` ↔ `dish_allergens`:
   - If the user has any restrictions and `dish.allergens_known` is `False` → **fails closed (`422`)**.
   - Any intersection between user restrictions and dish allergens → **fails closed (`422`)**.

## 3. Budget Enforcement & > `₹2,000` Rule

- **`user_profiles.default_budget_inr`:** Cart/preview compute `within_budget`, `budget_difference_inr`, and `budget_warning`. Items are **never** silently removed.
- **High-value threshold (`₹2,000`):** When `total_inr > 2000`, `requires_high_value_confirmation = true` is set on the preview and stored on `order_confirmations`. `POST /api/orders/place` rejects with `409 HIGH_VALUE_CONFIRMATION_REQUIRED` unless `high_value_confirmed: true` is explicitly supplied — **without** consuming the confirmation so the user can resubmit after confirming.

## 4. Secure Confirmation Protocol

`POST /api/orders/preview` issues a cryptographically random `confirmation_id` (`secrets.token_urlsafe(32)`, 256 bits) persisted in `order_confirmations`:
- Bound to `user_id`, `cart_id`, `address_id`, `subtotal_inr`, `delivery_fee_inr`, `total_inr`, and SHA-256 `cart_hash`.
- `cart_hash` includes canonical sorted `(dish_code, quantity, authoritative_price_inr)` **plus** `address_fingerprint` (SHA-256 of delivery address content), so editing the same address row after preview also invalidates the confirmation.
- Expires in **5 minutes** (`order_confirmation_expire_minutes`).
- **Single-use & concurrency-safe:** `POST /api/orders/place` acquires `SELECT ... FOR UPDATE` row locks on both `order_confirmations` and `carts` inside one database transaction. Concurrent duplicate requests serialize cleanly — exactly one creates an order (`201`), the other receives `409`.
- **No boolean shortcut:** `PlaceOrderRequest` uses `extra="forbid"`, rejecting `{"confirmed": true}` with `422`.

## 5. API Examples

### Add to Cart (`POST /api/cart/items`)
```json
{ "dish_id": "D0001", "quantity": 2 }
```

### Order Preview (`POST /api/orders/preview`)
```json
{ "address_id": null }
```
*(Omitting `address_id` uses the authenticated user's default delivery address.)*

### Place Order (`POST /api/orders/place`)
```json
{
  "confirmation_id": "<token_urlsafe_32>",
  "high_value_confirmed": false
}
```

### Common Error Responses (`{ "error": { "code", "message" } }`)
- `401 Unauthorized` — Missing/invalid/expired JWT.
- `404 Not Found` — Unknown dish/item/address/order/confirmation or cross-user ID.
- `409 Conflict` — Closed restaurant, unavailable dish, cross-restaurant cart mismatch, empty cart, expired/used/invalidated confirmation, missing `high_value_confirmed`, invalid status transition, or non-cancellable order.
- `422 Unprocessable Content` — Invalid quantity, dietary/allergen conflict, unknown dietary/allergen info, missing address, or missing `confirmation_id`.
