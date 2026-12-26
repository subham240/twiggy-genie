"""MCP Tool 7: track_order — Retrieve status and event history for an owned order."""

from __future__ import annotations

import re

from mcp.server.mcpserver import MCPServer

from app.services.order_service import OrderService

from ..dependencies import (
    get_backend_settings,
    get_db_session,
    require_authenticated_principal,
)
from ..schemas.order import TrackOrderOutput
from ..utils.errors import handle_service_exception, raise_tool_error
from ..utils.serialization import to_json_dict

_ORDER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def register(mcp: MCPServer) -> None:
    @mcp.tool(
        name="track_order",
        description=(
            "Retrieve the current status, items, total, estimated delivery time, cancellation "
            "eligibility, and auditable event history for an order owned by the authenticated user "
            "(using public order_id such as 'TWG-20261222-XXXXXXXX')."
        ),
    )
    def track_order(order_id: str) -> TrackOrderOutput:
        principal = require_authenticated_principal()
        oid = order_id.strip()
        if not _ORDER_ID_RE.match(oid):
            raise_tool_error("VALIDATION_ERROR", "Invalid order_id format.", status_code=422)

        try:
            with get_db_session() as session:
                service = OrderService(session, get_backend_settings())
                tracking = service.track_order(principal.user_id, oid)
                return TrackOrderOutput(**to_json_dict(tracking))
        except Exception as exc:
            handle_service_exception(exc)
