# UI/UX Specification — Genie Web Application

> **Path:** `apps/genie-web/`  
> **Stack:** React · TypeScript · Vite · Tailwind CSS  
> **Phase 1 Status:** Minimal clean layout & responsive baseline shell only (no fake interactive ordering flows yet). Full UI arrives in **Phase 4** (assistant panel in **Phase 5**).

## 1. Design Goals

- **Clarity & Trust:** Dietary markers (`Veg`, `Egg`, `Non-Veg`, `Jain`), allergen tags, spice level (`0`–`5`), open/closed badges, and price/ETA breakdowns are unmistakable at a glance.
- **Responsive Mobile-First Layout:** Seamless experience from `360px` mobile screens to `1280px+` desktop displays (`UI-001`).
- **Safe Conversational Integration:** Genie assistant sits cleanly beside/over catalog views without hiding manual browsing controls (`UI-003`).
- **Accessibility:** Semantic HTML, keyboard-navigable controls, sufficient contrast, non-color-only status labels (e.g., text + badge for veg/egg/non-veg and allergens).

## 2. Planned Information Architecture (Phase 4–5)

| Route / View | Purpose | Key Elements | Req ID |
|---|---|---|---|
| `/` (Discover) | Browse restaurants by city | City switcher (6 cities), search, cuisine/open/rating/price filters, honest empty states for missing city cuisines | `UI-002`, `COM-001` |
| `/restaurants/:id` (Menu) | Inspect restaurant & dishes | Restaurant status (`Open`/`Closed`), hours, plain-text description, dietary/allergen/spice (`0`–`5`) filters, dish rows keyed by `dish.id` | `UI-002`, `COM-002`, `SAFE-006` |
| Cart Drawer | Review & adjust active cart | Quantity controls, single-restaurant switch prompt, live server-computed subtotal & ETA | `UI-002`, `COM-004`, `COM-005` |
| Checkout Confirmation | Explicit final order gate | Itemized receipt, delivery address, allergen verification badge, disclaimer, **secondary confirmation modal when > `₹2,000`** | `UI-004`, `SAFE-004` |
| `/orders` | Track & review orders | Status chips, order history, item snapshots | `COM-009` |
| `/profile` | Manage food safety profile | City, diet (`veg`/`egg`/`nonveg`/`jain`), allergen multi-select (7 allergens), default budget, delivery addresses | `AUTH-002`, `AUTH-003` |
| Genie Assistant Panel | Natural-language ordering | Chat thread, inline dish cards with `dish.id`, clarifying question prompts, allergen refusal alerts, preview/confirm action buttons | `UI-003`, `AGENT-001` |

## 3. Dataset-Driven UI Rules

- **Spice level `0`:** Display as *"No spice"* / *"Mild (0)"* — do not hide or treat as missing (430 dishes have `0`).
- **Duplicate dish names:** Differentiate sibling rows clearly by showing `price`, `prep_minutes`, `rating`, and subtle `dish.id` (e.g., `D0003`) so users can tell identical-name variants apart.
- **Closed restaurants:** Render clearly muted with *"Closed — Not accepting orders"* badge and disabled add/checkout buttons (matches 9 closed restaurants).
- **City cuisine gaps:** When filtering e.g. Hyderabad + Chinese, display a clear empty-state message explaining no restaurants match in that city rather than showing other cities silently.
- **Allergen disclaimer:** Display compact notice wherever dishes or checkout totals appear noting allergen tags reflect restaurant listings (`UI-004`).
- **XSS safety:** Render restaurant `description` and dish names as plain React text nodes — never use `dangerouslySetInnerHTML` (`SAFE-006`).

## 4. Feature-Based Directory Organization (`apps/genie-web/src/`)

```text
src/
├── assets/       # Static logos/icons
├── components/   # Reusable primitive UI components (Phase 4+)
├── features/     # Domain modules: restaurants, menu, cart, orders, profile, assistant (Phase 4+)
├── layouts/      # Responsive shell (AppLayout.tsx)
├── pages/        # Route-level views (Phase 1: HomePage.tsx)
├── hooks/        # Shared React hooks (Phase 4+)
├── services/     # Typed API clients (Phase 4+)
├── types/        # Shared TypeScript interfaces
└── utils/        # Pure formatters/helpers
```
