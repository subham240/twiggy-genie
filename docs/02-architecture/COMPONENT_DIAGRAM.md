# Component Diagram — Twiggy Genie

```mermaid
flowchart TB
    subgraph WebClient["apps/genie-web (React + TypeScript + Vite)"]
        Pages["Pages (Discover, Menu, Cart, Orders, Profile)"]
        ChatUI["Genie Chat Panel"]
        APIClient["Typed REST Client"]
    end

    subgraph External["External MCP Clients"]
        ChatGPT["ChatGPT-compatible Client"]
        Claude["Claude-compatible Client"]
        Gemini["Gemini-compatible Client"]
    end

    subgraph MCP["mcp-server (Python MCP SDK)"]
        Transport["Streamable HTTP Endpoint"]
        Tools["Typed MCP Tools (Discovery, ETA, Cart, Orders)"]
        MCPClient["Commerce API HTTP Client"]
    end

    subgraph AgentSvc["agent (Provider-Independent Orchestrator)"]
        Router["Turn Orchestrator"]
        Guard["Safety & Untrusted-Data Wrapper"]
        Adapter["LLM Provider Adapter (TBD)"]
    end

    subgraph Backend["backend (FastAPI Commerce API)"]
        Routers["api/ (REST Routers)"]
        Services["services/ (Catalog, Filter, ETA, Cart, Order, Auth)"]
        Repos["repositories/ (SQLAlchemy Queries)"]
        Models["models/ (ORM Entities)"]
        DB[("PostgreSQL")]
    end

    Pages --> APIClient
    ChatUI --> Router
    APIClient -->|"HTTPS + JWT"| Routers

    ChatGPT -->|"Streamable HTTP + Auth"| Transport
    Claude -->|"Streamable HTTP + Auth"| Transport
    Gemini -->|"Streamable HTTP + Auth"| Transport

    Router --> Guard
    Guard --> Adapter
    Router -->|"Streamable HTTP + Auth"| Transport

    Transport --> Tools
    Tools --> MCPClient
    MCPClient -->|"HTTPS + User Auth Context"| Routers

    Routers --> Services
    Services --> Repos
    Repos --> Models
    Models --> DB
```

## Component Boundaries Summary

- **`apps/genie-web`:** Presentation & user interaction only. Never stores secrets or computes authoritative order totals.
- **`mcp-server`:** Protocol translation (MCP JSON-RPC over Streamable HTTP ↔ Commerce REST API). No DB credentials.
- **`agent`:** Natural language → tool orchestration + untrusted-data framing. No direct DB access; cannot bypass confirmation token checks.
- **`backend`:** Single authoritative gatekeeper for auth, catalog truth, allergen safety, closed-restaurant blocking, ETA, and order commits.
