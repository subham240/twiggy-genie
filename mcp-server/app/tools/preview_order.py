"""MCP Tool 5: preview_order — Generate a secure single-use confirmation_id without ordering."""

from __future__ import annotations

import uuid

from mcp.server.mcpserver import MCPServer

from app.services.order_service import OrderService

from ..dependencies import (
    get_backend_settings,
    get_db_session,
    require_authenticated_principal,
)
from ..schemas.order import PreviewOrderOutput
from ..utils.errors import handle_service_exception, raise_tool_error
from ..utils.serialization import to_json_dict


def register(mcp: MCPServer) -> None:
    @mcp.tool(
        name="preview_order",
        description=(
            "Create a secure order preview for the authenticated user's active cart and owned "
            "delivery address_id. Revalidates prices, availability, diet, allergens, ETA, budget, "
            "and the > ₹2,000 extra-confirmation rule. Returns a short-lived single-use "
            "confirmation_id. IMPORTANT: Previewing does NOT place the order; always ask the user "
            "to confirm explicitly before calling place_order."
        ),
    )
    def preview_order(address_id: str) -> PreviewOrderOutput:
        principal = require_authenticated_principal()
        try:
            parsed_address_id = uuid.UUID(address_id.strip())
        except ValueError:
            raise_tool_error(
                "VALIDATION_ERROR", "address_id must be a valid UUID.", status_code=422
            )

        try:
            with get_db_session() as session:
                service = OrderService(session, get_backend_settings())
                preview = service.preview_order(
                    principal.user_id,
                    address_id=parsed_address_id,
                )
                return PreviewOrderOutput(**to_json_dict(preview))
        except Exception as exc:
            handle_service_exception(exc)
