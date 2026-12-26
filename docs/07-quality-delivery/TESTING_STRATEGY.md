# Testing Strategy — Twiggy Genie

## 1. Test Pyramid & Directory Layout

| Layer | Directory | Tooling | Scope | Target Phase |
|---|---|---|---|---|
| **Unit** | `tests/unit/` | Pytest | Pure helpers (ETA Haversine, overnight `open_hours`, diet/allergen filters, config, schemas) | Phase 1+ |
| **Integration** | `tests/integration/` | Pytest + FastAPI `TestClient` / PostgreSQL | `/health`, auth, catalog queries, dataset parity (`R001`, `D0001`), cart rules, closed-restaurant blocking, order tokens | Phase 1 (`/health`) / Phase 2–3 |
| **Security** | `tests/security/` | Pytest | IDOR cross-user checks, price tampering, token replay, all 8 prompt-injection restaurants (`R007`–`R118`), allergen conflicts, XSS & secret scans | Phase 2–5 |
| **E2E** | `tests/e2e/` | Playwright (planned) | Web UI + live API + assistant ordering flows across desktop & mobile viewports | Phase 4–5 |
| **Frontend Static Checks** | `apps/genie-web/` | `tsc --noEmit` + `vite build` | Type safety & production bundle integrity | Phase 1+ |
| **AI Evaluation** | `evaluations/` | Custom Python harness | End-to-end execution of `intents.json` (≥ 25 / target 40 cases) | Phase 5 |

## 2. Phase 1 Executed Checks

- Python runtime & virtual environment verification.
- FastAPI `GET /health` schema & HTTP `200` verification via Pytest (`tests/unit/test_health.py`).
- Live FastAPI server smoke check against `GET /health`.
- Dataset completeness, parity, quality, and prompt-injection scan via `scripts/inspect_dataset.py`.
- Frontend `npm install`, `tsc --noEmit`, `vite build`, and Vite dev server startup check.
- Repository hygiene checks: `.gitignore` verification, secret placeholder check, directory review.

## 3. Quality Gates (CI Target — `EVAL-004`)

1. All Pytest suites pass with zero skipped security gates.
2. `tsc --noEmit` exits `0`.
3. `npm run build` exits `0` with no errors.
4. No secrets detected in tracked files.
5. In Phase 5+, evaluation harness meets target pass thresholds (`EVALUATION_SPECIFICATION.md`).

## 4. Test Data Strategy

- Never mutate `data/raw/` during tests.
- Phase 2+ integration tests seed an isolated ephemeral PostgreSQL database (or rolled-back transactions) from `data/raw/twiggy_genie_v1/`.
- Deterministic fixtures include: open vs closed restaurants (`R001` vs `R013`), overnight hours (`R010`), `spice_level = 0`, duplicate dish names (`D0003`/`D0004`, `D0763`/`D0774`), and all 8 injected restaurant descriptions.

## 5. Phase 6 Stage 6B & 6C Distinction (Mock vs. Live Inference)

- **Deterministic Mock Integration Tests (`agent/tests/test_remote_provider.py`, `agent/tests/test_stage6c_integration.py`):** Exercise `RemoteInferenceProvider` (OpenAI tool calls, Qwen inline `<tool_call>`, SSE chunk assembly, retry/auth errors, secret redaction, `/api/agent/status`, `/api/agent/chat/stream`, and Stage 6B safety guardrails) using `httpx.MockTransport` — zero external LLM API calls, zero Colab dependencies.
- **Live Open-Weight Inference Benchmarks (Stage 6B, `docs/PHASE_6_MODEL_BENCHMARK.md`):** Executed real `Qwen/Qwen2.5-7B-Instruct` 4-bit NF4 inference on Google Colab Tesla T4 (with mocked MCP tool JSON responses) and verified persistent Drive-backed offline reload (`CACHE_HIT` 11/11, `local_files_only=True`).
