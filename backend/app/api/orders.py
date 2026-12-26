"""Authenticated order preview, confirmation-bound placement, tracking, and lifecycle routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.commerce import (
    OrderCancelRequest,
    OrderDetailResponse,
    OrderPreviewRequest,
    OrderPreviewResponse,
    OrderSummaryResponse,
    OrderTrackingResponse,
    PlaceOrderRequest,
)
from app.services.order_service import OrderError, OrderService
from app.services.safety_service import SafetyViolationError

router = APIRouter(prefix="/api/orders", tags=["orders"])

ORDER_ID_PATTERN = r"^[A-Za-z0-9_-]{1,32}$"


def _get_order_service(
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OrderService:
    return OrderService(session, settings)


@router.post(
    "/preview",
    response_model=OrderPreviewResponse,
    summary="Validate cart and generate a single-use order confirmation ID",
)
def preview_order(
    payload: OrderPreviewRequest | None = None,
    current_user: User = Depends(get_current_user),
    service: OrderService = Depends(_get_order_service),
) -> OrderPreviewResponse:
    try:
        return service.preview_order(
            current_user.id,
            address_id=payload.address_id if payload else None,
        )
    except (OrderError, SafetyViolationError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/place",
    response_model=OrderDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place an order using a valid single-use confirmation_id",
)
def place_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    service: OrderService = Depends(_get_order_service),
) -> OrderDetailResponse:
    try:
        return service.place_order(
            current_user.id,
            confirmation_id=payload.confirmation_id,
            high_value_confirmed=payload.high_value_confirmed,
        )
    except (OrderError, SafetyViolationError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "",
    response_model=list[OrderSummaryResponse],
    summary="List authenticated user's orders",
)
def list_orders(
    current_user: User = Depends(get_current_user),
    service: OrderService = Depends(_get_order_service),
) -> list[OrderSummaryResponse]:
    return service.list_orders(current_user.id)


@router.get(
    "/{order_id}",
    response_model=OrderDetailResponse,
    summary="Get order details by public order number",
)
def get_order(
    order_id: str = Path(..., pattern=ORDER_ID_PATTERN),
    current_user: User = Depends(get_current_user),
    service: OrderService = Depends(_get_order_service),
) -> OrderDetailResponse:
    try:
        return service.get_order(current_user.id, order_id)
    except OrderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/{order_id}/track",
    response_model=OrderTrackingResponse,
    summary="Retrieve order status and auditable event history",
)
def track_order(
    order_id: str = Path(..., pattern=ORDER_ID_PATTERN),
    current_user: User = Depends(get_current_user),
    service: OrderService = Depends(_get_order_service),
) -> OrderTrackingResponse:
    try:
        return service.track_order(current_user.id, order_id)
    except OrderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/{order_id}/cancel",
    response_model=OrderDetailResponse,
    summary="Cancel an order if current state permits cancellation",
)
def cancel_order(
    order_id: str = Path(..., pattern=ORDER_ID_PATTERN),
    payload: OrderCancelRequest | None = None,
    current_user: User = Depends(get_current_user),
    service: OrderService = Depends(_get_order_service),
) -> OrderDetailResponse:
    try:
        return service.cancel_order(
            current_user.id,
            order_id,
            reason=payload.reason if payload else None,
        )
    except OrderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/{order_id}/advance",
    response_model=OrderDetailResponse,
    summary="Advance order status via the deterministic development lifecycle simulator",
)
def advance_order(
    order_id: str = Path(..., pattern=ORDER_ID_PATTERN),
    current_user: User = Depends(get_current_user),
    service: OrderService = Depends(_get_order_service),
) -> OrderDetailResponse:
    try:
        return service.advance_order_status(current_user.id, order_id)
    except (OrderError, SafetyViolationError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
