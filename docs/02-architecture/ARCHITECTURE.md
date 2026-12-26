# Architecture Reference

The canonical architecture document for Twiggy Genie lives at the repository root:

- [ARCHITECTURE.md](../../ARCHITECTURE.md)

## Current Implementation Status (Through Phase 4)

- **Phase 1:** Repository structure, dataset discovery/audit, documentation, minimal frontend shell, `GET /health`.
- **Phase 2:** PostgreSQL 16 schema (`0001_initial_commerce_schema`), idempotent importer (120 restaurants, 3,000 dishes, 7 allergens, 3,133 links), Haversine ETA service, read-only Commerce APIs.
- **Phase 3:** Auth & profiles (`0002_auth_profiles_addresses`), Argon2id + HS256 JWT, `/api/auth/*`, `/api/users/me/*`, evaluator token endpoint (`POST /api/eval/token`).
- **Phase 4:** Carts, order preview, hash-bound single-use `confirmation_id` protocol (`SELECT ... FOR UPDATE`), `> ₹2,000` additional confirmation gate, order snapshots, cancellation rules, and deterministic lifecycle simulator (`0003_carts_orders_confirmations`).
- **Phase 5:** Standalone MCP server (`mcp-server/`, official Python MCP SDK `2.4.1`, stateless Streamable HTTP at `/mcp`, shared Bearer JWT middleware, 8 typed tools reusing backend services).

Genie AI conversational agent, LLM provider integration, chat UI, and production deployment remain planned for Phase 6+.

1. [SYSTEM_DESIGN.md](./SYSTEM_DESIGN.md)
2. [ARCHITECTURE_DECISIONS.md](./ARCHITECTURE_DECISIONS.md)
3. [COMPONENT_DIAGRAM.md](./COMPONENT_DIAGRAM.md)
4. [SEQUENCE_DIAGRAMS.md](./SEQUENCE_DIAGRAMS.md)
5. [DATA_FLOW_DIAGRAM.md](./DATA_FLOW_DIAGRAM.md)
6. [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)
7. [INTEGRATION_SPECIFICATION.md](./INTEGRATION_SPECIFICATION.md)
