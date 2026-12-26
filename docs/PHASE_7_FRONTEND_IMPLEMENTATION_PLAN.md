# Twiggy Genie — Phase 7 Frontend Implementation Plan

**Identity:** Twiggy Genie — *Your Food. Your Genie. Your Way.*  
**Creative Direction:** **Culinary Luxury × Intelligent Futurism**  
**Stack:** React 19 · TypeScript 5.7 · Vite 6.2 · Tailwind CSS v4 (zero heavy UI libraries; custom accessible primitives)  
**Target Directory:** `apps/genie-web/`

---

## 1. Design Reference Synthesis (Inspiration, Not Duplication)

- **Uber Eats / Deliveroo + Baymard UX Research:**
  - Immediate city/location selector & hero search right at entry.
  - Upfront decision metrics on cards (`rating`, `cuisine`, `price_band`, `open_hours`, `ETA`).
  - Editorial restaurant showcases paired with dense, filterable grids underneath.
  - Sticky/clear menu navigation, explicit dietary (`veg`/`egg`/`nonveg`/`jain`) and allergen flags (never inferring safety from dish names).
- **Linear:**
  - Ultra-crisp hairlines (`1px` subtle borders), refined charcoal dark mode, tight tabular numerals (`tabular-nums`), disciplined micro-interactions, spacious calm surfaces.
- **Stripe:**
  - Confident editorial typography hierarchy, soft restrained warm radial gradients on key highlights, polished component elevation, transparent technical trust cues (Genie tool-execution timeline).

## 2. Original Visual System

- **Light palette:** Warm ivory canvas (`#FAF7F2`), crisp elevated porcelain surface (`#FFFFFF`), deep espresso ink (`#171412`), muted stone secondary (`#665E57`), burnt coral-orange primary (`#D94E28`), fresh herb green accent (`#1F7A4D`), subtle amber warning (`#B45309`).
- **Dark palette:** Deep charcoal canvas (`#0F0E0D`), elevated obsidian card (`#191715`), soft cream ink (`#F5EFE6`), restrained coral (`#F0643D`) & sage (`#38B073`) accents, crisp `1px` borders (`rgba(255,255,255,0.08)`).
- **Typography:** Editorial serif display (`Fraunces` with Georgia fallback) + geometric clean sans (`Plus Jakarta Sans` / system fallback) + monospace for IDs/amounts (`JetBrains Mono` / ui-monospace).
- **Bespoke local photography:** 9 custom editorial culinary images stored locally under `apps/genie-web/public/images/` (zero broken external CDN links).

## 3. Client Architecture & Zero-Dependency Routing

Uses a lightweight, type-safe History API router (`src/app/router.tsx`) — **zero extra router dependencies** — supporting:

| Route | Auth | Purpose |
| --- | :---: | --- |
| `/` | Public | Editorial landing page (hero, live featured restaurants from API, cuisines, how Genie + MCP work) |
| `/login` | Public | JWT login with validation, show/hide password, demo-friendly UX |
| `/register` | Public | Account registration + auto-login |
| `/explore` | Auth / Public browse | Full restaurant & dish discovery (6 cities, 8 cuisines, diet, allergen, price, rating, spice, ETA, sort, pagination) |
| `/restaurants/:id` | Auth / Public browse | Editorial restaurant detail, untrusted-description badge, menu search, dietary filter, add-to-cart |
| `/genie` | Protected | Signature 3-pane Genie AI workspace (history sidebar, SSE streaming chat + live MCP tool timeline, persistent live cart) |
| `/checkout` | Protected | Delivery address selection, server order preview, explicit confirmation (`> ₹2,000` extra checkbox), honest payment-simulator label |
| `/orders` | Protected | Active & historical orders, visual lifecycle tracker (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`), refresh, advance simulator (dev), cancel |
| `/profile` | Protected | User info, dietary preference (`veg`/`nonveg`/`jain`/`eggetarian`), 7 canonical allergen restrictions, INR budget, full CRUD delivery addresses |

## 4. Exact Backend Contract Alignment (Zero Invented Endpoints)

- Auth: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- Profile/Prefs: `GET/PUT /api/users/me/profile`, `GET/PUT /api/users/me/allergens`, `GET/POST/PUT/DELETE /api/users/me/addresses`, `PATCH /api/users/me/addresses/{id}/default`
- Catalog: `GET /api/restaurants`, `GET /api/restaurants/{id}`, `GET /api/restaurants/{id}/menu`, `GET /api/dishes`
- Cart: `GET/DELETE /api/cart`, `POST /api/cart/items`, `PATCH/DELETE /api/cart/items/{id}`
- Orders: `POST /api/orders/preview`, `POST /api/orders/place`, `GET /api/orders`, `GET /api/orders/{id}`, `GET /api/orders/{id}/track`, `POST /api/orders/{id}/advance`, `POST /api/orders/{id}/cancel`
- Genie Agent: `GET /api/agent/status`, `GET/POST /api/agent/conversations`, `GET/DELETE /api/agent/conversations/{id}`, `POST /api/agent/chat`, `POST /api/agent/chat/stream` (SSE: `status`, `text_delta`, `tool_call`, `tool_result`, `warning`, `error`, `done`)

### Honest Missing Backend Capabilities (Documented, Not Faked)
1. **No public `GET /api/allergens` catalogue endpoint:** UI uses the verified 7 canonical dataset allergen codes (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`) while persisting through `PUT /api/users/me/allergens`.
2. **No payment gateway:** Checkout clearly labels orders as simulated development orders (no online charge).
3. **No live driver GPS/WebSocket:** Order tracking shows honest deterministic simulator status & refresh control.
4. **No `remove_from_cart` MCP tool:** Cart drawer uses real REST `DELETE /api/cart/items/{item_id}`.

## 5. Milestones & Visual Verification

1. **M1:** Design system (`index.css`, tokens, dark mode), brand logo/favicon, UI primitives, router, API client, auth context.
2. **M2:** Editorial landing page + Login/Register.
3. **M3:** Restaurant & Dish discovery + Restaurant detail & menu.
4. **M4:** Persistent live cart drawer + Checkout + strict `> ₹2,000` confirmation workflow.
5. **M5:** Signature Genie AI streaming SSE workspace with live MCP tool-execution timeline.
6. **M6:** Orders lifecycle tracker + Profile, Addresses, Diet, Allergens & Budget.
7. **M7:** Visual QA via real browser (desktop/tablet/mobile screenshots), `tsc --noEmit`, `vite build`, `21st/check` review, and full backend + MCP regression tests.
