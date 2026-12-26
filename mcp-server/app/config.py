"""Configuration loader for the Twiggy Genie MCP Server (reuses backend Settings)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402


@dataclass(frozen=True)
class MCPSettings:
    """MCP server transport and origin-security settings."""

    host: str
    port: int
    server_url: str
    allowed_origins: list[str]
    allowed_hosts: list[str]
    backend: Settings


@lru_cache(maxsize=1)
def get_mcp_settings() -> MCPSettings:
    backend = get_settings()
    host = os.environ.get("MCP_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.environ.get("MCP_PORT", "8001"))
    server_url = (
        os.environ.get("MCP_SERVER_URL", f"http://{host}:{port}/mcp").strip()
        or f"http://{host}:{port}/mcp"
    )
    raw_origins = os.environ.get(
        "MCP_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
    raw_hosts = os.environ.get(
        "MCP_ALLOWED_HOSTS",
        f"127.0.0.1:*,localhost:*,{host}:*,testserver",
    )
    allowed_hosts = [h.strip() for h in raw_hosts.split(",") if h.strip()]

    return MCPSettings(
        host=host,
        port=port,
        server_url=server_url,
        allowed_origins=allowed_origins,
        allowed_hosts=allowed_hosts,
        backend=backend,
    )
