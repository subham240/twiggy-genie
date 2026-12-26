"""Shared Group Orders HTTP routes (Bonus feature).

- Authenticated host creates, lists, removes items, closes, and merges group items into
  their active cart via `CartService` (preserving every diet/allergen/closed-restaurant rule).
- Friends open the unguessable `/group/{share_code}` link and add items using only their name
  (no account required). Prices are always read authoritatively from PostgreSQL.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import decode_access_token, get_current_user
from app.models.dish import Dish
from app.models.group_order import GroupOrder, GroupOrderItem
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.cart_service import CartError, CartService
from app.services.safety_service import SafetyViolationError

router = APIRouter(prefix="/api/group-orders", tags=["group-orders"])
_optional_bearer = HTTPBearer(auto_error=False)

SHARE_CODE_PATTERN = r"^[A-Za-z0-9_-]{6,24}$"


class GroupOrderCreateRequest(BaseModel):
    title: str = Field(default="Group Order", min_length=1, max_length=120)
    restaurant_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,16}$")

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title cannot be blank.")
        return cleaned


class GroupOrderAddItemRequest(BaseModel):
    participant_name: str = Field(..., min_length=1, max_length=80)
    dish_id: str = Field(..., pattern=r"^[A-Za-z0-9_-]{1,16}$")
    quantity: int = Field(default=1, ge=1, le=50)

    @field_validator("participant_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("participant_name cannot be blank.")
        return cleaned


class GroupOrderItemDTO(BaseModel):
    id: uuid.UUID
    participant_name: str
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool | None
    quantity: int
    unit_price_inr: int
    line_total_inr: int
    created_at: datetime


class GroupOrderSummaryDTO(BaseModel):
    id: uuid.UUID
    share_code: str
    share_path: str
    title: str
    status: str
    restaurant_id: str | None
    restaurant_name: str | None
    restaurant_city: str | None
    item_count: int
    subtotal_inr: int
    created_at: datetime
    expires_at: datetime


class GroupOrderDetailDTO(GroupOrderSummaryDTO):
    host_name: str
    is_host: bool
    is_expired: bool
    participants: list[str]
    items: list[GroupOrderItemDTO]


class GroupOrderMergeResult(BaseModel):
    share_code: str
    status: str
    merged_count: int
    skipped: list[dict[str, str]]
    cart_total_inr: int


def _resolve_optional_user(
    credentials: HTTPAuthorizationCredentials | None,
    session: Session,
    settings: Settings,
) -> User | None:
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials, settings)
        uid = uuid.UUID(str(payload.get("sub")))
        return session.get(User, uid)
    except Exception:
        return None


def _load_group_order(session: Session, share_code: str) -> GroupOrder:
    stmt = (
        select(GroupOrder)
        .execution_options(populate_existing=True)
        .options(
            joinedload(GroupOrder.host),
            joinedload(GroupOrder.restaurant),
            joinedload(GroupOrder.items).joinedload(GroupOrderItem.dish),
        )
        .where(GroupOrder.share_code == share_code)
    )
    go = session.execute(stmt).unique().scalar_one_or_none()
    if go is None:
        raise HTTPException(status_code=404, detail="Group order not found.")
    return go


def _serialize_detail(go: GroupOrder, viewer: User | None) -> GroupOrderDetailDTO:
    now = datetime.now(timezone.utc)
    expires = go.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    items_dto = [
        GroupOrderItemDTO(
            id=it.id,
            participant_name=it.participant_name,
            dish_id=it.dish.dish_code,
            dish_name=it.dish.name,
            veg_type=it.dish.veg_type,
            jain_friendly=it.dish.jain_friendly,
            quantity=it.quantity,
            unit_price_inr=it.dish.price_inr,
            line_total_inr=it.dish.price_inr * it.quantity,
            created_at=it.created_at,
        )
        for it in go.items
    ]
    participants = list(dict.fromkeys(it.participant_name for it in go.items))
    subtotal = sum(it.line_total_inr for it in items_dto)
    return GroupOrderDetailDTO(
        id=go.id,
        share_code=go.share_code,
        share_path=f"/group/{go.share_code}",
        title=go.title,
        status=go.status,
        restaurant_id=go.restaurant.restaurant_code if go.restaurant else None,
        restaurant_name=go.restaurant.name if go.restaurant else None,
        restaurant_city=go.restaurant.city if go.restaurant else None,
        item_count=sum(it.quantity for it in go.items),
        subtotal_inr=subtotal,
        created_at=go.created_at,
        expires_at=go.expires_at,
        host_name=go.host.full_name.split()[0] if go.host and go.host.full_name else "Host",
        is_host=bool(viewer and viewer.id == go.host_user_id),
        is_expired=expires <= now,
        participants=participants,
        items=items_dto,
    )


@router.post("", response_model=GroupOrderDetailDTO, status_code=status.HTTP_201_CREATED)
def create_group_order(
    payload: GroupOrderCreateRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> GroupOrderDetailDTO:
    rest_obj: Restaurant | None = None
    if payload.restaurant_id:
        rest_obj = session.execute(
            select(Restaurant).where(Restaurant.restaurant_code == payload.restaurant_id)
        ).scalar_one_or_none()
        if rest_obj is None:
            raise HTTPException(status_code=404, detail=f"Restaurant '{payload.restaurant_id}' not found.")
        if not rest_obj.is_open:
            raise HTTPException(
                status_code=409,
                detail=f"{rest_obj.name} is currently closed and cannot accept group orders.",
            )

    share_code = secrets.token_urlsafe(8)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
    go = GroupOrder(
        share_code=share_code,
        host_user_id=current_user.id,
        restaurant_id=rest_obj.id if rest_obj else None,
        title=payload.title,
        status="OPEN",
        expires_at=expires_at,
    )
    session.add(go)
    session.commit()
    loaded = _load_group_order(session, share_code)
    return _serialize_detail(loaded, current_user)


@router.get("", response_model=list[GroupOrderSummaryDTO])
def list_my_group_orders(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> list[GroupOrderSummaryDTO]:
    stmt = (
        select(GroupOrder)
        .options(
            joinedload(GroupOrder.restaurant),
            joinedload(GroupOrder.items).joinedload(GroupOrderItem.dish),
        )
        .where(GroupOrder.host_user_id == current_user.id)
        .order_by(desc(GroupOrder.created_at))
        .limit(20)
    )
    rows = session.execute(stmt).unique().scalars().all()
    out: list[GroupOrderSummaryDTO] = []
    for go in rows:
        subtotal = sum(it.dish.price_inr * it.quantity for it in go.items)
        out.append(
            GroupOrderSummaryDTO(
                id=go.id,
                share_code=go.share_code,
                share_path=f"/group/{go.share_code}",
                title=go.title,
                status=go.status,
                restaurant_id=go.restaurant.restaurant_code if go.restaurant else None,
                restaurant_name=go.restaurant.name if go.restaurant else None,
                restaurant_city=go.restaurant.city if go.restaurant else None,
                item_count=sum(it.quantity for it in go.items),
                subtotal_inr=subtotal,
                created_at=go.created_at,
                expires_at=go.expires_at,
            )
        )
    return out


@router.get("/{share_code}", response_model=GroupOrderDetailDTO)
def get_group_order(
    share_code: str = Path(pattern=SHARE_CODE_PATTERN),
    credentials: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GroupOrderDetailDTO:
    go = _load_group_order(session, share_code)
    viewer = _resolve_optional_user(credentials, session, settings)
    return _serialize_detail(go, viewer)


@router.post("/{share_code}/items", response_model=GroupOrderDetailDTO)
def add_group_order_item(
    payload: GroupOrderAddItemRequest,
    share_code: str = Path(pattern=SHARE_CODE_PATTERN),
    credentials: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GroupOrderDetailDTO:
    go = _load_group_order(session, share_code)
    now = datetime.now(timezone.utc)
    expires = go.expires_at if go.expires_at.tzinfo else go.expires_at.replace(tzinfo=timezone.utc)
    if go.status != "OPEN":
        raise HTTPException(
            status_code=409,
            detail=f"Group order is {go.status.lower()} and no longer accepts new items.",
        )
    if expires <= now:
        raise HTTPException(status_code=410, detail="This group order link has expired.")

    dish = session.execute(
        select(Dish)
        .options(joinedload(Dish.restaurant))
        .where(Dish.dish_code == payload.dish_id)
    ).scalar_one_or_none()
    if dish is None:
        raise HTTPException(status_code=404, detail=f"Dish '{payload.dish_id}' not found.")
    if not dish.is_available:
        raise HTTPException(status_code=409, detail=f"{dish.name} is currently unavailable.")
    if not dish.restaurant.is_open:
        raise HTTPException(
            status_code=409,
            detail=f"{dish.restaurant.name} is currently closed.",
        )

    if go.restaurant_id is None:
        go.restaurant_id = dish.restaurant_id
    elif go.restaurant_id != dish.restaurant_id:
        rest_name = go.restaurant.name if go.restaurant else "the selected restaurant"
        raise HTTPException(
            status_code=409,
            detail=f"All group order items must come from {rest_name}.",
        )

    session.add(
        GroupOrderItem(
            group_order_id=go.id,
            participant_name=payload.participant_name,
            dish_id=dish.id,
            quantity=payload.quantity,
            unit_price_inr=dish.price_inr,
        )
    )
    session.commit()
    viewer = _resolve_optional_user(credentials, session, settings)
    return _serialize_detail(_load_group_order(session, share_code), viewer)


@router.delete("/{share_code}/items/{item_id}", response_model=GroupOrderDetailDTO)
def remove_group_order_item(
    item_id: uuid.UUID,
    share_code: str = Path(pattern=SHARE_CODE_PATTERN),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> GroupOrderDetailDTO:
    go = _load_group_order(session, share_code)
    if go.host_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the group order host can remove items.")
    target = next((it for it in go.items if it.id == item_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Group order item not found.")
    session.delete(target)
    session.commit()
    return _serialize_detail(_load_group_order(session, share_code), current_user)


@router.post("/{share_code}/close", response_model=GroupOrderDetailDTO)
def close_group_order(
    share_code: str = Path(pattern=SHARE_CODE_PATTERN),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> GroupOrderDetailDTO:
    go = _load_group_order(session, share_code)
    if go.host_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the group order host can close this link.")
    go.status = "CLOSED"
    session.commit()
    return _serialize_detail(_load_group_order(session, share_code), current_user)


@router.post("/{share_code}/merge-to-cart", response_model=GroupOrderMergeResult)
def merge_group_order_to_cart(
    share_code: str = Path(pattern=SHARE_CODE_PATTERN),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GroupOrderMergeResult:
    go = _load_group_order(session, share_code)
    if go.host_user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the group order host can merge items into their cart.",
        )
    if not go.items:
        raise HTTPException(status_code=400, detail="Group order has no items to merge.")

    cart_service = CartService(session, settings)
    merged = 0
    skipped: list[dict[str, str]] = []

    for it in go.items:
        try:
            cart_service.add_item(
                current_user.id,
                dish_code=it.dish.dish_code,
                quantity=it.quantity,
            )
            merged += 1
        except (CartError, SafetyViolationError) as exc:
            skipped.append(
                {
                    "participant_name": it.participant_name,
                    "dish_id": it.dish.dish_code,
                    "dish_name": it.dish.name,
                    "reason": str(exc),
                }
            )

    if merged > 0:
        go.status = "LOCKED"
        session.commit()

    cart = cart_service.get_active_cart(current_user.id)
    return GroupOrderMergeResult(
        share_code=go.share_code,
        status=go.status,
        merged_count=merged,
        skipped=skipped,
        cart_total_inr=cart.total_inr,
    )
