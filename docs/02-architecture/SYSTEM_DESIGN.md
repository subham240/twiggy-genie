# System Design — Twiggy Genie

## 1. Service Decomposition

Twiggy Genie separates concerns into four runtime modules plus PostgreSQL:

1. **`backend` (Twiggy Commerce API — FastAPI):** Single owner of domain state, PostgreSQL persistence, authentication, dietary/allergen filtering, ETA calculation, cart state, confirmation tokens, and order lifecycle.
2. **`mcp-server` (Twiggy MCP Server — Python MCP SDK):** Stateless protocol adapter exposing curated Commerce API endpoints as MCP tools over **Streamable HTTP**. Contains zero business rules or database connections.
3. **`agent` (AI Orchestrator — Python):** Stateless turn orchestrator that combines user input, user profile, a provider-independent LLM adapter, and MCP tool calls. Enforces untrusted-data framing and confirmation-flow state.
4. **`apps/genie-web` (Genie Web App — React/TS/Vite):** Responsive UI consuming the Commerce API for catalog/cart/orders and the Agent endpoint for chat.

## 2. Backend Layering (`backend/app/`)

```text
api/           → FastAPI routers, dependency injection, request/response HTTP mapping
schemas/       → Pydantic v2 DTOs (validation, serialization, strict typing)
services/      → Business rules (allergen filtering, ETA, cart policy, order confirmation)
repositories/  → SQLAlchemy query encapsulation (no HTTP awareness)
models/        → SQLAlchemy ORM table definitions (Phase 2)
core/          → Config, settings loading, error handlers, logging, security helpers
utils/         → Pure helpers (Haversine distance, operating-hours wrap-around parser)
```

## 3. Cross-Cutting Concerns

### 3.1 Configuration & Environments
- Settings loaded via `pydantic-settings` / environment variables (`.env` locally, secret manager in deployment).
- Local development uses `.env` (gitignored) modeled after `.env.example`.
- Phase 1 `GET /health` is deliberately **decoupled from PostgreSQL** so health checks succeed before DB provisioning.

### 3.2 Error Handling
- Consistent JSON error envelope across Commerce API endpoints:
  ```json
  {
    "error": {
      "code": "RESOURCE_NOT_FOUND",
      "message": "Human-readable message",
      "request_id": "..."
    }
  }
  ```
- Stack traces and internal SQL errors are never returned to clients.

### 3.3 Deterministic ETA Model (`COM-006`)
- `eta_minutes = max(dish.prep_minutes for dish in cart) + ceil(haversine_km * detour_factor / avg_speed_km_per_min) + handoff_buffer_minutes`.
- Default constants `[ASSUMPTION]`: `detour_factor = 1.3`, `avg_speed = 24 km/h` (`0.4 km/min`), `handoff_buffer = 5 min`.
- Exact parameters remain configurable in backend settings and documented in responses.

### 3.4 Operating Hours & `is_open` (`COM-007`)
- `restaurants.is_open = false` unconditionally blocks ordering regardless of `open_hours`.
- Overnight windows (`"18:00-02:00"`, 12 restaurants) are evaluated across midnight in `Asia/Kolkata` timezone `[ASSUMPTION]`.

### 3.5 Order Confirmation & High-Value Gate (`SAFE-004`, `MCP-006`)
- `POST /api/v1/orders/preview` calculates authoritative totals, verifies `is_open`, verifies allergen safety against user profile, checks whether `grand_total > 2000` (`requires_high_value_reconfirm`), and issues a short-lived signed/stored `confirmation_token` bound to `(user_id, cart_hash, address_id, grand_total)`.
- `POST /api/v1/orders` consumes the token once and re-validates invariants transactionally.
- If `grand_total > 2000`, `high_value_confirmed: true` must be explicitly sent after a second prompt to the user.

### 3.6 Scalability & Evolution
- Stateless FastAPI, MCP, and Agent processes allow horizontal scaling behind a reverse proxy.
- Catalog is tiny (120 restaurants, 3,000 dishes), easily served with standard PostgreSQL B-tree/GIN indexes without premature caching infrastructure.
