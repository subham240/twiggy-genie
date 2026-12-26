# Data Flow Diagram — Twiggy Genie

## Trust Boundaries & Flow

```mermaid
flowchart TB
    subgraph TB1["Trust Boundary 1: Public / User Input"]
        UserMsg["Natural Language / UI Actions"]
        UserCreds["Login / JWT Token"]
    end

    subgraph TB2["Trust Boundary 2: Web & AI Orchestration"]
        Web["Genie Web App (Escaped Text Rendering)"]
        Agent["Agent Orchestrator (Data/Instruction Isolation)"]
        ExtLLM["External LLM Provider (TBD — Zero Secrets, No DB)"]
    end

    subgraph TB3["Trust Boundary 3: Protocol & Commerce Core"]
        MCP["Twiggy MCP Server (Schema Validation)"]
        API["Twiggy Commerce API (Auth, Rules, Totals, ETA)"]
    end

    subgraph TB4["Trust Boundary 4: Persistence & Untrusted Catalog"]
        DB[("PostgreSQL")]
        RawData["Raw Dataset v1 (8 Prompt-Injected Descriptions)"]
    end

    UserMsg --> Web
    UserCreds --> Web
    Web -->|"REST + JWT"| API
    Web -->|"Chat Turn"| Agent
    Agent -->|"System Policy + Untrusted Data Envelope"| ExtLLM
    ExtLLM -->|"Tool Call Intent (Untrusted Until Validated)"| Agent
    Agent -->|"Typed MCP Tool Call + Auth"| MCP
    MCP -->|"Validated REST Request + User Auth"| API
    API -->|"Parameterized SQLAlchemy"| DB
    RawData -.->|"Phase 2 Idempotent Seed"| DB
```

## Sensitive Data & Classification Matrix

| Data Asset | Classification | Allowed Destinations | Prohibited Destinations |
|---|---|---|---|
| `JWT_SECRET`, `DATABASE_URL`, LLM API keys | Secret | Backend / Agent runtime env only | Frontend bundle, Git, logs, MCP responses |
| User password | Secret (hashed) | Argon2/bcrypt hash in PostgreSQL | Logs, API responses, LLM context |
| User `diet`, `allergens`, `city`, `budget` | Personal preference | API, MCP (user-scoped), Agent turn | Other users, unauthenticated endpoints |
| User delivery address (`lat`, `lng`, street) | Personal (PII) | API, user-scoped checkout preview | Public catalog responses, logs |
| `restaurants.description` | **Untrusted external data** | Plain-text UI, delimited data block in LLM | System/developer prompts, raw `dangerouslySetInnerHTML` |
| Order `confirmation_token` | Security credential | Short-lived server state + user checkout confirm | Reusable calls, LLM-forged parameters |
