# Deployment Architecture — Twiggy Genie

> **Status:** Planning Baseline (Production deployment deferred to **Phase 6**).  
> **Local Development Observation:** Docker is not currently installed on the development machine, so Phase 1 runs backend (Python venv/`uvicorn`) and frontend (`npm run dev`) natively while keeping `docker-compose.yml` ready for PostgreSQL/container adoption.

## 1. Environments

| Environment | Purpose | Database | Secrets |
|---|---|---|---|
| **Local Dev** | Active development on developer workstation | Native PostgreSQL or `docker-compose.yml` `postgres:16-alpine` | Local `.env` (gitignored) |
| **Staging** *(Phase 6)* | Full integration, MCP Inspector, `intents.json` evals | Managed PostgreSQL (isolated) | Platform secret store |
| **Production** *(Phase 6)* | Public web app + remote MCP endpoint | Managed PostgreSQL with backups & TLS | Platform secret store, rotated keys |

## 2. Logical Production Topology (Phase 6 Target)

```mermaid
flowchart LR
    Users["Browsers & External MCP Clients"] -->|"HTTPS / TLS 1.2+"| Edge["Reverse Proxy / Managed Ingress"]
    Edge -->|"Static SPA"| WebCDN["Genie Web (Built Vite Assets)"]
    Edge -->|"/api/*"| Backend["Commerce API (FastAPI / Uvicorn)"]
    Edge -->|"/mcp"| MCP["MCP Server (Streamable HTTP)"]
    Edge -->|"/chat/*"| Agent["Agent Service"]
    Agent --> MCP
    MCP --> Backend
    Backend --> PG[("Managed PostgreSQL (Private Network)")]
```

## 3. Hosting Decisions `[FUTURE]`

Platform selection is intentionally deferred until Phase 6. Candidate patterns:
- **Static SPA:** Vercel / Netlify / Cloudflare Pages / Nginx container.
- **Python Services (`backend`, `mcp-server`, `agent`):** Containerized runtime (Fly.io, Render, Railway, Cloud Run, AWS ECS, or VPS with Caddy/Nginx).
- **Database:** Managed PostgreSQL with automated daily backups and SSL enforced.

## 4. Operational Baseline (Target)

- Container images built with non-root users and pinned base images.
- Liveness (`/health`) separated from DB readiness (`/ready`, added in Phase 2).
- Structured JSON logs with request correlation IDs and PII/secret redaction.
- Strict CORS allowlist matching exact frontend origin(s) — never `*` with credentials.
- Rate limiting on auth, chat, and order placement routes.
