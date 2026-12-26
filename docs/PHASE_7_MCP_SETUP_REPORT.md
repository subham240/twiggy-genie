# Twiggy Genie — Phase 7 MCP Toolkit Setup & Audit Report

**Status:** Initial MCP audit complete — **Phase 7 frontend implementation has NOT started.**  
**Date:** 2026-12-23  
**Budget Policy:** Strictly **₹0 / month** (free/open-source tiers only; no paid plans, subscriptions, or billing activations).  
**Local Runtime Checked:** Node `v22.23.2`, npm `10.9.8`, npx `10.9.8` · `apps/genie-web/` is currently the minimal Phase 1 shell (`6` files in `src/`).

---

## 1. Requested & Discovered MCP Integrations Audit

| Integration | Endpoint / Package | Session Status | Auth / Billing (₹0 Check) | Live Verification Result |
| --- | --- | --- | --- | --- |
| **Figma MCP** | `https://mcp.figma.com/mcp` (`figma_figma`) | **ACTIVE & CONNECTED** | OAuth authenticated · **Starter tier (₹0)** · Seat: `View` (`code_layers_enabled: true`, `specs_enabled: true`) | **PASS** — `whoami` returned handle `Subham Acharya` |
| **Google Stitch MCP** | `https://stitch.googleapis.com/mcp` | **INACTIVE** *(schema cache exists on disk at `mcp/StitchMCP/`, not loaded in session)* | Free tier (~350 generations/mo, no credit card) · Requires Stitch API key (`X-Goog-Api-Key`) or plugin sign-in | Not tested (plugin not enabled in session) — available in Marketplace as **`Stitch Design`** (`antigravity-plugins-official/plugin/stitch`) |
| **shadcn/ui MCP** | `ui.shadcn.com/docs/mcp` (`shadcn@latest mcp init`) | **NOT INSTALLED** | **Free & open source** (no API key or card for public registry; no Marketplace plugin) | Not configured yet (requires `components.json` inside `apps/genie-web/`) |
| **Playwright MCP** | `@playwright/mcp` | **NOT INSTALLED** | **Free & open source** (no API key or card; no Marketplace plugin) | Not configured yet; built-in Antigravity **`browser` subagent** is available immediately at ₹0 |
| **Context7 MCP** | `https://mcp.context7.com/mcp` (`context7_context7`) | **ACTIVE & CONNECTED** | Free tier (**1,000 API calls/mo**, no card) | **PASS** — `resolve-library-id("Tailwind CSS")` returned `/tailwindlabs/tailwindcss.com` (2,385 snippets) |
| **21st MCP** *(bonus, pre-installed)* | `21st` | **ACTIVE & CONNECTED** | Free read-only `check` verified | **PASS** — `21st/check` returned `No findings in 1 file.` |
| **Mobbin MCP** *(bonus, pre-installed)* | `mobbin_mobbin` | **ACTIVE — BLOCKED** | **Requires paid plan** | **BLOCKED** — `list_collections` failed with paid-plan error (**excluded from Phase 7 under ₹0 policy**) |
| **Chrome DevTools MCP** *(bonus alternative)* | `antigravity-plugins-official/plugin/chrome-devtools-plugin` | **INACTIVE** *(schema cache exists on disk at `mcp/chrome_devtools/`)* | **Free & open source** | Not tested (available in Marketplace as alternative/complement to Playwright MCP) |
| **Other active non-UI MCPs** | `colab-mcp`, `vercel-plugin_vercel`, science MCPs | Active (unrelated to Phase 7 UI) | n/a | Not used for Phase 7 UI (`colab-mcp` reserved for Stage 6B only; no Vercel deploy) |

---

## 2. Live Tool Verification Log

1. **`figma_figma / whoami`** — **SUCCEEDED**
   - Account: `Subham Acharya` (`team::1528329922939551005`, `starter` tier, `admin` role, `View` seat).
   - Capabilities available for Phase 7: read design context, screenshots, variable defs, metadata, and Code Connect (`get_design_context`, `get_screenshot`, `get_variable_defs`, `get_metadata`).
   - *Note:* Do **not** create or modify Figma files without explicit user approval (and starter `View` seat is best treated read-only).
2. **`21st / check`** — **SUCCEEDED**
   - Free read-only UI design review tool (motion, responsive layout, typography, design tokens, interaction, accessibility) ready for Phase 7 code reviews.
