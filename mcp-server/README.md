# Twiggy Genie MCP Server

Standalone **Model Context Protocol (MCP)** server built with the **official MCP Python SDK (`mcp 2.4.1`)** exposing Twiggy Genie's food-commerce backend through **8 standardized, authenticated tools** over **Streamable HTTP** (`/mcp`).

- **Live Production MCP Endpoint:** `https://twiggy-genie-chi-bice.vercel.app/mcp`
- **Interactive Setup Guide (with 1-click token generator):** https://twiggy-genie-chi-bice.vercel.app/mcp-setup
- **No `Origin` header required** — verified live with official Python MCP SDK v2 (`streamable_http_client`).

---

## Step 1 — Get a Bearer Token

Call `POST /api/eval/token` to create a fresh isolated user profile and receive a signed HS256 JWT:

```bash
curl -X POST https://twiggy-genie-chi-bice.vercel.app/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

Response:
```json
{ "token": "<HS256_JWT_BEARER_TOKEN>" }
```

*(Or sign up / log in on the web app and copy your account token from `/mcp-setup`.)*

---

## Step 2 — Connect Your MCP Client

### Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "https://twiggy-genie-chi-bice.vercel.app/mcp",
      "headers": {
        "Authorization": "Bearer <TOKEN>"
      }
    }
  }
}
```

### Cursor (`.cursor/mcp.json`)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "type": "streamable-http",
      "url": "https://twiggy-genie-chi-bice.vercel.app/mcp",
      "headers": {
        "Authorization": "Bearer <TOKEN>"
      }
    }
  }
}
```

### MCP Inspector
- **Transport:** `Streamable HTTP`
- **URL:** `https://twiggy-genie-chi-bice.vercel.app/mcp`
- **Header:** `Authorization: Bearer <TOKEN>`

### Python MCP SDK v2
```python
import asyncio, httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_URL = "https://twiggy-genie-chi-bice.vercel.app/mcp"
TOKEN = "<TOKEN>"

async def main():
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {TOKEN}"}) as hc:
        async with streamable_http_client(MCP_URL, http_client=hc) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                print([t.name for t in (await session.list_tools()).tools])
                res = await session.call_tool(
                    "search_restaurants",
                    {"city": "Hyderabad", "query": "biriani"},
                )
                print(res.content[0].text)

asyncio.run(main())
```

---

## 8 Exposed MCP Tools

| Tool | Description |
|---|---|
| `search_restaurants` | Search by `city`, optional `cuisine`, **typo-tolerant `query`** (e.g. `"biriani"`, `"panir"`, `"dossa"`), `minimum_rating`, `maximum_budget`, `dietary_preference`, `available_only`. Matches actual available dishes first, returns `matching_dishes` (with ID & price INR), and returns an honest cross-city `availability_note` when not available. |
| `get_menu` | Retrieve a restaurant menu with optional **typo-tolerant `query`**, `dietary_preference`, `maximum_price`, `spice_level`, `exclude_allergens`. |
| `add_to_cart` | Add `1..50` units of a dish to the active cart (enforces closed-restaurant, diet, and allergen rules in code). |
| `view_cart` | Read active cart items, authoritative subtotal, delivery fee estimate, total, and budget warnings. |
| `preview_order` | Generate a server-side, single-use, hash-bound `confirmation_id` with ETA and total breakdown (`requires_high_value_confirmation` above ₹2,000). |
| `place_order` | Place an order using a valid unexpired `confirmation_id` (and `high_value_confirmed=true` above ₹2,000). |
| `track_order` | Read status & event audit trail (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`). |
| `cancel_order` | Cancel an eligible owned order. |

---

## Security & Architecture

- **Auth:** Reuses the Commerce backend's HS256 Bearer JWT verifier (`app.core.security.decode_access_token`) + live PostgreSQL user lookup (`is_active` check). Zero reliance on MCP session IDs for auth.
- **Origin & DNS Rebinding Protection:** Configured via `TransportSecuritySettings` and `MCP_ALLOWED_ORIGINS`.
- **Single Source of Truth:** Directly reuses backend SQLAlchemy models, repositories, `CartService`, `OrderService`, `SafetyService`, `PricingService`, and `EtaService`.

---

## Local Startup & Tests

```powershell
# Start standalone MCP server locally
cd D:\Personal-Software\Twiggy-Genie\mcp-server
..\backend\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001

# Run MCP test suite (isolated test DB)
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe -m pytest mcp-server\tests\test_mcp_server.py -v
```
