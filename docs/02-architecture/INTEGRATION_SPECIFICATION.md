# Integration Specification — Twiggy Genie

## 1. Internal Service Interfaces

| Caller | Callee | Protocol | Auth Mechanism | Contract Source |
|---|---|---|---|---|
| `apps/genie-web` | `backend` (Commerce API) | HTTPS REST (JSON) | `Authorization: Bearer <JWT>` | FastAPI OpenAPI (`/openapi.json`) |
| `apps/genie-web` | `agent` (Chat API) | HTTPS REST / SSE (JSON) | `Authorization: Bearer <JWT>` | Phase 5 OpenAPI schema |
| `agent` | `mcp-server` | MCP Streamable HTTP | User-scoped Bearer token forwarded | `MCP_TOOL_SPECIFICATION.md` |
| `mcp-server` | `backend` (Commerce API) | HTTP/HTTPS REST (JSON) | Forwarded user JWT / scoped service token | FastAPI OpenAPI |
| `backend` | PostgreSQL | TCP (`psycopg` v3 / asyncpg TBD) | Connection string (`DATABASE_URL`) | Alembic migrations |

## 2. External MCP Client Interoperability

Twiggy Genie's MCP server targets compatibility with:
- **ChatGPT-compatible MCP clients** (Streamable HTTP remote MCP connector).
- **Claude-compatible MCP clients** (remote MCP server / Streamable HTTP).
- **Gemini-compatible MCP clients** (MCP Streamable HTTP client adapters).

### Transport Rules (`MCP-001`)
- Single canonical MCP HTTP endpoint (planned: `POST/GET /mcp` under `MCP_SERVER_URL`).
- Strict CORS, origin validation, and auth header verification for remote deployments.
- Stateless JSON-RPC request handling where possible; no in-memory session affinity assumed for user cart/order state (state lives in PostgreSQL via Commerce API).

## 3. LLM Provider Integration (`AGENT-001` — `[FUTURE]`)

No LLM provider is selected or integrated in Phase 1. Future `.env` placeholders are reserved for:
- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `CLOUDFLARE_API_TOKEN`
- `OPENROUTER_API_KEY`

The Phase 5 provider adapter must normalize:
- System + user + tool message formatting.
- Structured JSON tool call arguments & tool result messages.
- Timeouts, retry limits (with bounded backoff), token/cost logging, and graceful fallback errors.

## 4. Payments & Geolocation `[ASSUMPTION / FUTURE]`

- **Payments:** Phase 2–5 use a simulated payment confirmation step recorded on orders (`payment_status: "simulated_paid"`). Real payment gateway integration (e.g., Razorpay/Stripe) requires explicit stakeholder approval.
- **ETA / Distance:** Phase 2 uses deterministic Haversine distance computed internally from restaurant `(lat, lng)` and user address `(lat, lng)` — zero external mapping API dependency required.
