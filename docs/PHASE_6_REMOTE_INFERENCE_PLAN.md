# Twiggy Genie — Phase 6 Remote Open-Weight Inference Plan

> **Date:** 2026-12-23  
> **Directory:** `D:\Personal-Software\Twiggy-Genie`  
> **Stage:** **Stage 6A — Architecture & Inspection Complete (STOP awaiting approval before Stage 6B)**  
> **Status:** Planning document only — **no existing working code was modified or deleted** in this inspection pass.

---

## 1. Architecture Shift Summary

| Aspect | Previous Plan (Multi-API Free Tier) | Revised Architecture (Remote Open-Weight LLM) |
|---|---|---|
| Primary inference | Multiple external free-tier APIs (Gemini, Groq, OpenRouter) | **Open-weight LLM** hosted remotely on GPU |
| Development runtime | External cloud API keys | **Google Colab GPU** managed via **Colab MCP** (no weights on Windows laptop) |
| Production runtime | External cloud APIs | **Separate dedicated cloud GPU inference service** (zero Colab dependency) |
| Local laptop requirements | Zero local weights / GPU | **Unchanged:** zero local LLM weights, zero Ollama, zero GPU |
| Agent & MCP contract | `LLMProvider` + MCP Streamable HTTP (`8` tools) | **Identical — 100% reused without rewrite** |

---

## 2. Repository & Reusable Component Audit

### Existing API-Provider-Specific Code Found
Outside documentation and `.env.example`, **zero multi-provider runtime adapters were written yet**:
- `.env.example` (lines 31–34, 36–39, 41–43, 51–54): placeholders for `GEMINI_*`, `GROQ_*`, `OPENROUTER_*`, `CLOUDFLARE_API_TOKEN` (all **empty** in local `.env`).
- `agent/providers/base.py:93`: docstring mention of `Mock, Gemini, Groq, and OpenRouter`.
- `ARCHITECTURE.md:11, 20`: references to external MCP clients (ChatGPT/Claude/Gemini) — unrelated to inference provider; preserved.
- `scripts/inspect_dataset.py:75`: regex pattern `r"GEMINI"` for prompt-injection scanning — preserved.

### Existing Working Components Reused As-Is (100% Compatible)
| Module | Role | Status |
|---|---|---|
| `backend/` (Phases 1–4 + `0004_agent_conversations`) | PostgreSQL 16.15, Auth (Argon2id + HS256 JWT), Profiles, Allergens, Addresses, Carts, Orders, Confirmations, Lifecycle, `/api/agent/*` | Preserved intact (42/42 regression tests passed earlier) |
| `mcp-server/` (Phase 5) | Official `mcp 2.4.1` Streamable HTTP server (`/mcp`), 8 typed tools, shared Bearer JWT middleware | Preserved intact (4/4 MCP client tests passed earlier) |
| `agent/core/` | `GenieAgent`, `AgentOrchestrator`, `ContextManager`, `ConversationManager`, `AgentTurnResponse` | Preserved intact |
| `agent/mcp/` | `TwiggyMCPClient` (Streamable HTTP + `mcp 2.4.1` snake_case), idempotent `ToolExecutor` | Preserved intact |
| `agent/safety/` | `input_validation.py`, `tool_policy.py` (8-tool allowlist, spoof blocking, `untrusted_external_data` envelopes), `response_validation.py` | Preserved intact |
| `agent/providers/` | `LLMProvider` protocol (`base.py`), `MockProvider`, `ProviderRegistry` | Preserved intact — Stage 6C adds `remote_provider.py` implementing `LLMProvider`! |
| `apps/genie-web/` | Minimal React 19 + TS + Vite + Tailwind v4 shell | Ready for Stage 6D streaming chat & connection status indicator |

---

## 3. Google Colab MCP Inspection Results

### Connection & Exact Unlocked Tool Schemas
`colab-mcp` connected successfully via `open_colab_browser_connection` (`true`), unlocking **8 notebook-control tools**:

| Tool | Purpose |
|---|---|
| `open_colab_browser_connection` | Connects to a Colab browser session & unlocks notebook tools |
| `get_cells` | Reads notebook cell contents/outputs as JSON |
| `add_code_cell` / `add_text_cell` | Inserts Python/R/Julia or Markdown cells |
| `update_cell` | Overwrites an existing cell's source |
| `delete_cell` | Deletes a cell by ID |
| `move_cell` | Reorders cells |
| `run_code_cell` | Executes a code cell and returns stdout/outputs |