3. **`mobbin_mobbin / list_collections`** — **FAILED (PAID PLAN REQUIRED)**
   - Exact error: `Mobbin MCP requires a paid plan.`
   - Under the strict ₹0/month rule, Mobbin MCP will **not** be used. Use live public design references (`ubereats.com`, `doordash.com`, `deliveroo.co.uk`, `linear.app`, `stripe.com`, `baymard.com`) via Stitch/browser research instead.
4. **Local MCP configuration check:**
   - `%USERPROFILE%\.gemini\antigravity\mcp_config.json` does **not** currently exist (`False`). No existing MCP config was modified or overwritten.

---

## 3. Setup Steps for Missing Integrations (User-Controlled, ₹0)

To preserve security and avoid modifying global MCP settings unprompted:

1. **Google Stitch Design (`antigravity-plugins-official/plugin/stitch`)** — Add from the Marketplace card presented in chat and complete authentication / Stitch API key setup in the Plugins Manager (free tier, no card).
2. **Context7 (`antigravity-plugins-partners/plugin/context7`)** — Add from the Marketplace card presented in chat and sign in (free tier: 1,000 calls/month, no card).
3. **Chrome DevTools (`antigravity-plugins-official/plugin/chrome-devtools-plugin`)** *(optional)* — Install from the Marketplace if you want Lighthouse/console/network MCP audits alongside the built-in `browser` subagent.
4. **shadcn/ui MCP (optional, local CLI):** After Milestone 1 initializes Tailwind v4 / `components.json` inside `apps/genie-web/`, run:
   ```powershell
   npx shadcn@latest mcp init
   ```
   (Free public registry only; do **not** configure any paid registry.)
5. **Playwright MCP (optional, local CLI):** If desired alongside the built-in `browser` subagent, configure `@playwright/mcp` (free/open source, Node `v22.23.2` already installed):
   ```json
   {
     "mcpServers": {
       "playwright": {
         "command": "npx",
         "args": ["-y", "@playwright/mcp@latest"]
       }
     }
   }
   ```
   *(Back up any existing `mcp_config.json` before editing.)*

---

## 4. Recommended Phase 7 Workflow (With Available + Optional MCPs)

```text
1. DESIGN RESEARCH     → Study Uber Eats, DoorDash, Deliveroo, Linear, Stripe & Baymard UX
                         (use built-in browser/web search — NOT paid Mobbin MCP)
2. STITCH EXPLORATION  → Once Stitch Design plugin is added: explore Culinary Luxury ×
                         Intelligent Futurism concepts (Landing, Discovery, Menu, Genie, Checkout)
3. FIGMA CONTEXT       → Read existing Figma tokens/frames if you share a file URL (read-only)
4. DESIGN SYSTEM       → Build original Twiggy Genie tokens (warm ivory, charcoal, coral/orange,
                         fresh green + dark mode) & accessible UI primitives (optionally via
                         shadcn/ui CLI + Context7 docs for React 19 / Tailwind v4 / Vite 6)
5. REACT MILESTONES    → Implement Milestones 1–7 incrementally in apps/genie-web/
                         (review UI code with 21st/check after each milestone)
6. BACKEND INTEGRATION → Connect real FastAPI REST + SSE (/api/agent/chat/stream) + /api/agent/status
7. BROWSER TESTING     → Launch local backend + Vite dev server, inspect & capture desktop/tablet/
                         mobile screenshots via built-in browser subagent (and Playwright/DevTools
                         MCP if enabled), fix defects, run full backend + MCP regression suite
```

---

## 5. Readiness Summary & Gate

- **Ready right now (₹0):** `figma_figma` (read-only connected), `21st` (design review/components), built-in `browser` subagent (visual verification & screenshots), Node `22.23.2` / npm `10.9.8`.
- **Add from Marketplace (recommended, ₹0):** `Stitch Design` and `Context7` (plus optional `Chrome DevTools`).
- **Excluded (paid):** `mobbin_mobbin` (requires paid plan).
- **Optional CLI setup (₹0):** `shadcn/ui` MCP and `@playwright/mcp`.
- **Phase 7 implementation:** **NOT started.** Zero files under `apps/genie-web/` were modified; zero backend, DB, MCP, or safety code touched.

**Stopping here per Section 8. Waiting for your approval (and optional plugin installs) before beginning Milestone 1.**
