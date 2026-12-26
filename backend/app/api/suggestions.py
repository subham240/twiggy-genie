"""Time-of-day and live weather contextual food suggestions API (free, no API key).

Uses IST (UTC+5:30) meal windows + Open-Meteo's free keyless forecast API (with graceful
fallback to time-of-day only if Open-Meteo is unavailable). All returned dishes are real,
available items queried directly from PostgreSQL on open restaurants.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.dish import Dish
from app.models.restaurant import Restaurant

router = APIRouter(prefix="/api/suggestions", tags=["suggestions"])

IST = timezone(timedelta(hours=5, minutes=30))

CITY_COORDS: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
}

_WEATHER_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 600.0  # 10 min

_WMO_LABELS: dict[int, str] = {
    0: "Clear",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Misty",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Heavy drizzle",
    61: "Light rain",
    63: "Rainy",
    65: "Heavy rain",
    80: "Rain showers",
    81: "Showers",
    82: "Heavy showers",
    95: "Thunderstorm",
}


class WeatherInfo(BaseModel):
    temperature_c: float | None = None
    condition: str
    is_rainy: bool = False
    is_hot: bool = False
    is_cool: bool = False
    source: str  # "open-meteo" | "time-only"


class SuggestionDish(BaseModel):
    id: str
    name: str
    restaurant_id: str
    restaurant_name: str
    restaurant_city: str
    cuisine: str
    price_inr: int
    rating: str
    veg_type: str
    jain_friendly: bool | None
    spice_level: int | None
    prep_minutes: int
    allergens: list[str]
    allergens_known: bool


class SuggestionsResponse(BaseModel):
    city: str
    time_slot: str
    local_time_ist: str
    weather: WeatherInfo
    headline: str
    reason: str
    suggested_cuisines: list[str]
    items: list[SuggestionDish]


def _resolve_time_slot(now_ist: datetime) -> tuple[str, list[str], str]:
    hour = now_ist.hour
    if 5 <= hour < 11:
        return "Breakfast", ["South Indian", "Healthy", "Street Food"], "Fresh morning picks"
    if 11 <= hour < 15:
        return "Lunch", ["North Indian", "Biryani", "South Indian"], "Hearty lunch favorites"
    if 15 <= hour < 19:
        return "Evening Snacks", ["Street Food", "Chinese", "Desserts"], "Crisp evening cravings"
    if 19 <= hour < 23:
        return "Dinner", ["North Indian", "Biryani", "Chinese", "Seafood"], "Top-rated dinner picks"
    return "Late Night", ["Biryani", "Street Food", "Chinese", "Desserts"], "Late-night comfort food"


def _fetch_weather(city: str) -> WeatherInfo:
    coords = CITY_COORDS.get(city)
    if not coords:
        return WeatherInfo(condition="Pleasant", source="time-only")

    now = time.monotonic()
    cached = _WEATHER_CACHE.get(city)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return WeatherInfo(**cached[1])

    lat, lng = coords
    try:
        resp = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lng,
                "current": "temperature_2m,weather_code,precipitation",
            },
            timeout=3.5,
        )
        resp.raise_for_status()
        current = (resp.json() or {}).get("current") or {}
        temp = current.get("temperature_2m")
        code = int(current.get("weather_code") or 0)
        precip = float(current.get("precipitation") or 0.0)
        label = _WMO_LABELS.get(code, "Pleasant")
        is_rainy = precip > 0.0 or code in (51, 53, 55, 61, 63, 65, 80, 81, 82, 95)
        is_hot = temp is not None and float(temp) >= 31.0
        is_cool = temp is not None and float(temp) <= 21.0
        data = {
            "temperature_c": round(float(temp), 1) if temp is not None else None,
            "condition": label,
            "is_rainy": is_rainy,
            "is_hot": is_hot,
            "is_cool": is_cool,
            "source": "open-meteo",
        }
        _WEATHER_CACHE[city] = (now, data)
        return WeatherInfo(**data)
    except Exception:
        return WeatherInfo(condition="Pleasant", source="time-only")


@router.get("", response_model=SuggestionsResponse, summary="Time-of-day and weather food suggestions")
def get_suggestions(
    city: Annotated[str, Query(min_length=1, max_length=64)] = "Bengaluru",
    diet: Annotated[str | None, Query(pattern=r"^(veg|nonveg|jain|eggetarian)$")] = None,
    limit: Annotated[int, Query(ge=1, le=16)] = 8,
    session: Session = Depends(get_db),
) -> SuggestionsResponse:
    # Match canonical city casing if user sends lowercase
    canon_city = next((c for c in CITY_COORDS if c.lower() == city.strip().lower()), city.strip())
    now_ist = datetime.now(IST)
    time_slot, base_cuisines, base_headline = _resolve_time_slot(now_ist)
    weather = _fetch_weather(canon_city)

    cuisines = list(base_cuisines)
    if weather.is_rainy:
        cuisines = ["Street Food", "Chinese", "Biryani", "North Indian"]
        headline = f"Rainy {time_slot.lower()} cravings"
        reason = (
            f"It's {weather.condition.lower()} ({weather.temperature_c}°C) in {canon_city} — "
            "great time for hot, spicy comfort food."
        )
    elif weather.is_hot:
        cuisines = ["Healthy", "Desserts", "South Indian"]
        headline = f"Beat the heat · {time_slot}"
        reason = (
            f"Warm {weather.temperature_c}°C {weather.condition.lower()} weather in {canon_city} — "
            "lighter dishes and chilled desserts hit the spot."
        )
    elif weather.is_cool:
        cuisines = ["North Indian", "Biryani", "Chinese", "Street Food"]
        headline = f"Cozy {time_slot.lower()} picks"
        reason = (
            f"Cool {weather.temperature_c}°C weather in {canon_city} — "
            "warm biryanis, curries, and noodles recommended."
        )
    else:
        headline = f"{base_headline} · {time_slot}"
        temp_part = (
            f"{weather.temperature_c}°C, {weather.condition.lower()}"
            if weather.temperature_c is not None
            else f"{time_slot} IST"
        )
        reason = f"Curated for {temp_part} in {canon_city} from top-rated open restaurants."

    stmt = (
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .options(joinedload(Dish.restaurant), joinedload(Dish.allergens))
        .where(
            Restaurant.city == canon_city,
            Restaurant.is_open.is_(True),
            Dish.is_available.is_(True),
            Dish.cuisine.in_(cuisines),
        )
    )
    if diet == "veg":
        stmt = stmt.where(Dish.veg_type == "veg")
    elif diet == "jain":
        stmt = stmt.where(Dish.jain_friendly.is_(True))
    elif diet == "eggetarian":
        stmt = stmt.where(Dish.veg_type.in_(("veg", "egg")))

    # Fetch top-rated candidates and deduplicate by dish base name for variety
    rows = session.execute(stmt.order_by(desc(Dish.rating), Dish.price_inr.asc()).limit(60)).unique().scalars().all()
    if len(rows) < limit:
        # Broaden across all open cuisines in the city if diet filter narrowed too tightly
        fallback_stmt = (
            select(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .options(joinedload(Dish.restaurant), joinedload(Dish.allergens))
            .where(
                Restaurant.city == canon_city,
                Restaurant.is_open.is_(True),
                Dish.is_available.is_(True),
            )
        )
        if diet == "veg":
            fallback_stmt = fallback_stmt.where(Dish.veg_type == "veg")
        elif diet == "jain":
            fallback_stmt = fallback_stmt.where(Dish.jain_friendly.is_(True))
        elif diet == "eggetarian":
            fallback_stmt = fallback_stmt.where(Dish.veg_type.in_(("veg", "egg")))
        rows = list(rows) + list(
            session.execute(fallback_stmt.order_by(desc(Dish.rating)).limit(40)).unique().scalars().all()
        )

    picked: list[SuggestionDish] = []
    seen_names: set[str] = set()
    seen_ids: set[str] = set()
    for d in rows:
        base_name = d.name.split(" (")[0].strip().lower()
        if d.dish_code in seen_ids or base_name in seen_names:
            continue
        seen_ids.add(d.dish_code)
        seen_names.add(base_name)
        picked.append(
            SuggestionDish(
                id=d.dish_code,
                name=d.name,
                restaurant_id=d.restaurant.restaurant_code,
                restaurant_name=d.restaurant.name,
                restaurant_city=d.restaurant.city,
                cuisine=d.cuisine,
                price_inr=d.price_inr,
                rating=str(d.rating),
                veg_type=d.veg_type,
                jain_friendly=d.jain_friendly,
                spice_level=d.spice_level,
                prep_minutes=d.prep_minutes,
                allergens=sorted(a.code for a in d.allergens),
                allergens_known=d.allergens_known,
            )
        )
        if len(picked) >= limit:
            break

    return SuggestionsResponse(
        city=canon_city,
        time_slot=time_slot,
        local_time_ist=now_ist.strftime("%H:%M IST"),
        weather=weather,
        headline=headline,
        reason=reason,
        suggested_cuisines=cuisines,
        items=picked,
    )
