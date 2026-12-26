"""MCP tool registration package."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from . import (
    add_to_cart,
    cancel_order,
    get_menu,
    place_order,
    preview_order,
    search_restaurants,
    track_order,
    view_cart,
)


def register_all_tools(mcp: MCPServer) -> None:
    """Register all 8 standardized Twiggy Genie MCP tools."""
    search_restaurants.register(mcp)
    get_menu.register(mcp)
    add_to_cart.register(mcp)
    view_cart.register(mcp)
    preview_order.register(mcp)
    place_order.register(mcp)
    track_order.register(mcp)
    cancel_order.register(mcp)
