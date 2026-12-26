"""MCP Tool 8: cancel_order — Cancel an eligible order owned by the authenticated user."""

from __future__ import annotations

import re

from mcp.server.mcpserver import MCPServer

from app.services.order_service import OrderService

from ..dependencies import (
    get_backend_settings,
    get_db_session,
    require_authenticated_principal,
)
from ..schemas.order import CancelOrderOutput
from ..utils.errors import handle_service_exception, raise_tool_error
from ..utils.serialization import to_json_dict

_ORDER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def register(mcp: MCPServer) -> None:
    @mcp.tool(
        name="cancel_order",
        description=(
            "Cancel an order owned by the authenticated user when its current status permits "
            "cancellation (PLACED or ACCEPTED only). Rejects cancellation of preparing, "
            "out-for-delivery, delivered, or already-cancelled orders."
        ),
    )
    def cancel_order(
        order_id: str,
        cancellation_reason: str | None = None,
    ) -> CancelOrderOutput:
        principal = require_authenticated_principal()
        oid = order_id.strip()
        if not _ORDER_ID_RE.match(oid):
            raise_tool_error("VALIDATION_ERROR", "Invalid order_id format.", status_code=422)

        try:
            with get_db_session() as session:
                service = OrderService(session, get_backend_settings())
                order = service.cancel_order(
                    principal.user_id,
                    oid,
                    reason=cancellation_reason,
                )
                data = to_json_dict(order)
                return CancelOrderOutput(
                    order_number=data["order_number"],
                    status=data["status"],
                    restaurant_id=data["restaurant_id"],
                    restaurant_name=data["restaurant_name"],
                    total_inr=data["total_inr"],
                    is_cancellable=data["is_cancellable"],
                    updated_at=data["updated_at"],
                )
        except Exception as exc:
            handle_service_exception(exc)
