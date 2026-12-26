"""Dedicated ETA calculation service (prep time + Haversine travel time estimate).

Does NOT invent delivery distances when restaurant or destination coordinates are missing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.core.config import Settings

EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class EtaResult:
    """Computed ETA estimate or transparent prep-only fallback."""

    prep_minutes: int
    distance_km: float | None
    travel_minutes: int | None
    buffer_minutes: int | None
    eta_minutes: int | None
    method: str


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two WGS-84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


class EtaService:
    """Stateless ETA estimator configured via application Settings."""

    def __init__(self, settings: Settings) -> None:
        self._detour_factor = settings.eta_detour_factor
        self._avg_speed_kmh = settings.eta_avg_speed_kmh
        self._handoff_buffer_minutes = settings.eta_handoff_buffer_minutes

    def estimate(
        self,
        *,
        prep_minutes: int,
        restaurant_lat: float | None,
        restaurant_lng: float | None,
        destination_lat: float | None,
        destination_lng: float | None,
    ) -> EtaResult:
        """Compute ETA estimate when all coordinates are present; else return prep-only fallback."""
        if (
            restaurant_lat is None
            or restaurant_lng is None
            or destination_lat is None
            or destination_lng is None
        ):
            return EtaResult(
                prep_minutes=prep_minutes,
                distance_km=None,
                travel_minutes=None,
                buffer_minutes=None,
                eta_minutes=None,
                method="prep_only_missing_coordinates",
            )

        straight_km = haversine_km(restaurant_lat, restaurant_lng, destination_lat, destination_lng)
        road_km = straight_km * self._detour_factor
        travel_minutes = math.ceil((road_km / self._avg_speed_kmh) * 60.0)
        buffer_minutes = self._handoff_buffer_minutes
        total_eta = prep_minutes + travel_minutes + buffer_minutes

        return EtaResult(
            prep_minutes=prep_minutes,
            distance_km=round(road_km, 2),
            travel_minutes=travel_minutes,
            buffer_minutes=buffer_minutes,
            eta_minutes=total_eta,
            method="haversine_estimate",
        )
