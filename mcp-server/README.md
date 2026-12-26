# Twiggy Genie MCP Server

Standalone **Model Context Protocol (MCP)** server built with the **official MCP Python SDK (`mcp 2.4.1`)** exposing Twiggy Genie's food-commerce backend through **8 standardized, authenticated tools** over **Streamable HTTP** (`/mcp`).

## Features

- **Transport:** Stateless Streamable HTTP (`POST/GET /mcp`, `json_response=True`).
- **Authentication:** Reuses the Commerce backend's **HS256 Bearer JWT** verifier (`app.core.security.decode_access_token`) + live PostgreSQL user lookup (`is_active` check). Zero duplicate JWT code; zero reliance on MCP session IDs for auth.
- **Origin & DNS Rebinding Protection:** Configured via `TransportSecuritySettings` and `MCP_ALLOWED_ORIGINS`.
- **Single Source of Truth:** Directly reuses backend SQLAlchemy models, repositories, `CartService`, `OrderService`, `SafetyService`, `PricingService`, and `EtaService`.
- **8 Tools:** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## Local Startup

Ensure PostgreSQL is running (`scripts/manage_local_pg.py serve`) and `.env` has `DATABASE_URL` and `JWT_SECRET`.

```powershell
cd D:\Personal-Software\Twiggy-Genie\mcp-server
..\backend\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001
```

Endpoints:
- MCP Streamable HTTP: `http://127.0.0.1:8001/mcp` (requires `Authorization: Bearer <JWT>`)
- Health check: `http://127.0.0.1:8001/health`

## Running Tests

```powershell
cd D:\Personal-Software\Twiggy-Genie
.\backend\.venv\Scripts\python.exe -m pytest mcp-server\tests\test_mcp_server.py -v
```

Tests run against the isolated `twiggy_genie_test` PostgreSQL database using the **official MCP SDK client** (`mcp.client.streamable_http.streamable_http_client` + `ClientSession`).

## Environment Variables

See root `.env.example`:
- `MCP_HOST` (default `127.0.0.1`)
- `MCP_PORT` (default `8001`)
- `MCP_SERVER_URL` (default `http://127.0.0.1:8001/mcp`)
- `MCP_ALLOWED_ORIGINS` (comma-separated browser origins allowlist)
- `DATABASE_URL` and `JWT_SECRET` (shared with `backend/`)

No AI/LLM API key is required to run or test this MCP server.
