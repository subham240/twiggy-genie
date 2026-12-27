"""Multi-provider AI health & telemetry endpoint (`GET /api/ai/health`).

Never exposes API keys, bearer tokens, or customer PII.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.providers.fallback_manager import FallbackManager  # noqa: E402
from agent.providers.provider_factory import build_provider  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402

router = APIRouter(prefix="/api/ai", tags=["ai-monitoring"])


@router.get(
    "/health",
    summary="Multi-provider AI health, quota telemetry, cache hit rate & circuit breakers",
)
async def ai_health(
    probe: bool = Query(default=True, description="Probe live provider /models endpoints."),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Return health and operational metrics for Gemini -> NVIDIA NIM -> Groq -> OpenRouter."""
    provider = build_provider(settings)
    if isinstance(provider, FallbackManager):
        return await provider.get_health_snapshot(probe_remote=probe)

    health = await provider.health_check()
    return {
        "status": "ok" if health.available else "degraded",
        "environment": settings.ai_environment,
        "fallback_enabled": False,
        "priority_chain": [provider.name],
        "active_provider": provider.name,
        "total_requests": 0,
        "total_fallbacks": 0,
        "cache": {"enabled": False, "hits": 0, "misses": 0, "hit_rate": 0.0},
        "providers": [
            {
                "provider": health.provider,
                "priority": 1,
                "model": health.model,
                "available": health.available,
                "supports_tools": health.supports_tools,
                "supports_streaming": health.supports_streaming,
                "detail": health.detail,
                "quota_status": health.quota_remaining,
            }
        ],
    }