**Important capability fact:** `colab-mcp` manages **notebook cell execution only** — it does **not** expose an HTTP inference endpoint or reverse proxy between Windows and Colab.

### Live Colab Runtime Hardware Probe (Executed in Empty Cell `lIYdn1woOS1n`)
| Resource | Actual Measured Value |
|---|---|
| **GPU** | **NVIDIA Tesla T4** |
| **VRAM** | `15,360 MiB` total / **`14,913 MiB` free** |
| **CUDA Driver** | `580.82.07` |
| **System RAM** | `13,286,932 kB` total (~12.7 GiB) / `12,072,884 kB` available (~11.5 GiB) |
| **Disk (`/`)** | `112 GB` total / **`112 GB` free** |
| **OS / Python** | `Linux-6.6.159+-x86_64-with-glibc2.39` / `Python 3.13.18` |

---

## 4. Colab Usage Policy & Connectivity Limitation (CRITICAL)

Verified against Google Colab's official FAQ / Additional Terms (*Disallowed Activities*):
- **Prohibited on managed Colab runtimes:**
  - *"File hosting, media serving, or other web service offerings not related to interactive compute with Colab."*
  - *"Connecting to remote proxies."*
- Third-party tunnels (`ngrok`, reverse-proxy tunnels, `colab-ssh`, etc.) violate these restrictions and risk connection drops or Google account suspension. **We will NOT use ngrok or any tunneling workaround.**

### Compliant Development & Testing Strategy
1. **In Colab (via Colab MCP — 100% compliant interactive compute):**
   - Download candidate open-weight model weights **exclusively inside Colab** (never on Windows).
   - Load into Tesla T4 VRAM (`15 GB`).
   - Run real inference, latency, VRAM, multi-turn, prompt-injection, and **8-tool Twiggy Genie MCP schema** benchmarks inside Colab cells via `run_code_cell`.
2. **In Local Windows FastAPI (`RemoteInferenceProvider` — Stage 6C):**
   - Implement a portable, authenticated **OpenAI-compatible HTTP/SSE adapter** (`agent/providers/remote_provider.py`) controlled solely by:
     ```env
     AI_PROVIDER=remote
     AI_ENVIRONMENT=development   # or production
     REMOTE_AI_BASE_URL=
     REMOTE_AI_API_KEY=
     REMOTE_AI_MODEL=
     REMOTE_AI_TIMEOUT=180
     REMOTE_AI_MAX_OUTPUT_TOKENS=512
     REMOTE_AI_MAX_TOOL_ROUNDS=4
     ```
   - During local automated testing, validate against a deterministic mock OpenAI-compatible HTTP server (zero external cost, zero Colab tunnels).
   - When ready for live end-to-end HTTP inference from Windows or production cloud, point `REMOTE_AI_BASE_URL` + `REMOTE_AI_API_KEY` at any **permitted dedicated cloud GPU inference host** (e.g., vLLM on RunPod / Modal / AWS / GCP / Azure / Hugging Face Inference Endpoints / enterprise GPU server) — **zero code changes required**.

---

## 5. Candidate Model Analysis for Tesla T4 (15 GB VRAM)

> Note: T4 is Turing architecture (`sm_75`): native **`float16`** (no native `bfloat16`, no FlashAttention-2).

| Candidate Model | License | Quantized Size (~4-bit) | T4 15 GB Fit | Tool-Calling Expectation | Stage 6B Plan |
|---|---|---|---|---|---|
| **`Qwen/Qwen2.5-7B-Instruct`** (4-bit AWQ/GPTQ/BnB) | Apache 2.0 | ~4.5–5.5 GB | **Excellent** (plenty of KV cache headroom) | Strong native function/tool-calling | **Benchmark #1 (primary candidate)** |
| **`meta-llama/Llama-3.1-8B-Instruct`** (4-bit) | Llama 3.1 Community | ~5.0–6.0 GB | **Good** *(note: gated Hugging Face repo requiring HF token/license acceptance)* | Good tool-calling | Benchmark #2 (only if license accepted & accessible) |
| **`Qwen/Qwen2.5-14B-Instruct`** (4-bit) | Apache 2.0 | ~8.5–10 GB | **Tight** (low KV cache headroom; higher RAM load risk on 12.7 GiB system RAM) | Very strong | Optional only if 7B insufficient |

