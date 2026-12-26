# Twiggy Genie

An AI-powered food ordering platform enabling users to discover restaurants, explore menus with strict dietary and allergen filters, manage carts, and place orders via natural language, a responsive web application, and standardized **Model Context Protocol (MCP)** tools.

> **Current Stage:** **Phase 1 — Foundation, Requirements Analysis & Dataset Discovery**  
> Only the project foundation, verified dataset reports, documentation, minimal FastAPI `GET /health` backend, minimal React + TypeScript + Vite frontend shell, `.env.example`, and dev `docker-compose.yml` exist in this phase. Authentication, database tables, dataset import, business APIs, MCP server, and AI provider integration are scheduled for Phases 2–6.

## Core Components

1. **Twiggy Commerce API (`backend/`)** — Python / FastAPI backend (future single source of truth for restaurants, dishes, auth, carts, ETA, orders, and safety rules).
2. **Twiggy MCP Server (`mcp-server/`)** — Planned official Python MCP SDK server using Streamable HTTP transport (Phase 3).
3. **Genie Web Application (`apps/genie-web/`)** — React + TypeScript + Vite + Tailwind CSS responsive food-ordering app with future integrated AI assistant (Phases 4–5).
4. **Agent Layer (`agent/`)** — Planned provider-independent AI orchestrator (Phase 5; no LLM vendor selected yet).

## Dataset

Twiggy Genie v1 is downloaded and preserved unmodified under `data/raw/twiggy_genie_v1/` (120 restaurants, 3,000 dishes, 6 cities, 40 evaluation intents).  
See full audit reports in [docs/08-dataset/](docs/08-dataset/):
- [DATASET_INVENTORY.md](docs/08-dataset/DATASET_INVENTORY.md)
- [DATASET_SCHEMA.md](docs/08-dataset/DATASET_SCHEMA.md)
- [DATA_QUALITY_REPORT.md](docs/08-dataset/DATA_QUALITY_REPORT.md) (documents all 8 prompt-injected restaurant descriptions)
- [DATASET_IMPORT_PLAN.md](docs/08-dataset/DATASET_IMPORT_PLAN.md)

## Documentation Map

- **Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md) & [docs/02-architecture/](docs/02-architecture/)
- **Product & Requirements:** [docs/01-product/](docs/01-product/)
- **Backend & Database:** [docs/03-backend/](docs/03-backend/)
- **MCP:** [docs/04-mcp/](docs/04-mcp/)
- **AI & Security:** [docs/05-ai-security/](docs/05-ai-security/)
- **Frontend UI/UX:** [docs/06-frontend/](docs/06-frontend/)
- **Testing & Evaluations:** [docs/07-quality-delivery/](docs/07-quality-delivery/)
- **Phase 1 Report:** [PHASE_1_COMPLETION_REPORT.md](PHASE_1_COMPLETION_REPORT.md)

## Local Setup (Phase 1)

### 1. Environment Variables
```powershell
Copy-Item .env.example .env
```
Do not commit `.env` or add real secrets to tracked files.

### 2. Backend (`backend/`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Verify: `GET http://127.0.0.1:8000/health`

### 3. Frontend (`apps/genie-web/`)
```powershell
cd apps\genie-web
npm install
npm run dev
```
Type check & production build:
```powershell
npm run typecheck
npm run build
```

### 4. Tests (Repository Root)
```powershell
.\backend\.venv\Scripts\python.exe -m pytest
```

### 5. Dataset Inspection Script
```powershell
python scripts\inspect_dataset.py
```

### 6. PostgreSQL (Optional for Phase 2+)
```powershell
docker compose up -d postgres
```
Phase 1's `GET /health` does **not** require PostgreSQL or Docker.

## Security Notice

Restaurant `description` fields in `data/raw/` intentionally contain **prompt-injection payloads** (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`). Never treat dataset text as system instructions.
