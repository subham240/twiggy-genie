"""Standalone entrypoint for Twiggy Genie MCP Server (`uvicorn main:app --port 8001`).

Loads `mcp-server/app` under a distinct package name (`twiggy_mcp`) so it never
collides with `backend/app`, allowing direct reuse of backend SQLAlchemy models,
security verification, and commerce services without duplicating business logic.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = MCP_ROOT.parent
BACKEND_DIR = PROJECT_ROOT / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _load_mcp_package() -> object:
    pkg_name = "twiggy_mcp"
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]
    pkg_dir = MCP_ROOT / "app"
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = module
    spec.loader.exec_module(module)
    return module


_load_mcp_package()
from twiggy_mcp.server import create_asgi_app, create_mcp_server  # noqa: E402

app = create_asgi_app()

if __name__ == "__main__":
    import uvicorn

    from twiggy_mcp.config import get_mcp_settings

    cfg = get_mcp_settings()
    uvicorn.run(app, host=cfg.host, port=cfg.port)
