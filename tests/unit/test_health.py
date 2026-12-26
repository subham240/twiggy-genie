"""Phase 1 smoke tests for the minimal FastAPI health endpoint (COM-010)."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_health_endpoint_returns_expected_structure() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["app"] == "Twiggy Genie Commerce API"
    assert payload["status"] == "ok"
    assert payload["api_health"] == "healthy"
    assert payload["version"] == get_settings().app_version
    assert isinstance(payload["environment"], str) and payload["environment"]
    assert set(payload.keys()) == {"app", "status", "api_health", "version", "environment"}


def test_unknown_route_returns_structured_error() -> None:
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    payload = response.json()
    assert "error" in payload
    assert payload["error"]["code"] == "HTTP_404"
    assert "message" in payload["error"]
