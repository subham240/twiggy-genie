"""MCP Tool 3: add_to_cart — Add a dish to the authenticated user's cart."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from app.services.cart_service import CartService

from ..dependencies import (
    get_backend_settings,
    get_db_session,
    require_authenticated_principal,
)
from ..schemas.cart import CartBudgetInfo, CartLineItem, CartOutput
from ..utils.errors import handle_service_exception


def _map_cart_output(cart_resp) -> CartOutput:
    return CartOutput(
        cart_id=str(cart_resp.cart_id),
        status=cart_resp.status,
        restaurant_id=cart_resp.restaurant_id,
        restaurant_name=cart_resp.restaurant_name,
        items=[
            CartLineItem(
                item_id=str(it.id),
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                restaurant_id=it.restaurant_id,
                restaurant_name=it.restaurant_name,
                quantity=it.quantity,
                unit_price_inr=it.unit_price_inr,
                line_total_inr=it.line_total_inr,
                veg_type=it.veg_type,
                allergens=it.allergens,
            )
            for it in cart_resp.items
        ],
        subtotal_inr=cart_resp.subtotal_inr,
        delivery_fee_inr=cart_resp.delivery_fee_inr,
        delivery_fee_is_estimate=cart_resp.delivery_fee_is_estimate,
        total_inr=cart_resp.total_inr,
        budget=CartBudgetInfo(**cart_resp.budget.model_dump()),
        allergen_disclaimer=cart_resp.allergen_disclaimer,
    )


def register(mcp: MCPServer) -> None:
    @mcp.tool(
        name="add_to_cart",
        description=(
            "Add a dish (e.g. dish_id='D0001') with quantity (1..50) to the authenticated user's "
            "active cart. Enforces backend dish/restaurant availability, single-restaurant cart, "
            "authoritative DB pricing, dietary preferences, and allergen restrictions."
        ),
    )
    def add_to_cart(dish_id: str, quantity: int = 1) -> CartOutput:
        principal = require_authenticated_principal()
        try:
            with get_db_session() as session:
                service = CartService(session, get_backend_settings())
                cart_resp = service.add_item(
                    principal.user_id,
                    dish_code=dish_id.strip(),
                    quantity=quantity,
                )
                return _map_cart_output(cart_resp)
        except Exception as exc:
            handle_service_exception(exc)
