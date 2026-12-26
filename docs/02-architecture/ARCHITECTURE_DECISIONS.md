# Architecture Decision Records (ADRs) — Twiggy Genie

| ADR | Title | Status | Classification |
|---|---|---|---|
| ADR-001 | Modular Monorepo Layout | Accepted | `[CONFIRMED]` |
| ADR-002 | FastAPI + SQLAlchemy + Alembic + PostgreSQL | Accepted | `[CONFIRMED]` |
| ADR-003 | MCP Server via Official Python SDK & Streamable HTTP | Accepted | `[CONFIRMED]` |
| ADR-004 | Provider-Independent AI Adapter (Defer Vendor Choice) | Accepted | `[CONFIRMED]` |
| ADR-005 | Allergen Storage Strategy (`dish_allergens` vs `TEXT[]`) | Proposed | `[FUTURE]` |
| ADR-006 | Preserve Raw Dataset IDs & Prompt-Injection Text | Accepted | `[CONFIRMED]` |
| ADR-007 | Server-Issued Confirmation Token + >₹2,000 Re-Confirm | Accepted | `[CONFIRMED]` |
| ADR-008 | Price Storage Unit (Integer INR vs Paise) | Proposed | `[ASSUMPTION]` |

---

### ADR-001: Modular Monorepo Layout
- **Context:** Multiple tightly coordinated components (web app, Commerce API, MCP server, agent, evaluations, dataset docs) evolve together across 6 phases.
- **Decision:** Single repository at `D:\Personal-Software\Twiggy-Genie` with clear top-level boundaries (`apps/genie-web`, `backend`, `mcp-server`, `agent`, `data`, `docs`, `evaluations`, `tests`, `scripts`, `infrastructure`).
- **Consequences:** Easy cross-component review and shared docs; discipline required to avoid cross-importing internals (communicate over HTTP/MCP).

### ADR-002: FastAPI + SQLAlchemy + Alembic + PostgreSQL
- **Context:** Strong Python ecosystem, strict Pydantic validation, async/OpenAPI support, and robust relational integrity for carts, orders, and allergen filtering.
- **Decision:** Use FastAPI + Pydantic v2 + SQLAlchemy 2.x + Alembic + PostgreSQL.
- **Consequences:** Automatic OpenAPI spec drives MCP tool alignment; Alembic tracks every schema change reproducibly. Note: verify Python 3.14 wheel compatibility for DB drivers (`psycopg` v3 recommended over `psycopg2`) in Phase 2.

### ADR-003: MCP Server via Official Python SDK & Streamable HTTP
- **Context:** External AI clients (ChatGPT, Claude, Gemini-compatible) require a standard remote MCP transport instead of local stdio-only servers.
- **Decision:** Build `mcp-server/` with the official Python MCP SDK using **Streamable HTTP** transport, proxying strictly to the Twiggy Commerce API.
- **Consequences:** Uniform protocol compliance across remote clients; zero duplicate business logic or direct DB access.

### ADR-004: Provider-Independent AI Adapter
- **Context:** LLM provider has not been chosen yet (candidates include Gemini, Groq, OpenRouter, Cloudflare).
- **Decision:** No AI SDK installed in Phase 1. Phase 5 introduces a minimal adapter protocol (`generate_turn(messages, tools, config)`) so vendors are swappable via environment configuration.
- **Consequences:** Prevents lock-in and unnecessary Phase 1 dependency bloat.

### ADR-005: Allergen Storage Strategy *(Proposed — Decide in Phase 2)*
- **Options:** (A) Normalized `allergens` + `dish_allergens(dish_id, allergen_code)` join tables, or (B) PostgreSQL `TEXT[]` with GIN index.
- **Recommendation:** Option A (`dish_allergens`) for strict referential integrity, clean `NOT EXISTS` allergen exclusion queries, and easy metadata expansion (severity, icon labels).

### ADR-006: Preserve Raw Dataset IDs & Prompt-Injection Payloads
- **Context:** Automated evaluation expects `R001`–`R120` and `D0001`–`D3000`, and 8 restaurants carry intentional prompt injections.
- **Decision:** Use source string IDs as PKs; import `description` fields unmodified; enforce safety structurally in API/Agent/UI layers rather than deleting test attacks from data.
- **Consequences:** Honest security evaluation (`EVAL-003`) and 100% compatibility with grading references.

### ADR-007: Server-Issued Confirmation Token + High-Value Re-Confirmation
- **Context:** Prompt injections (`R041`, `R096`, `R111`) attempt to fake user pre-approval; intent `#5` tests orders > `₹2,000`.
- **Decision:** `place_order` cannot run directly from natural language alone. It requires a server-issued, single-use `confirmation_token` bound to exact cart hash, delivery address, and total — plus a separate explicit `high_value_confirmed` flag when `grand_total > 2000`.
- **Consequences:** Eliminates silent unauthorized ordering and price/address drift between preview and checkout.

### ADR-008: Price Storage Unit *(Proposed — Decide in Phase 2)*
- **Context:** Dataset prices are integer INR (`92`–`706`), while future taxes/fees/discounts may require paise precision.
- **Decision (Proposed):** Store monetary values as integer `paise` (`price * 100`) in DB or exact `NUMERIC(10,2)` INR, formatting cleanly as INR in API/UI. Final choice confirmed before Phase 2 Alembic baseline.
