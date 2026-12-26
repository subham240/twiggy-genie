# MCP Transport Specification — Twiggy Genie (Phase 5)

## 1. Streamable HTTP Configuration

- **SDK API:** `MCPServer.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True, transport_security=TransportSecuritySettings(...))` (`mcp 2.4.1`).
- **Endpoint:** `POST/GET/DELETE /mcp` (default local URL: `http://127.0.0.1:8001/mcp`).
- **Health endpoint:** `GET /health` (unauthenticated liveness probe returning transport metadata).
- **Stateless JSON responses:** Every request is self-contained with its own Bearer JWT and returns JSON responses (`application/json`) — no sticky server session required.

## 2. Host & Origin Security

Protected by SDK-native `TransportSecuritySettings`:
- `enable_dns_rebinding_protection = True`
- `validate_host = True` against `allowed_hosts` (defaults to `127.0.0.1:*`, `localhost:*`, `<MCP_HOST>:*`, `testserver`).
- `validate_origin = True` against `allowed_origins` (`MCP_ALLOWED_ORIGINS` env var). Disallowed `Origin` headers receive HTTP `403`.

## 3. CORS Configuration

Browser-accessible deployments allow only origins listed in `MCP_ALLOWED_ORIGINS` with explicit headers (`Authorization`, `Content-Type`, `Accept`, `Mcp-Session-Id`, `MCP-Protocol-Version`).
