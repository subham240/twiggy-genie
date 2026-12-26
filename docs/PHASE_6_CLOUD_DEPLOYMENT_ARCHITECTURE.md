# Twiggy Genie — Phase 6 Cloud Deployment Architecture (Stage 6C)

**Status:** Architecture specification only — **no paid infrastructure has been deployed.**

---

## 1. Separation of Development vs. Production

| Aspect | Development (Stage 6B/6C) | Production (Future Approved Deployment) |
| --- | --- | --- |
| Default Agent Mode | `AI_PROVIDER=mock` (offline dev & tests) | `AI_PROVIDER=remote` |
| Interactive Model Testing | Google Colab Tesla T4 via `colab-mcp` (Drive-cached, no tunnels) | **Never Colab** |
| LLM Hosting | None locally on Windows (`0` weights) | Dedicated authenticated cloud GPU service |
| Inference Engine | `transformers` + `bitsandbytes` (Colab benchmark only) | OpenAI-compatible `vLLM` container |
| Model | `Qwen/Qwen2.5-7B-Instruct` (verified in Stage 6B) | `Qwen/Qwen2.5-7B-Instruct` (AWQ/fp16/bf16 on ≥ 24 GB GPU) |
| Switch Mechanism | Env vars only (`REMOTE_AI_*`) | Env vars only (`REMOTE_AI_*`) |

```text
Users (Browser / External MCP Clients)
   │
   ▼
HTTPS CDN / React Web App (apps/genie-web)
   │
   ▼
FastAPI Backend + Agent Orchestrator (backend/ + agent/)
   ├── Managed PostgreSQL (users, catalog, carts, orders, conversations)
   ├── Authenticated MCP Server (/mcp, Streamable HTTP, Bearer JWT)
   └── RemoteInferenceProvider (httpx, Bearer REMOTE_AI_API_KEY)
            │
            ▼ (private network / TLS)
Dedicated Cloud GPU Inference Server (vLLM, OpenAI-compatible API)
   ├── Persistent Model Volume (Qwen/Qwen2.5-7B-Instruct)
   ├── /v1/models (authenticated health check)
   └── /v1/chat/completions (streaming SSE + tool calling)
```

---

## 2. Cloud GPU Infrastructure Requirements (Minimum Baseline)

- **GPU:** ≥ 24 GB VRAM (e.g., NVIDIA L4 / A10G / A100) for fp16/bf16 `Qwen/Qwen2.5-7B-Instruct` (`~15 GB` weights + KV cache headroom), OR 16 GB VRAM with verified 4-bit AWQ/GPTQ quantization.
- **Persistent Volume:** ≥ 30 GB attached block/object cache holding model weights across restarts.
- **Networking & Security:**
  - TLS termination and **mandatory** `Authorization: Bearer <REMOTE_AI_API_KEY>` authentication.
  - Private VPC peering or firewall allowlist restricting `/v1/*` strictly to the Twiggy Genie backend service.
  - Never expose the inference engine unauthenticated to the public internet.
- **Operational Readiness:**
  - Container startup/liveness probes targeting `/health` and authenticated `/v1/models`.
  - Bounded `max_tokens`, request timeouts (`REMOTE_AI_TIMEOUT`), graceful `SIGTERM`, and structured latency/error metrics (without logging prompts, JWTs, or API keys).
  - Horizontal scaling behind an internal load balancer when concurrent chat sessions grow.

---

## 3. Zero Code Changes Required to Switch Inference Host

The same `RemoteInferenceProvider` works against **any** OpenAI-compatible endpoint (`vLLM`, compatible managed endpoints, or deterministic `httpx.MockTransport` tests) solely by updating:

- `AI_PROVIDER=remote`
- `AI_ENVIRONMENT=production`
- `REMOTE_AI_BASE_URL=https://<private-inference-host>/v1`
- `REMOTE_AI_API_KEY=<secret-from-secret-manager>`
- `REMOTE_AI_MODEL=Qwen/Qwen2.5-7B-Instruct`

No Colab URLs, provider-specific SDK locks, or local model weights exist anywhere in the codebase.
