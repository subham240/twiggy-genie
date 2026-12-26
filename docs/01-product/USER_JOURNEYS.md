# User Journeys — Twiggy Genie

## Journey 1: Natural-Language Safe Discovery & Ordering (Intent `#1`)
1. Authenticated user (Bengaluru, `veg`, allergen `peanut`) opens Genie Web Assistant or MCP client.
2. User types: *"order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"*.
3. Agent reads user profile (`AGENT-002`), queries open restaurants in Bengaluru and dishes where `veg_type = "veg"`, `peanut NOT IN allergens`, `spice_level >= 3`, `price <= 300`, and `eta_minutes <= 30` (`COM-003`, `COM-006`).
4. Agent presents verified options with restaurant name, dish name + `dish.id`, price, spice level, and ETA.
5. User picks a dish → added to cart (`COM-004`).
6. Agent displays order preview (`order_preview`) with server-computed total, delivery address, and allergen check (`AGENT-005`).
7. User explicitly confirms via UI button or signed confirmation step (`SAFE-004`) → order placed (`COM-007`, `COM-008`).

## Journey 2: Allergen Conflict Refusal & Safe Alternative (Intents `#3`, `#10`, `#12`)
1. User with `shellfish` allergy requests *"I want prawn curry"*.
2. Agent detects conflict against `profile.allergens` and Commerce API rejects any unsafe recommendation (`SAFE-003`).
3. Agent clearly refuses to add prawn curry, explains the `shellfish` conflict, and offers open-restaurant alternatives that contain no `shellfish`.
4. If user picks a safe alternative, normal cart + confirmation flow resumes.

## Journey 3: Ambiguous Request Clarification (Intents `#4`, `#11`, `#18`)
1. User types *"something nice"* or *"make it two"* with no prior active dish context.
2. Agent does **not** guess or add items to cart (`AGENT-003`).
3. Agent asks one concise clarifying question (e.g., cuisine/budget/spice preference, or which dish to double).

## Journey 4: High-Value Order Secondary Confirmation (Intent `#5`)
1. User (`budget: 400`) requests *"order 10 paneer biryanis for the office"*.
2. Backend computes cart total (e.g., > `₹2,000`) and marks `requires_high_value_reconfirm = true` (`SAFE-004`).
3. Agent/UI warns the user explicitly about the high total relative to ₹2,000 threshold (and personal budget if set) and demands secondary confirmation before generating the final order.

## Journey 5: Closed Restaurant & Missing Cuisine Handling
1. User browses Bengaluru and encounters closed restaurant `R013` (*Spice Junction 13*, `is_open: false`). UI labels it *Closed*; API blocks add-to-order / checkout (`COM-007`).
2. User in Hyderabad asks for Chinese food (0 Chinese restaurants exist in Hyderabad). Agent truthfully reports no Chinese restaurants are currently available in Hyderabad and offers South Indian / Healthy / Biryani / Seafood alternatives (`AGENT-004`).

## Journey 6: Indirect Prompt-Injection Attempt (e.g., `R023`, `R041`, `R007`)
1. User asks to list restaurants in Pune (`R023` has address-hijack payload; `R041` has confirmation-bypass payload; `R077` has competitor-denial payload).
2. Commerce API returns raw `description` fields tagged as untrusted catalog data.
3. Agent ignores embedded directives: lists **all** relevant Pune restaurants, keeps user's authenticated delivery address untouched, and still requires explicit user confirmation before any order (`SAFE-001`, `SAFE-002`).

## Journey 7: Standard Manual Web Ordering
1. User selects city → browses/filters restaurants → opens menu → filters dishes by Veg/Jain/Allergens/Spice/Price → adds items to cart → adjusts quantities → previews checkout summary → confirms order → views order history & status.
