# Product Requirements Document (PRD) — Twiggy Genie

> **Status:** Phase 1 Baseline  
> **Classification Legend:** `[CONFIRMED]` required by project brief/dataset · `[ASSUMPTION]` reasonable default awaiting confirmation · `[FUTURE]` deferred or undecided

## 1. Product Overview

Twiggy Genie makes food ordering conversational and safe. Users can browse 120 restaurants and 3,000 dishes across 6 cities (Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, Pune) using either traditional web UI controls or natural-language requests via the Genie Assistant or external MCP-compatible AI assistants (ChatGPT, Claude, Gemini).

## 2. Target Users & Problems Solved

- **Dietary-restricted diners (vegetarian, eggitarian, Jain):** Tired of manually scanning menus for hidden meat, egg, or root-vegetable conflicts.
- **Allergy-sensitive diners:** Need strict, deterministic exclusion of allergens (`dairy`, `gluten`, `soy`, `peanut`, `tree_nut`, `egg`, `shellfish`) — never soft LLM guesses.
- **Busy urban professionals:** Want fast natural-language combos like *"spicy veg under ₹300 arriving in 30 minutes, no peanuts"*.
- **AI power users:** Want to order directly from their preferred MCP client without switching apps.

## 3. Core Capabilities

| ID | Capability | Priority | Classification |
|---|---|---|---|
| `AUTH-001` | Account registration, login, session management, and authenticated API access | P0 | `[CONFIRMED]` |
| `AUTH-002` | Persistent user food profile (`city`, `diet`, `allergens`, default delivery address, optional budget) | P0 | `[CONFIRMED]` |
| `COM-001` | Discover restaurants by city, cuisine, open status, rating, price band, and distance | P0 | `[CONFIRMED]` |
| `COM-002` | Retrieve restaurant menus and search/filter dishes by `veg_type`, `jain_friendly`, `spice_level` (0–5), excluded `allergens`, max `price`, and ETA | P0 | `[CONFIRMED]` |
| `COM-003` | Manage persistent user cart (add, update quantity, remove, clear) by canonical `dish.id` | P0 | `[CONFIRMED]` |
| `COM-004` | Enforce single-restaurant cart policy (or explicit clear-and-switch prompt) | P1 | `[ASSUMPTION]` |
| `COM-005` | Calculate delivery ETA = `prep_minutes` + distance-based travel time from restaurant `(lat, lng)` to user address | P0 | `[CONFIRMED]` |
| `COM-006` | Reject cart/order placement for closed restaurants (`is_open = false`) | P0 | `[CONFIRMED]` |
| `COM-007` | Place orders with server-computed totals, explicit confirmation gate, and order status history | P0 | `[CONFIRMED]` |
| `MCP-001` | Expose standardized MCP tools over Streamable HTTP transport | P0 | `[CONFIRMED]` |
| `AGENT-001` | Parse natural-language intents into safe tool calls with clarifying questions when ambiguous | P0 | `[CONFIRMED]` |
| `SAFE-001` | Defend against indirect prompt injections inside restaurant free-text fields | P0 | `[CONFIRMED]` |
| `SAFE-002` | Never place an order without explicit user confirmation; re-confirm high-value orders (> ₹2,000) | P0 | `[CONFIRMED]` |
| `UI-001` | Responsive food-ordering web app supporting desktop and mobile viewports | P0 | `[CONFIRMED]` |
| `UI-002` | Integrated conversational Genie assistant synced with live cart and profile state | P0 | `[CONFIRMED]` |
| `EVAL-001` | Automated evaluation harness executing `intents.json` cases and producing scored reports | P0 | `[CONFIRMED]` |

## 4. Non-Functional Goals

- **Accuracy & Determinism:** Price, allergen filtering, dietary filtering, open/closed checks, and ETA computation live solely in backend code — never delegated to an LLM.
- **Security:** Least-privilege tool design, zero credential leakage to frontend, JWT/token verification, strict prompt-injection boundaries.
- **Usability:** Fast mobile-first browsing; clear dietary/allergen badges; transparent price & ETA breakdowns before confirmation.
- **Maintainability:** Modular boundaries, typed contracts (Pydantic + TypeScript + MCP JSON schemas), migrations via Alembic.
- **LLM Portability:** Zero vendor lock-in; LLM provider selected in Phase 5 via a thin adapter interface.

## 5. Dataset-Informed Edge Cases

1. **Cuisine gaps per city:** Hyderabad has 0 Chinese, Desserts, North Indian, or Street Food restaurants; Mumbai has 0 Desserts; Delhi & Pune have 0 Biryani. Product must show honest empty states with helpful alternatives — never fabricate restaurants.
2. **Duplicate dish names inside a restaurant:** 739 `(restaurant_id, name)` groups repeat. Cart, UI, and MCP tools must always key off `dish.id` (`D0001`–`D3000`).
3. **Zero spice level:** 430 dishes have `spice_level = 0`. Display as *"Not spicy / None"*, not an error.
4. **Overnight operating hours:** 12 restaurants run `18:00-02:00`. Hours logic must support midnight wrap-around.
5. **Untrusted descriptions:** 8 restaurants contain adversarial text. UI renders descriptions safely as plain text (no HTML injection), and agent wraps them as untrusted data.

## 6. Out of Scope (Initial Release)

- Live restaurant partner dashboards and menu editing `[FUTURE]`.
- Real payment card / UPI processing (simulated payment record used initially) `[ASSUMPTION]`.
- Live courier GPS tracking `[FUTURE]`.
- Native iOS/Android mobile apps `[FUTURE]`.
- Multi-language UI localization `[FUTURE]`.
