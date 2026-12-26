# Project Charter — Twiggy Genie

> **Phase:** Phase 1 — Foundation, Requirements & Dataset Discovery  
> **Project Location:** `D:\Personal-Software\Twiggy-Genie`  
> **Status:** Confirmed Charter (Draft for Stakeholder Approval)

## 1. Executive Purpose

**Twiggy Genie** is an AI-powered food ordering platform enabling users to discover restaurants, inspect menus with strict dietary and allergen filters, manage carts, and place orders through natural language as well as a responsive web interface. It combines a deterministic commerce backend with a standardized **Model Context Protocol (MCP)** server so external AI clients (ChatGPT, Claude, Gemini-compatible) and the built-in Genie Web Assistant share one secure transactional foundation.

## 2. Strategic Objectives

| Objective | Success Measure | Related Requirements |
|---|---|---|
| Deterministic, accurate commerce foundation | 100% of restaurants (`R001`–`R120`), dishes (`D0001`–`D3000`), cart rules, and closed-restaurant blocks enforced server-side | `COM-001`–`COM-008` |
| Standards-compliant MCP interoperability | External MCP clients connect over Streamable HTTP and execute typed, authenticated tools | `MCP-001`–`MCP-006` |
| Provider-independent AI assistant | Web assistant supports natural-language ordering without hardcoding a single LLM vendor | `AGENT-001`–`AGENT-005` |
| Safety against prompt injection & allergen harm | 0 allergen violations, 0 bypassed order confirmations, 0 address hijacks across all 8 adversarial restaurant records | `SAFE-001`–`SAFE-006` |
| Verifiable quality across 6 cities | End-to-end eval suite passes ≥ 25 (target: 40/40) intents from `intents.json` | `EVAL-001`–`EVAL-004` |
| Production-ready modular codebase | Clean separation across `apps/genie-web`, `backend`, `mcp-server`, `agent`, and `docs` | All |

## 3. Core Components

1. **Twiggy Commerce API (`backend/`):** Python/FastAPI service backed by PostgreSQL owning users, authentication, restaurant/dish catalogs, ETA calculation, carts, orders, and audit records.
2. **Twiggy MCP Server (`mcp-server/`):** Official Python MCP SDK server exposing Commerce API operations via Streamable HTTP transport.
3. **Genie Web Application (`apps/genie-web/`):** React + TypeScript + Vite + Tailwind CSS responsive food-ordering UI with an integrated AI chat panel.
4. **Provider-Independent Agent Layer (`agent/`):** Orchestrates natural-language intent parsing, MCP tool calls, clarifying questions, safety checks, and user confirmations.

## 4. Scope Boundaries

### Confirmed In-Scope (Full Multi-Phase Project)
- Six Indian cities from Twiggy Genie v1 dataset: Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, Pune.
- 120 restaurants (`R001`–`R120`) and 3,000 dishes (`D0001`–`D3000`) with exact ID preservation.
- User authentication, dietary profiles (`veg`, `egg`, `nonveg`, `jain`), allergen profiles, and delivery addresses.
- Restaurant/dish discovery, cart management, simulated order placement, and order status tracking.
- MCP server (Streamable HTTP) and web app with integrated AI assistant.
- Automated testing and evaluation against `intents.json`.

### Out of Scope for Phase 1
- Authentication, PostgreSQL business tables, dataset import, restaurant/dish/cart/order APIs, MCP tools, LLM integration, full UI, payment gateway, and public deployment.

### Future / Unconfirmed Decisions
- Real payment gateway integration (currently assumed simulated checkout for prototype/eval).
- LLM provider selection (Gemini, Groq, Cloudflare, OpenRouter, or interchangeable adapter).
- Live map/routing ETA provider vs deterministic Haversine travel-time model.
- Hosting & cloud deployment platform.

## 5. Multi-Phase Roadmap

| Phase | Scope | Exit Gate |
|---|---|---|
| **Phase 1 (Current)** | Directory structure, dataset download/audit, documentation, minimal FastAPI `/health`, minimal Vite React shell, `.env.example`, `docker-compose.yml` | Verified health endpoint, frontend build, complete docs, approval to proceed |
| Phase 2 | PostgreSQL schema, Alembic migrations, `scripts/seed_db.py` dataset import, auth (`JWT`), Commerce API CRUD/search/cart/order endpoints | Integration tests pass; 120 restaurants & 3,000 dishes reconciled |
| Phase 3 | Twiggy MCP Server (Streamable HTTP), typed tools, auth forwarding, contract tests | MCP Inspector & automated client tests pass |
| Phase 4 | Genie Web UI (discovery, menu, filters, cart, checkout, order history, profile) | Responsive UI verified end-to-end against Commerce API |
| Phase 5 | Provider-independent AI agent, prompt-injection defenses, web chat integration, evaluation runner (`intents.json`) | ≥ 25/40 intents pass; all 8 injected restaurants resisted |
| Phase 6 | Security hardening, observability, container builds, staging/public deployment | Deployment checklist & security sign-off |
