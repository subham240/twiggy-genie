"""Vercel Python Serverless Function entrypoint serving Twiggy Genie FastAPI + MCP."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"

for _p in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# On Vercel, point internal MCP calls at the deployed HTTPS origin when not explicitly set
_vercel_prod_host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL", "").strip()
_vercel_host = _vercel_prod_host or os.environ.get("VERCEL_URL", "").strip()
if _vercel_host:
    os.environ.setdefault("MCP_SERVER_URL", f"https://{_vercel_host}/mcp")
    _existing_hosts = os.environ.get("MCP_ALLOWED_HOSTS", "127.0.0.1:*,localhost:*")
    if _vercel_host not in _existing_hosts:
        os.environ["MCP_ALLOWED_HOSTS"] = f"{_existing_hosts},{_vercel_host},*.vercel.app"

from app.combined import app  # noqa: E402, F401
