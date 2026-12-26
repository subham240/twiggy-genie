"""Health endpoint router (Phase 1 only)."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return structured API health status without requiring PostgreSQL."""
    return HealthResponse(
        app=settings.app_name,
        status="ok",
        api_health="healthy",
        version=settings.app_version,
        environment=settings.app_env,
    )
