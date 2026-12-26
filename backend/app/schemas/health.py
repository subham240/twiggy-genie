"""Health check response schema."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Structured response for GET /health (COM-010)."""

    app: str = Field(..., description="Application display name.")
    status: str = Field(..., description="Overall application status.")
    api_health: str = Field(..., description="API service health indicator.")
    version: str = Field(..., description="Application semantic version.")
    environment: str = Field(..., description="Active deployment environment.")
