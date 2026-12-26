"""MCP Tool 4: view_cart — Retrieve the authenticated user's active cart."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from app.services.cart_service import CartService

from ..dependencies import (
    get_backend_settings,
    get_db_session,
    require_authenticated_principal,
)
from ..schemas.cart import CartOutput
from ..utils.errors import handle_service_exception
from .add_to_cart import _map_cart_output


def register(mcp: MCPServer) -> None:
    @mcp.tool(
        name="view_cart",
        description=(
            "Retrieve the authenticated user's active cart including items, quantities, "
            "authoritative unit prices, line totals, subtotal, estimated delivery fee, total, "
            "and budget/high-value (> ₹2,000) warnings."
        ),
    )
    def view_cart() -> CartOutput:
        principal = require_authenticated_principal()
        try:
            with get_db_session() as session:
                service = CartService(session, get_backend_settings())
                cart_resp = service.get_active_cart(principal.user_id)
                return _map_cart_output(cart_resp)
        except Exception as exc:
            handle_service_exception(exc)
