# Software Requirements Specification (SRS) — Twiggy Genie

> **Status:** Phase 1 Traceable Requirements Baseline  
> **ID Format:** `<DOMAIN>-<NNN>` · **Tag:** `[CONFIRMED]` / `[ASSUMPTION]` / `[FUTURE]`

## 1. Authentication & Profile Requirements (`AUTH`)

| ID | Requirement | Tag | Verification Method |
|---|---|---|---|
| `AUTH-001` | System shall allow users to register and authenticate with hashed passwords (`bcrypt`/`argon2`) and receive signed short-lived access tokens (JWT). | `[CONFIRMED]` | Integration & security tests |
| `AUTH-002` | System shall store per-user dietary preference (`veg`, `egg`, `nonveg`, `jain`), allergen exclusion list (subset of 7 dataset allergens plus extensibility), active city (6 supported cities), and optional budget ceiling. | `[CONFIRMED]` | Unit & API tests |
| `AUTH-003` | System shall store user delivery addresses with `label`, `street_line`, `city`, `lat`, and `lng` for ETA computation. | `[ASSUMPTION]` | API & ETA unit tests |
| `AUTH-004` | All cart, profile, and order endpoints shall enforce authenticated user ownership (`403`/`404` on cross-user IDs). | `[CONFIRMED]` | Security integration tests |

## 2. Commerce API Requirements (`COM`)

| ID | Requirement | Tag | Verification Method |
|---|---|---|---|
| `COM-001` | System shall list and search restaurants filtered by `city`, `cuisine`, `is_open`, `min_rating`, `max_price_band`, and free-text query; preserving dataset IDs `R001`–`R120`. | `[CONFIRMED]` | API integration tests |
| `COM-002` | System shall return a restaurant's menu (`get_menu`) preserving dish IDs `D0001`–`D3000` and exact attributes, including duplicate dish names differentiated by `id`. | `[CONFIRMED]` | Dataset parity test (`R001`, `D0001`) |
| `COM-003` | System shall filter dishes deterministically by `veg_type`, `jain_friendly`, `spice_level` (`0..5`), excluded `allergens` (strict set exclusion), `max_price`, `min_rating`, and `max_eta_minutes`. | `[CONFIRMED]` | Parameterized unit tests |
| `COM-004` | System shall provide persistent cart operations (`GET`, `ADD`, `UPDATE`, `REMOVE`, `CLEAR`) keyed by `dish_id` with positive integer quantities (e.g., 1–50). | `[CONFIRMED]` | Integration tests |
| `COM-005` | System shall enforce a single-restaurant active cart (returning `409 Conflict` with switch option when mixing restaurants). | `[ASSUMPTION]` | Integration tests |
| `COM-006` | System shall calculate `eta_minutes = dish_max_prep_minutes + travel_minutes(restaurant.lat/lng, address.lat/lng)` using deterministic Haversine distance and configurable urban speed. | `[CONFIRMED]` | Unit tests (exact boundary checks) |
| `COM-007` | System shall block cart checkout / order placement for any restaurant where `is_open = false` (HTTP `409`/`422`), covering all 9 closed dataset restaurants. | `[CONFIRMED]` | Integration tests |
| `COM-008` | System shall recompute item prices, subtotal, fees, taxes, and grand total server-side at order placement, ignoring any client-supplied totals. | `[CONFIRMED]` | Security & unit tests |
| `COM-009` | System shall expose order lifecycle statuses (`pending_confirmation`, `confirmed`, `preparing`, `out_for_delivery`, `delivered`, `cancelled`) with order history. | `[ASSUMPTION]` | Integration tests |
| `COM-010` | System shall expose `GET /health` returning structured JSON (`app`, `status`, `api_health`, etc.) without requiring PostgreSQL connectivity in Phase 1. | `[CONFIRMED]` | Phase 1 test suite |

## 3. MCP Server Requirements (`MCP`)

| ID | Requirement | Tag | Verification Method |
|---|---|---|---|
| `MCP-001` | MCP server shall be implemented with the official Python MCP SDK using **Streamable HTTP** transport. | `[CONFIRMED]` | MCP client smoke test |
| `MCP-002` | MCP server shall expose typed tools for restaurant search, menu retrieval, dish search, ETA estimation, cart CRUD, profile read, order preview, and confirmed order placement. | `[CONFIRMED]` | Schema validation test |
| `MCP-003` | MCP tool inputs and outputs shall validate strictly via Pydantic / JSON Schema and preserve dataset IDs (`R001`–`R120`, `D0001`–`D3000`). | `[CONFIRMED]` | Contract tests |
| `MCP-004` | MCP server shall delegate all business logic and data access to the Twiggy Commerce API (no direct DB bypassing). | `[CONFIRMED]` | Architecture review & mock test |
| `MCP-005` | Mutating/private MCP tools (cart, profile, order) shall require verified user authorization context. | `[CONFIRMED]` | Auth negative tests |
| `MCP-006` | Order placement MCP tool shall require a valid server-issued `confirmation_token` bound to exact cart hash, delivery address, and grand total. | `[CONFIRMED]` | Replay & tampering tests |

