"""Authenticated shopping cart HTTP routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.commerce import CartItemAddRequest, CartItemUpdateRequest, CartResponse
from app.services.cart_service import CartError, CartService
from app.services.safety_service import SafetyViolationError

router = APIRouter(prefix="/api/cart", tags=["cart"])


def _get_cart_service(
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CartService:
    return CartService(session, settings)


@router.get("", response_model=CartResponse, summary="Get authenticated user's active cart")
def get_cart(
    current_user: User = Depends(get_current_user),
    service: CartService = Depends(_get_cart_service),
) -> CartResponse:
    return service.get_active_cart(current_user.id)


@router.post("/items", response_model=CartResponse, summary="Add a dish to the active cart")
def add_cart_item(
    payload: CartItemAddRequest,
    current_user: User = Depends(get_current_user),
    service: CartService = Depends(_get_cart_service),
) -> CartResponse:
    try:
        return service.add_item(
            current_user.id,
            dish_code=payload.dish_id,
            quantity=payload.quantity,
        )
    except (CartError, SafetyViolationError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.patch(
    "/items/{item_id}",
    response_model=CartResponse,
    summary="Update quantity of a cart item",
)
def update_cart_item(
    item_id: uuid.UUID,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: CartService = Depends(_get_cart_service),
) -> CartResponse:
    try:
        return service.update_item(current_user.id, item_id=item_id, quantity=payload.quantity)
    except (CartError, SafetyViolationError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.delete(
    "/items/{item_id}",
    response_model=CartResponse,
    summary="Remove an item from the active cart",
)
def remove_cart_item(
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    service: CartService = Depends(_get_cart_service),
) -> CartResponse:
    try:
        return service.remove_item(current_user.id, item_id=item_id)
    except CartError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.delete("", response_model=CartResponse, summary="Clear the active cart")
def clear_cart(
    current_user: User = Depends(get_current_user),
    service: CartService = Depends(_get_cart_service),
) -> CartResponse:
    return service.clear_cart(current_user.id)
