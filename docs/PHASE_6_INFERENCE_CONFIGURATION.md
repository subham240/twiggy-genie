# Twiggy Genie — Phase 6 Remote Inference Configuration Guide (Stage 6C)

All AI inference configuration lives strictly on the **backend** (`backend/app/core/config.py` and `.env`).  
**Never** expose `REMOTE_AI_API_KEY`, `JWT_SECRET`, or `DATABASE_URL` to `apps/genie-web`.

---

## 1. Environment Variables (`.env.example`)

Unused `GEMINI_*`, `GROQ_*`, `OPENROUTER_*`, and `CLOUDFLARE_API_TOKEN` placeholders were removed in Stage 6C and replaced with the portable `REMOTE_AI_*` contract:

| Variable | Default | Description |
| --- | --- | --- |
| `AI_PROVIDER` | `mock` | `mock` (offline deterministic dev/tests) or `remote` (authenticated OpenAI-compatible endpoint) |
| `AI_ENVIRONMENT` | `development` | `development` or `production` (`production` **enforces** non-empty `REMOTE_AI_API_KEY`) |
| `REMOTE_AI_BASE_URL` | `""` | Base URL including `/v1` (e.g., `https://inference.internal.example/v1`); must be `http://` or `https://` |
| `REMOTE_AI_API_KEY` | `""` | Bearer token sent in `Authorization: Bearer ...` (never logged, redacted from errors) |
| `REMOTE_AI_MODEL` | `""` | Exact served model ID (e.g., `Qwen/Qwen2.5-7B-Instruct`) |
| `REMOTE_AI_TIMEOUT` | `180` | Remote inference HTTP timeout in seconds (`5..600`) |
| `REMOTE_AI_TEMPERATURE` | `0.0` | Sampling temperature (`0.0` recommended for deterministic tool calling) |
| `REMOTE_AI_REPETITION_PENALTY` | `None` | Optional (`1.0..2.0`) mitigation for greedy repetition loops on quantized checkpoints |
| `AI_REQUEST_TIMEOUT` | `90` | General agent/MCP timeout in seconds |
| `AI_MAX_TOOL_ROUNDS` | `4` | Maximum multi-round tool calls per turn |
| `AI_MAX_OUTPUT_TOKENS` | `512` | Maximum generated tokens per round |
| `AI_MAX_RETRIES` | `2` | Bounded retries for transient `429`/`5xx`/network errors (`401`/`403`/`400` never retried) |
| `AI_CONTEXT_MAX_MESSAGES` | `20` | Rolling conversation window size before deterministic summarization |

---

## 2. Backend Endpoints Added in Stage 6C

| Method & Path | Auth | Purpose |
| --- | --- | --- |
| `GET /api/agent/status` | Public safe metadata | Returns `provider`, `model`, `environment`, `available`, `supports_tools`, `supports_streaming`, `detail` (incl. health-check latency), and `quota_remaining="unknown"`. Never exposes secrets. |
| `POST /api/agent/chat` | Bearer JWT | Existing non-streaming turn endpoint, now backed by `provider_factory.build_provider(settings)` and Stage 6B guardrails. Maps `ProviderError` to `503`/`504`. |
| `POST /api/agent/chat/stream` | Bearer JWT | New SSE streaming endpoint emitting `status`, `text_delta`, `tool_call`, `tool_result`, `warning`, `error`, and `done` frames. |

---

## 3. Tool Calling & Qwen Compatibility

`RemoteInferenceProvider` supports both:
1. Standard OpenAI-compatible structured `message.tool_calls` (and streamed chunked `delta.tool_calls` assembled by `index`).
2. Qwen2.5 inline `<tool_call>{...}</tool_call>` fallback parsing when an inference server returns XML-tagged JSON inside `message.content` (tags are stripped from user-visible text and buffered during streaming).
