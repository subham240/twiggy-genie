# MCP Client Integration Guide — Twiggy Genie (Phase 5)

> **Verification status:** Verified end-to-end with the **official Python MCP SDK client (`mcp 2.4.1`, `streamable_http_client` + `ClientSession`)**. External hosted assistants (ChatGPT, Claude, Gemini) have **not** been live-connected yet — they require public HTTPS deployment and client-specific connector configuration (Phase 6+).

## 1. Endpoint & Authentication

- **Local URL:** `http://127.0.0.1:8001/mcp`
- **Transport:** Streamable HTTP (`stateless_http=True`, `json_response=True`)
- **Required Header:** `Authorization: Bearer <JWT>`

### Obtaining a Bearer Token (Local Dev / Eval)
- Standard user login: `POST http://127.0.0.1:8000/api/auth/login` → use `access_token`.
- Isolated evaluation user: `POST http://127.0.0.1:8000/api/eval/token` → use `token`.

## 2. Example Official Python Client Connection

```python
import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

headers = {"Authorization": f"Bearer {jwt_token}"}
async with httpx2.AsyncClient(headers=headers) as http_client:
    async with streamable_http_client("http://127.0.0.1:8001/mcp", http_client=http_client) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            tools = await session.list_tools()
            res = await session.call_tool("search_restaurants", {"city": "Bengaluru"})
```

## 3. External Assistant Notes (Unverified Until Public HTTPS Deployment)

- **ChatGPT / Claude / Gemini MCP connectors:** Support remote Streamable HTTP differently (some require public HTTPS + OAuth 2.1 / RFC 9728 metadata, while others allow custom Bearer headers). Phase 6+ deployment should evaluate whether an OAuth wrapper is required for specific commercial hosts.
