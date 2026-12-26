"""Single-service ASGI entrypoint co-mounting FastAPI (`/api/*`) and MCP (`/mcp`).

Used by Vercel Python Functions (`api/index.py`) and Render Free Web Service (`render.yaml`)
so the Commerce API, AI Agent, and all 8 authenticated MCP tools run inside one deployment
without double cold-starts. Local development and existing tests continue using
`app.main:app` and `mcp-server/main.py`.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

from starlette.types import ASGIApp, Receive, Scope, Send

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MCP_ROOT = PROJECT_ROOT / "mcp-server"

# Ensure backend's MCP_SERVER_URL targets the co-mounted local loopback listener if unset
_port = os.environ.get("PORT", "10000")
os.environ.setdefault("MCP_SERVER_URL", f"http://127.0.0.1:{_port}/mcp")
os.environ.setdefault("MCP_HOST", "0.0.0.0")
os.environ.setdefault("MCP_PORT", _port)

from app.main import app as fastapi_app  # noqa: E402


def _ensure_mcp_package() -> None:
    """Load `twiggy_mcp` without colliding with `backend/app`."""
    pkg_name = "twiggy_mcp"
    if pkg_name not in sys.modules:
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


def _unwrap_starlette_app(asgi_app: Any) -> Any:
    """Walk wrapper middleware (`_app` / `app`) to locate the inner Starlette app."""
    cur = asgi_app
    for _ in range(5):
        if cur is None:
            return None
        if hasattr(cur, "router"):
            return cur
        cur = getattr(cur, "app", None) or getattr(cur, "_app", None)
    return None


def _build_mcp_asgi_app() -> tuple[ASGIApp, Any]:
    _ensure_mcp_package()
    from twiggy_mcp.server import create_asgi_app  # noqa: E402

    wrapped = create_asgi_app()
    inner = _unwrap_starlette_app(wrapped)
    return wrapped, inner


_mcp_app, _mcp_inner = _build_mcp_asgi_app()
_lifespan_active = False


class _CombinedASGIApp:
    """Routes `/mcp` to the authenticated MCP Streamable HTTP app and everything else to FastAPI."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        global _lifespan_active
        if scope["type"] == "lifespan":
            _lifespan_active = True
            try:
                if _mcp_inner is not None:
                    await _mcp_inner(scope, receive, send)
                else:
                    await fastapi_app(scope, receive, send)
            finally:
                _lifespan_active = False
            return

        path = scope.get("path", "")
        if path == "/mcp" or path.startswith("/mcp/"):
            # On serverless runtimes (e.g., Vercel) where ASGI lifespan isn't held open
            # across invocations, run a clean per-request lifespan for stateless HTTP MCP.
            if not _lifespan_active:
                req_mcp_app, req_mcp_inner = _build_mcp_asgi_app()
                if req_mcp_inner is not None and hasattr(req_mcp_inner, "router"):
                    async with req_mcp_inner.router.lifespan_context(req_mcp_inner):
                        await req_mcp_app(scope, receive, send)
                    return
                await req_mcp_app(scope, receive, send)
                return

            await _mcp_app(scope, receive, send)
            return

        await fastapi_app(scope, receive, send)


app: ASGIApp = _CombinedASGIApp()
