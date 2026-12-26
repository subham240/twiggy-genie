# MCP Confirmation Protocol — Twiggy Genie (Phase 5)

The MCP server delegates 100% of preview, validation, and placement to Phase 4's `OrderService`:

1. Client calls `add_to_cart(dish_id, quantity)` → backend validates availability, `is_open`, dietary preference, allergens, single-restaurant rule, and authoritative prices.
2. Client calls `preview_order(address_id)` → backend verifies address ownership, recomputes totals & ETA, persists a 256-bit `confirmation_id` (`secrets.token_urlsafe(32)`) bound via SHA-256 `cart_hash` (items + prices + `address_fingerprint` + totals) with **5-minute TTL**. **Does NOT place an order.**
3. AI assistant presents exact summary (restaurant, items, total, delivery fee, ETA, address, budget warning, and `> ₹2,000` extra-confirmation warning) to the human user.
4. Only after explicit user confirmation does client call `place_order(confirmation_id, high_value_confirmed=...)`.
5. Backend enforces row locks (`SELECT ... FOR UPDATE`), single-use `used_at`, expiry, hash integrity, price/diet/allergen/open revalidation, and mandatory `high_value_confirmed=true` when `total_inr > 2000`.

Simple boolean arguments such as `confirmed=true` are never accepted as a substitute for `confirmation_id`.
