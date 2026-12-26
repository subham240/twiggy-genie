"""Evaluator token endpoint preserving the exact grading contract."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse
from app.services.auth_service import AuthService, UnknownAllergenError

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


def _get_auth_service(
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthService:
    return AuthService(session, settings)


@router.post(
    "/token",
    response_model=EvalTokenResponse,
    summary="Issue a fresh isolated evaluation user and JWT bearer token",
)
def create_eval_token(
    payload: EvalTokenRequest,
    service: AuthService = Depends(_get_auth_service),
) -> EvalTokenResponse:
    """Create a fresh isolated evaluation account with the requested diet/allergens/city/budget.

    Deployment note: Public production deployments should rate-limit or restrict
    this endpoint to evaluation environments.
    """
    try:
        return service.create_eval_token(payload)
    except UnknownAllergenError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
