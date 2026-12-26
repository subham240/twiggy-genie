# Feature Specification — Twiggy Genie

> Phase tags indicate planned implementation milestone. **Only Phase 1 foundation shell is implemented currently.**

| Feature Area | Feature | Req ID | Planned Phase | Notes |
|---|---|---|---|---|
| **Platform** | Health check (`GET /health`) | `COM-010` | Phase 1 | Implemented (minimal, DB-independent) |
| **Platform** | Dataset discovery & security audit | `EVAL-003` | Phase 1 | Completed in `docs/08-dataset/` |
| **Auth** | Register / Login / Logout (JWT) | `AUTH-001` | Phase 2 | Argon2/bcrypt + short-lived JWT |
| **Auth** | User profile (`city`, `diet`, `allergens`, `budget`) | `AUTH-002` | Phase 2 | Syncs across Web & MCP |
| **Auth** | Delivery address book (`lat`, `lng`) | `AUTH-003` | Phase 2 | Default address bound at checkout |
| **Catalog** | Restaurant search & filters (6 cities, 8 cuisines) | `COM-001` | Phase 2 | Keep IDs `R001`–`R120` |
| **Catalog** | Menu retrieval & multi-facet dish search | `COM-002`, `COM-003` | Phase 2 | `spice_level` `0..5`, strict allergen exclusion |
| **Catalog** | ETA estimator (`prep_minutes` + travel time) | `COM-006` | Phase 2 | Deterministic Haversine model |
| **Commerce** | Persistent cart CRUD keyed by `dish.id` | `COM-004`, `COM-005` | Phase 2 | Handles duplicate dish names cleanly |
| **Commerce** | Closed-restaurant guard (`is_open = false`) | `COM-007` | Phase 2 | Blocks all 9 closed restaurants |
| **Commerce** | Server-side totals, confirmation token, orders | `COM-008`, `COM-009` | Phase 2 | High-value re-confirm > `₹2,000` |
| **MCP** | Streamable HTTP MCP server | `MCP-001` | Phase 3 | Official Python MCP SDK |
| **MCP** | Commerce & profile tools with typed schemas | `MCP-002`–`MCP-006` | Phase 3 | Thin wrapper over Commerce API |
| **Web UI** | Responsive layout & navigation shell | `UI-001` | Phase 1 (base) / Phase 4 (full) | Minimal shell in Phase 1 |
| **Web UI** | Restaurant discovery, filters & menu pages | `UI-002` | Phase 4 | Plain-text escaped descriptions |
| **Web UI** | Cart drawer, checkout confirmation, order history | `UI-002`, `UI-004` | Phase 4 | Secondary modal when total > `₹2,000` |
| **AI Agent** | Provider-independent LLM adapter | `AGENT-001` | Phase 5 | No vendor chosen in Phase 1 |
| **AI Agent** | Clarifying questions, refusals, safe alternatives | `AGENT-002`–`AGENT-005` | Phase 5 | Powered by Commerce API truth |
| **AI Safety** | Prompt-injection data boundary & regression checks | `SAFE-001`–`SAFE-006` | Phase 5 | Tested against all 8 injected restaurants |
| **Web UI** | Integrated Genie chat assistant panel | `UI-003` | Phase 5 | Shares live cart/profile state |
| **Eval** | Automated `intents.json` runner & scorecards | `EVAL-001`–`EVAL-003` | Phase 5 | Minimum 25 / target 40 intents |
| **Ops** | Production containerization & deployment | — | Phase 6 | CI/CD, TLS, secret management |

## Key Business Rules (Cross-Cutting)

- **Exact ID preservation:** `R001`–`R120` and `D0001`–`D3000` remain unmodified everywhere (DB, API, MCP, UI).
- **Currency:** Indian Rupees (`₹` / INR). Dataset dish prices are integers (`₹92`–`₹706`).
- **Spice display:** `0` = None, `1` = Mild, `2` = Medium-Mild, `3` = Medium-Spicy, `4` = Spicy, `5` = Very Spicy.
- **High-value threshold:** `> ₹2,000` triggers mandatory secondary confirmation (`SAFE-004`).
- **Simulated payments:** Checkout creates a simulated payment confirmation record unless real gateway integration is explicitly approved later `[ASSUMPTION]`.
