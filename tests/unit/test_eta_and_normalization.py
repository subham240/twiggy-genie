"""Pure unit tests for ETA calculation, opening-hours parsing, and normalization."""

from __future__ import annotations

import sys
from datetime import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.services.eta_service import EtaService, haversine_km  # noqa: E402
from app.utils.hours import is_time_within_hours, parse_open_hours  # noqa: E402
from app.utils.normalization import (  # noqa: E402
    derive_is_vegetarian,
    normalize_allergen_list,
    normalize_veg_type,
)


def test_haversine_zero_and_symmetry() -> None:
    assert haversine_km(12.9716, 77.5946, 12.9716, 77.5946) == 0.0
    d1 = haversine_km(12.9716, 77.5946, 13.04221, 77.61355)
    d2 = haversine_km(13.04221, 77.61355, 12.9716, 77.5946)
    assert abs(d1 - d2) < 1e-9
    assert 7.0 < d1 < 9.0


def test_eta_estimate_with_coordinates() -> None:
    settings = Settings(
        eta_detour_factor=1.3,
        eta_avg_speed_kmh=24.0,
        eta_handoff_buffer_minutes=5,
    )
    svc = EtaService(settings)
    result = svc.estimate(
        prep_minutes=15,
        restaurant_lat=12.9716,
        restaurant_lng=77.5946,
        destination_lat=12.9716,
        destination_lng=77.5946,
    )
    assert result.method == "haversine_estimate"
    assert result.distance_km == 0.0
    assert result.travel_minutes == 0
    assert result.buffer_minutes == 5
    assert result.eta_minutes == 20


def test_eta_fallback_when_coordinates_missing() -> None:
    svc = EtaService(Settings())
    result = svc.estimate(
        prep_minutes=18,
        restaurant_lat=12.9716,
        restaurant_lng=77.5946,
        destination_lat=None,
        destination_lng=None,
    )
    assert result.method == "prep_only_missing_coordinates"
    assert result.prep_minutes == 18
    assert result.distance_km is None
    assert result.travel_minutes is None
    assert result.eta_minutes is None


def test_open_hours_standard_and_overnight() -> None:
    standard = parse_open_hours("10:00-23:00")
    assert standard is not None
    assert not standard.closes_next_day
    assert is_time_within_hours(time(12, 30), standard)
    assert not is_time_within_hours(time(2, 0), standard)

    overnight = parse_open_hours("18:00-02:00")
    assert overnight is not None
    assert overnight.closes_next_day
    assert is_time_within_hours(time(23, 30), overnight)
    assert is_time_within_hours(time(1, 30), overnight)
    assert not is_time_within_hours(time(12, 0), overnight)

    assert parse_open_hours("invalid") is None
    assert parse_open_hours("25:00-26:00") is None
    assert parse_open_hours(None) is None


def test_dietary_and_allergen_normalization() -> None:
    assert normalize_veg_type("Veg") == "veg"
    assert normalize_veg_type("non-veg") == "nonveg"
    assert normalize_veg_type("eggetarian") == "egg"
    assert normalize_veg_type("mystery") == "unknown"
    assert normalize_veg_type(None) == "unknown"

    assert derive_is_vegetarian("veg") is True
    assert derive_is_vegetarian("egg") is False
    assert derive_is_vegetarian("nonveg") is False
    assert derive_is_vegetarian("unknown") is None

    assert normalize_allergen_list(["Tree Nut", "tree-nut", " PEANUT ", ""]) == [
        "peanut",
        "tree_nut",
    ]
