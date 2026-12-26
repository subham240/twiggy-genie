"""Authenticated user profile, allergen preference, and delivery address routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.user import (
    AddressCreateRequest,
    AddressResponse,
    AddressUpdateRequest,
    UserAllergensResponse,
    UserAllergensUpdateRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)
from app.services.auth_service import UnknownAllergenError
from app.services.user_service import AddressNotFoundError, UserService

router = APIRouter(prefix="/api/users/me", tags=["users"])


def _get_user_service(session: Session = Depends(get_db)) -> UserService:
    return UserService(session)


@router.get(
    "/profile",
    response_model=UserProfileResponse,
    summary="Get authenticated user's dietary profile",
)
def get_profile(
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> UserProfileResponse:
    return service.get_profile(current_user.id)


@router.put(
    "/profile",
    response_model=UserProfileResponse,
    summary="Update authenticated user's dietary profile",
)
def update_profile(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> UserProfileResponse:
    return service.update_profile(current_user.id, payload)


@router.get(
    "/allergens",
    response_model=UserAllergensResponse,
    summary="Get authenticated user's allergen restrictions",
)
def get_allergens(
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> UserAllergensResponse:
    return service.get_allergens(current_user.id)


@router.put(
    "/allergens",
    response_model=UserAllergensResponse,
    summary="Replace authenticated user's allergen restrictions",
)
def update_allergens(
    payload: UserAllergensUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> UserAllergensResponse:
    try:
        return service.replace_allergens(current_user.id, payload)
    except UnknownAllergenError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get(
    "/addresses",
    response_model=list[AddressResponse],
    summary="List authenticated user's delivery addresses",
)
def list_addresses(
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> list[AddressResponse]:
    return service.list_addresses(current_user.id)


@router.post(
    "/addresses",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a delivery address for the authenticated user",
)
def create_address(
    payload: AddressCreateRequest,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> AddressResponse:
    return service.create_address(current_user.id, payload)


@router.get(
    "/addresses/{address_id}",
    response_model=AddressResponse,
    summary="Get a single owned delivery address",
)
def get_address(
    address_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> AddressResponse:
    try:
        return service.get_address(current_user.id, address_id)
    except AddressNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put(
    "/addresses/{address_id}",
    response_model=AddressResponse,
    summary="Update an owned delivery address",
)
def update_address(
    address_id: uuid.UUID,
    payload: AddressUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> AddressResponse:
    try:
        return service.update_address(current_user.id, address_id, payload)
    except AddressNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/addresses/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned delivery address",
)
def delete_address(
    address_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> Response:
    try:
        service.delete_address(current_user.id, address_id)
    except AddressNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/addresses/{address_id}/default",
    response_model=AddressResponse,
    summary="Set an owned delivery address as default",
)
def set_default_address(
    address_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(_get_user_service),
) -> AddressResponse:
    try:
        return service.set_default_address(current_user.id, address_id)
    except AddressNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