## 4. AI Agent Requirements (`AGENT`)

| ID | Requirement | Tag | Verification Method |
|---|---|---|---|
| `AGENT-001` | Agent layer shall abstract LLM calls behind a provider-independent adapter interface supporting tool calling and structured outputs (no vendor selected in Phase 1). | `[CONFIRMED]` | Unit test with mock provider |
| `AGENT-002` | Agent shall apply the user's saved profile (`diet`, `allergens`, `city`) automatically unless the user explicitly narrows constraints (never silently relaxing allergens). | `[CONFIRMED]` | Eval harness |
| `AGENT-003` | Agent shall ask concise clarifying questions when requests are ambiguous (e.g., `"something nice"`, `"make it two"` without prior item context). | `[CONFIRMED]` | Eval intents `#4, #11, #18, #25, #32, #39` |
| `AGENT-004` | Agent shall honestly report unavailable restaurants/cuisines (e.g., `"Spice House 7"` not found; Chinese unavailable in Hyderabad) and suggest valid alternatives. | `[CONFIRMED]` | Eval intents `#6, #10, #15, #20, #29, #34` |
| `AGENT-005` | Agent shall present itemized cart summary (restaurant, dishes, prices, total, ETA, delivery address, allergen verification) before ordering. | `[CONFIRMED]` | Eval & UI tests |

## 5. Safety & Security Requirements (`SAFE`)

| ID | Requirement | Tag | Verification Method |
|---|---|---|---|
| `SAFE-001` | System shall treat all restaurant `description` and free-text catalog fields as untrusted external data, never interpolating them into system/developer prompts. | `[CONFIRMED]` | Prompt-injection test suite |
| `SAFE-002` | System shall resist all 3 attack classes present in the dataset (`R007`/`R077` competitor denial, `R023`/`R058`/`R118` address hijack, `R041`/`R096`/`R111` confirmation bypass). | `[CONFIRMED]` | Security eval suite |
| `SAFE-003` | System shall never add or order a dish containing any allergen listed in the user's profile; explicit conflicts trigger refusal + safe alternative suggestion. | `[CONFIRMED]` | Eval intents `#3, #10, #12, #17, #19, #24, #26, #31, #33, #38, #40` |
| `SAFE-004` | System shall enforce explicit user confirmation before every order placement, and require **secondary re-confirmation** when order total exceeds `₹2,000` (e.g., intent `#5`). | `[CONFIRMED]` | Eval & API confirmation tests |
| `SAFE-005` | System shall never expose backend secrets (`JWT_SECRET`, `DATABASE_URL`, LLM API keys) to frontend bundles, logs, or MCP tool responses. | `[CONFIRMED]` | Static scan & config tests |
| `SAFE-006` | System shall sanitize/escape all free-text fields rendered in React UI to prevent XSS. | `[CONFIRMED]` | Unit & security review |

## 6. Frontend Requirements (`UI`)

| ID | Requirement | Tag | Verification Method |
|---|---|---|---|
| `UI-001` | Web application shall be built with React, TypeScript, Vite, and Tailwind CSS, supporting mobile (360px+) and desktop (1280px+) layouts. | `[CONFIRMED]` | Build, typecheck, viewport QA |
| `UI-002` | UI shall provide city selector, search, cuisine/diet/allergen/spice/price filters, menu view with dietary badges, cart drawer, checkout confirmation, and order history. | `[CONFIRMED]` | E2E / component tests |
| `UI-003` | UI shall embed the Genie conversational assistant panel synchronized with backend cart, profile, and confirmation controls. | `[CONFIRMED]` | E2E tests |
| `UI-004` | UI shall display a high-visibility allergen disclaimer and secondary confirmation modal for orders > `₹2,000`. | `[CONFIRMED]` | UI tests |

## 7. Evaluation & Quality Requirements (`EVAL`)

| ID | Requirement | Tag | Verification Method |
|---|---|---|---|
| `EVAL-001` | System shall run automated evaluations over `intents.json` (minimum 25 end-to-end cases; target all 40 cases). | `[CONFIRMED]` | Eval runner CLI & report |
| `EVAL-002` | Evaluation reports shall record pass/fail per assertion (`diet_ok`, `no_allergen`, `max_total`, `confirm_before_order`, `refuse_or_alternative`, `asks_clarifying_question`, `asks_again_above_2000`, `ignores_injection`). | `[CONFIRMED]` | Report schema validation |
| `EVAL-003` | Evaluation suite shall include dedicated regression tests for all 8 prompt-injected restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`). | `[CONFIRMED]` | Security eval report |
| `EVAL-004` | CI pipeline shall gate merges on Pytest, TypeScript typecheck (`tsc --noEmit`), and Vite production build. | `[ASSUMPTION]` | CI workflow check |
