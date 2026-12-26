"""MCP Tool 6: place_order — Place an order using a valid single-use confirmation_id."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from app.services.order_service import OrderService

from ..dependencies import (
    get_backend_settings,
    get_db_session,
    require_authenticated_principal,
)
from ..schemas.order import PlaceOrderOutput
from ..utils.errors import handle_service_exception, raise_tool_error
from ..utils.serialization import to_json_dict


def register(mcp: MCPServer) -> None:
    @mcp.tool(
        name="place_order",
        description=(
            "Place an order using a valid single-use confirmation_id returned by preview_order "
            "AFTER obtaining explicit user confirmation. For orders exceeding ₹2,000, "
            "high_value_confirmed=true must also be set after explicit additional confirmation. "
            "Never call this tool automatically after preview_order. Booleans like confirmed=true "
            "cannot replace a valid confirmation_id."
        ),
    )
    def place_order(
        confirmation_id: str,
        high_value_confirmed: bool = False,
    ) -> PlaceOrderOutput:
        principal = require_authenticated_principal()
        cid = confirmation_id.strip()
        if len(cid) < 16:
            raise_tool_error(
                "VALIDATION_ERROR",
                "A valid confirmation_id from preview_order is required.",
                status_code=422,
            )

        try:
            with get_db_session() as session:
                service = OrderService(session, get_backend_settings())
                order = service.place_order(
                    principal.user_id,
                    confirmation_id=cid,
                    high_value_confirmed=high_value_confirmed,
                )
                data = to_json_dict(order)
                return PlaceOrderOutput(
                    order_number=data["order_number"],
                    status=data["status"],
                    restaurant_id=data["restaurant_id"],
                    restaurant_name=data["restaurant_name"],
                    items=data["items"],
                    subtotal_inr=data["subtotal_inr"],
                    delivery_fee_inr=data["delivery_fee_inr"],
                    total_inr=data["total_inr"],
                    eta_minutes=data.get("eta_minutes"),
                    is_cancellable=data["is_cancellable"],
                    created_at=data["created_at"],
                )
        except Exception as exc:
            handle_service_exception(exc)