**Inference engine comparison (to verify inside Colab in Stage 6B):**
- **`vLLM`:** Best production parity (OpenAI-compatible `/v1/chat/completions`, SSE streaming, structured tool calling, continuous batching). On T4 (`sm_75`), requires `--dtype half` and compatible quantization (`awq` / `gptq` / `bitsandbytes`).
- **`transformers` (+ `bitsandbytes` 4-bit):** Simplest fallback for interactive benchmarking inside Colab if vLLM wheels/CUDA on Python 3.13 encounter compatibility friction.
- **`llama.cpp` / GGUF server:** Low-VRAM, reliable OpenAI-compatible API, strong CPU/T4 offload support.

Final selection will be made strictly from **actual Stage 6B benchmark measurements** inside Colab — never guessed upfront.

---

## 6. Target Development vs Production Architecture

### Development (Interactive Colab Benchmarking + Local App)
```text
Colab MCP ──► Google Colab Tesla T4 (Weights, Engine, Benchmarks, Tool-Call Eval)

Windows Laptop (NO weights, NO Ollama, NO GPU)
  React Frontend ──► FastAPI Backend ──► PostgreSQL 16 + MCP Server (/mcp)
                                     └─► Agent Orchestrator (Mock or Remote HTTP Adapter)
```

### Production (Cloud-Ready, Zero Colab Dependency)
```text
Users ──► Cloud Frontend (CDN)
      ──► Cloud Backend (FastAPI + Agent Orchestrator + RemoteInferenceProvider)
              ├─► Managed PostgreSQL
              ├─► Hosted MCP Server (/mcp, HTTPS)
              └─► Dedicated Cloud GPU Inference Service (vLLM + Open-Weight Model)
```

All production inference endpoints require: persistent model volume, HTTPS + Bearer auth (`REMOTE_AI_API_KEY`), streaming SSE, `/health` & `/v1/models` checks, bounded timeouts, secret manager storage, and horizontal scaling as load demands. **No paid cloud resources will be created without explicit approval.**

---

## 7. Staged Execution Plan

- **Stage 6A *(Done)*:** Repository & Colab MCP inspection, Tesla T4 hardware probe, Colab policy review, and this plan (`docs/PHASE_6_REMOTE_INFERENCE_PLAN.md`).
- **Stage 6B *(Next — awaiting approval)*:** Install chosen inference engine inside Colab **only**, download & benchmark `Qwen2.5-7B-Instruct` (4-bit) first (one model at a time), measure load time, TTFT, tok/s, peak VRAM/RAM, and test all **18 Twiggy Genie scenarios** (incl. dietary, allergens, confirmation gate, ambiguous requests, prompt-injection resistance). Write `docs/PHASE_6_MODEL_BENCHMARK.md` and `docs/PHASE_6_COLAB_DEVELOPMENT.md`.
- **Stage 6C:** Implement portable authenticated `RemoteInferenceProvider` (`agent/providers/remote_provider.py`), update `.env.example`, wire `AI_PROVIDER=remote|mock`, preserve all Stage 6A safety/idempotency/MCP checks, test against mock OpenAI-compatible HTTP server, run full Phase 1–5 regression suite.
- **Stage 6D:** Implement SSE streaming (`POST /api/agent/chat/stream`), inference health/status endpoints, and frontend streaming chat + connection status panel (`Connected`, `Connecting`, `Disconnected`, `Model loading`, `Model unavailable`, `Inference error`).
- **Stage 6E:** Production readiness docs (`docs/PHASE_6_CLOUD_DEPLOYMENT_ARCHITECTURE.md`, `docs/PHASE_6_INFERENCE_CONFIGURATION.md`, `docs/PHASE_6_SECURITY_REVIEW.md`, `docs/PHASE_6_COMPLETION_REPORT.md`) and cloud deployment config templates (no paid resources provisioned).

---

## 8. Open Confirmations Before Stage 6B

1. **Benchmark candidate #1:** Approve starting with `Qwen/Qwen2.5-7B-Instruct` (Apache 2.0, un-gated, best T4 15 GB fit + strong tool calling) in **Colab only**.
2. **Engine order:** Try `vLLM` (OpenAI-compatible, best cloud-GPU parity) with `bitsandbytes` 4-bit / `transformers` fallback if Python 3.13 + T4 (`sm_75`) wheels conflict.
3. **Policy compliance:** Confirm we stick to **compliant interactive Colab benchmarking** (no ngrok/proxy tunnels on Colab) plus an authenticated, cloud-ready `RemoteInferenceProvider` tested via environment configuration.
4. **Previous `.env.example` placeholders:** Confirm whether to clean up the unused `GEMINI_*`/`GROQ_*`/`OPENROUTER_*` placeholders in Stage 6C when adding `REMOTE_AI_*` (keeping them out of active runtime).
