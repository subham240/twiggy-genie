# MCP Architecture — Twiggy Genie (Phase 5)

> **Status:** Implemented & Verified in Phase 5  
> **SDK:** Official MCP Python SDK **`mcp 2.4.1`** (`from mcp.server.mcpserver import MCPServer`)  
> **Transport:** Stateless **Streamable HTTP** at `/mcp` (`json_response=True`)  
> **Note:** In `mcp 2.x`, the v1 `FastMCP` class was renamed to `MCPServer`.

## 1. Component Architecture

```mermaid
flowchart LR
    Client["External MCP Clients / Official SDK Client"] -->|"Streamable HTTP + Bearer JWT"| MW["BearerJWTAuthMiddleware (/mcp)"]
    MW -->|"Host/Origin Check (TransportSecuritySettings)"| MCP["MCPServer (8 Typed Tools)"]
    MCP -->|"Per-Request ContextVar Principal"| Services["Backend Commerce Services (CartService, OrderService, Repos)"]
    Services -->|"SQLAlchemy 2.x"| PG[("PostgreSQL 16")]
```

## 2. Package Layout (`mcp-server/`)

```text
mcp-server/
├── main.py                         # Loads mcp-server/app as 'twiggy_mcp' (zero collision with backend/app)
├── requirements.txt                # mcp>=2.4.0,<3.0.0 + backend requirements
├── README.md
├── app/
│   ├── server.py                   # MCPServer creation, TransportSecuritySettings, /health, CORS, Auth MW
│   ├── auth.py                     # BearerJWTAuthMiddleware reusing backend decode_access_token
│   ├── config.py                   # MCP_HOST, MCP_PORT, MCP_SERVER_URL, MCP_ALLOWED_ORIGINS
│   ├── context.py                  # ContextVar AuthenticatedPrincipal (independent of MCP session ID)
│   ├── dependencies.py             # SQLAlchemy session lifecycle & principal lookup
│   ├── schemas/                    # Typed Pydantic output models for all 8 tools
│   ├── tools/                      # One module per tool (8 total)
│   └── utils/                      # Structured ToolError mapping & JSON serialization
└── tests/
    └── test_mcp_server.py          # Official MCP client E2E tests on isolated twiggy_genie_test
```

## 3. Why `twiggy_mcp` Loader in `main.py`?

Both `backend/app` and `mcp-server/app` follow the conventional `app/` directory layout. Loading `mcp-server/app` under package alias `twiggy_mcp` via `importlib` eliminates module-name collisions so MCP tools import `app.services.*`, `app.repositories.*`, and `app.core.security` directly — **zero duplicated business logic, zero duplicated JWT logic, zero duplicated safety rules**.
