# MCP Tool Specification — Twiggy Genie (Phase 5)

> **Server:** `Twiggy Genie MCP Server` (`v0.5.0`)  
> **Endpoint:** `/mcp` (Streamable HTTP, Bearer JWT required)  
> **Tool Count:** Exactly **8** standardized tools. **No tool accepts `user_id`, `price`, or `total`.**

## 1. Tool Summary

| # | Tool Name | Mutates State | Backend Reuse | Description |
|---|---|---|---|---|
| 1 | `search_restaurants` | No | `Restaurant`, `Dish` SQLAlchemy models | PostgreSQL-backed search with city, cuisine, rating, budget, dietary, availability & pagination |
| 2 | `get_menu` | No | `RestaurantRepository`, `DishRepository` | Restaurant menu with conservative dietary/allergen filters & unknown-allergen preservation |
| 3 | `add_to_cart` | Yes | `CartService.add_item` | Adds dish by `dish_id` with full availability, open-restaurant, dietary, allergen & DB price checks |
| 4 | `view_cart` | No | `CartService.get_active_cart` | Returns active cart items, authoritative totals, delivery fee estimate, budget & `> ₹2,000` warnings |
| 5 | `preview_order` | Issues token | `OrderService.preview_order` | Validates cart/address, generates single-use 5-min `confirmation_id`; **does NOT place order** |
| 6 | `place_order` | Yes (Final) | `OrderService.place_order` | Requires valid `confirmation_id` (+ `high_value_confirmed=true` if `> ₹2,000`); concurrency-safe |
| 7 | `track_order` | No | `OrderService.track_order` | Status, items, total, ETA, cancellation eligibility & chronological `order_events` |
| 8 | `cancel_order` | Yes | `OrderService.cancel_order` | Cancels `PLACED`/`ACCEPTED` orders owned by user; blocks later/terminal states |

## 2. Input & Output Highlights

- **`search_restaurants(city, cuisine?, minimum_rating?, maximum_budget?, dietary_preference?, available_only=true, page=1, page_size=20)`** → `SearchRestaurantsOutput` (`items`, `pagination`, `data_trust_notice`; descriptions placed in `untrusted_description`).
- **`get_menu(restaurant_id, dietary_preference?, maximum_price?, spice_level?, exclude_allergens?, page=1, page_size=25)`** → `GetMenuOutput` (`restaurant_*`, `untrusted_description`, `items`, `pagination`, `data_trust_notice`, `allergen_disclaimer`).
- **`add_to_cart(dish_id, quantity=1)`** → `CartOutput`.
- **`view_cart()`** → `CartOutput`.
- **`preview_order(address_id)`** → `PreviewOrderOutput` (`confirmation_id`, `expires_at`, totals, ETA, address snapshot, budget, `requires_high_value_confirmation`).
- **`place_order(confirmation_id, high_value_confirmed=false)`** → `PlaceOrderOutput` (`order_number`, `status`, totals, items, `eta_minutes`, `is_cancellable`).
- **`track_order(order_id)`** → `TrackOrderOutput` (`status`, `events`, `tracking_note`, `is_cancellable`).
- **`cancel_order(order_id, cancellation_reason?)`** → `CancelOrderOutput`.

All 8 tools emit typed Pydantic `inputSchema` and `outputSchema` verified via `ClientSession.list_tools()`.
