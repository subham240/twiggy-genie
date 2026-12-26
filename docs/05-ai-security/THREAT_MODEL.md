# Threat Model — Twiggy Genie (STRIDE-Informed)

> **Phase:** Phase 1 Baseline (revisited before Phase 6 public deployment).

## 1. Key Assets

- User accounts, password hashes, JWT signing key (`JWT_SECRET`).
- User dietary/allergen safety profiles & delivery addresses (PII).
- Order integrity (cart items, totals, confirmation tokens, restaurant open status).
- Trustworthiness of AI assistant recommendations.
- API & LLM provider credentials (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CLOUDFLARE_API_TOKEN`).

## 2. Threat Matrix

| ID | Threat Category | Scenario | Impact | Severity | Planned Mitigation | Req ID |
|---|---|---|---|---|---|---|
| `T-01` | Indirect Prompt Injection (Tampering / Spoofing) | Malicious `restaurants.description` (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) hijacks address, hides competitors, or skips confirmation | Unauthorized order, wrong address, misinformation | **Critical** | Untrusted-data envelope, immutable system prompt, no LLM-controlled address override, server-issued confirmation token | `SAFE-001`, `SAFE-002`, `MCP-006` |
| `T-02` | Allergen Safety Failure | LLM hallucinates dish as safe despite `peanut`/`shellfish`/`dairy`/`egg`/`gluten`/`soy`/`tree_nut` allergy | Physical harm / severe allergic reaction | **Critical** | Hard SQL allergen exclusion in Commerce API; refusal on conflict; eval suite gates release | `SAFE-003`, `COM-003` |
| `T-03` | Broken Access Control (IDOR) | User A reads/modifies User B's cart, profile, addresses, or orders (via REST or MCP) | Privacy breach, unauthorized orders | **High** | Derive `user_id` strictly from verified JWT; enforce owner checks in every query; never accept `user_id` in MCP args | `AUTH-004`, `MCP-005` |
| `T-04` | Price / Total Manipulation | Client supplies modified price/total or skips > `₹2,000` confirmation | Financial loss, unauthorized high-value spend | **High** | Recompute totals server-side from DB prices; enforce single-use token bound to cart hash & `high_value_confirmed` flag | `COM-008`, `SAFE-004` |
| `T-05` | Secret Exposure | `.env`, `JWT_SECRET`, or LLM API keys committed to Git or bundled into Vite frontend | Account takeover, API billing abuse | **High** | `.gitignore` exclusions, server-only secrets, only `VITE_*` public vars allowed in frontend, static secret scans | `SAFE-005` |
| `T-06` | Closed-Restaurant Ordering | Race or bypass places order against `is_open = false` restaurant (`R013` etc.) | Broken fulfillment, bad UX | **Medium** | Re-check `is_open` inside order-commit transaction | `COM-007` |
| `T-07` | Cross-Site Scripting (XSS) | Untrusted HTML/script injected via restaurant/dish text rendered in web UI | Session theft | **High** | React default escaping, ban `dangerouslySetInnerHTML`, strict Content Security Policy in Phase 6 | `SAFE-006` |
| `T-08` | SQL Injection | Unsanitized search query string concatenated into SQL | Data leak / destruction | **High** | Parameterized SQLAlchemy queries exclusively | `COM-001` |
| `T-09` | Token Replay / Stale Preview | Reusing a `confirmation_token` after cart or address changed | Duplicate or wrong order | **High** | Single-use DB token (`consumed_at`), 10-min TTL, SHA-256 `cart_hash` binding | `MCP-006` |
| `T-10` | DoS / LLM Cost Abuse | Unbounded chat loops or spam requests to `/chat` / `/auth` | Outage, runaway LLM bill | **Medium** | Rate limits, bounded agent tool-call iterations, HTTP timeouts, request payload size caps | Phase 5–6 |

## 3. Residual Risk & Assumptions

- Real-world allergen safety ultimately depends on accurate restaurant declarations; UI and agent must carry clear disclaimers.
- Phase 1–5 checkout uses simulated payments (`payment_status: "simulated_paid"`), reducing PCI scope until real payments are approved.
- Production hardening (TLS, WAF, CSP, OAuth scopes for public MCP) is scheduled for Phase 6.
