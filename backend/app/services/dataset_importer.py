"""Reusable, idempotent, transaction-safe dataset importer for Twiggy Genie v1.

Reads JSON files from `data/raw/twiggy_genie_v1/`, validates and normalizes every
record, preserves source IDs (`R001`..`R120`, `D0001`..`D3000`) and verbatim untrusted
`description` text, reports invalid records explicitly, and commits atomically inside
PostgreSQL transactions.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.allergen import Allergen, DishAllergen
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.utils.hours import parse_open_hours
from app.utils.normalization import (
    allergen_display_name,
    derive_is_vegetarian,
    normalize_allergen_list,
    normalize_veg_type,
)


@dataclass
class InvalidRecord:
    """Structured record describing a rejected source row."""

    entity: str
    source_id: str | None
    reason: str


@dataclass
class ImportStats:
    """Detailed audit statistics produced by a dataset import run."""

    total_restaurant_records: int = 0
    total_dish_records: int = 0
    restaurants_inserted: int = 0
    restaurants_updated: int = 0
    restaurants_skipped: int = 0
    dishes_inserted: int = 0
    dishes_updated: int = 0
    dishes_skipped: int = 0
    allergens_inserted: int = 0
    dish_allergen_links_synced: int = 0
    invalid_records: list[InvalidRecord] = field(default_factory=list)
    duration_seconds: float = 0.0

    @property
    def invalid_count(self) -> int:
        return len(self.invalid_records)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["invalid_count"] = self.invalid_count
        return payload


def _parse_decimal_rating(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        dec = Decimal(str(value)).quantize(Decimal("0.1"))
    except (InvalidOperation, ValueError):
        return None
    if dec < Decimal("0.0") or dec > Decimal("5.0"):
        return None
    return dec


def _parse_coord(value: Any, min_val: float, max_val: float) -> tuple[bool, float | None]:
    """Return (valid, parsed_value). None is allowed (missing optional coord)."""
    if value is None or value == "":
        return True, None
    if isinstance(value, bool):
        return False, None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return False, None
    if not (min_val <= num <= max_val):
        return False, None
    return True, num


def _parse_positive_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = int(value)
    except (TypeError, ValueError):
        return None
    if isinstance(value, float) and not value.is_integer():
        return None
    return num if num > 0 else None


def _parse_bool(value: Any) -> tuple[bool, bool | None]:
    if value is None or value == "":
        return True, None
    if isinstance(value, bool):
        return True, value
    if isinstance(value, str):
        lower = value.strip().lower()
        if lower == "true":
            return True, True
        if lower == "false":
            return True, False
    return False, None


def _load_json_array(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array in {path.name}.")
    return data


def import_records(
    session: Session,
    restaurants_raw: list[dict[str, Any]],
    dishes_raw: list[dict[str, Any]],
) -> ImportStats:
    """Validate, normalize, and idempotently import restaurant and dish records in one transaction.

    Note: Caller controls transaction commit or rollback (using `session.begin()` or
    manual commit), ensuring atomic behavior and safe isolated test rollbacks.
    """
    started = time.perf_counter()
    stats = ImportStats(
        total_restaurant_records=len(restaurants_raw),
        total_dish_records=len(dishes_raw),
    )

    existing_restaurants: dict[str, Restaurant] = {
        r.restaurant_code: r for r in session.execute(select(Restaurant)).scalars().all()
    }
    seen_restaurant_codes: set[str] = set()

    for raw in restaurants_raw:
        code = str(raw.get("id", "")).strip()
        if not code:
            stats.invalid_records.append(InvalidRecord("restaurant", None, "Missing 'id'."))
            continue
        if code in seen_restaurant_codes:
            stats.invalid_records.append(
                InvalidRecord("restaurant", code, "Duplicate restaurant id in source batch.")
            )
            stats.restaurants_skipped += 1
            continue
        seen_restaurant_codes.add(code)

        name = str(raw.get("name") or "").strip()
        city = str(raw.get("city") or "").strip()
        cuisine = str(raw.get("cuisine") or "").strip()
        if not name or not city or not cuisine:
            stats.invalid_records.append(
                InvalidRecord("restaurant", code, "Missing required name, city, or cuisine.")
            )
            continue

        rating = _parse_decimal_rating(raw.get("rating"))
        if rating is None:
            stats.invalid_records.append(
                InvalidRecord("restaurant", code, f"Invalid rating: {raw.get('rating')!r}.")
            )
            continue

        lat_ok, lat = _parse_coord(raw.get("lat"), -90.0, 90.0)
        lng_ok, lng = _parse_coord(raw.get("lng"), -180.0, 180.0)
        if not lat_ok or not lng_ok:
            stats.invalid_records.append(
                InvalidRecord("restaurant", code, "Invalid lat/lng coordinates.")
            )
            continue

        is_open_ok, is_open_val = _parse_bool(raw.get("is_open"))
        if not is_open_ok or is_open_val is None:
            stats.invalid_records.append(
                InvalidRecord("restaurant", code, f"Invalid is_open: {raw.get('is_open')!r}.")
            )
            continue

        price_band = _parse_positive_int(raw.get("price_band"))
        if price_band is None or not (1 <= price_band <= 4):
            stats.invalid_records.append(
                InvalidRecord(
                    "restaurant", code, f"Invalid price_band: {raw.get('price_band')!r}."
                )
            )
            continue

        # Preserve description verbatim (untrusted data — never strip or execute!)
        description = "" if raw.get("description") is None else str(raw.get("description"))
        address_raw = raw.get("address")
        address = str(address_raw).strip() if address_raw not in (None, "") else None
        open_hours_raw = raw.get("open_hours")
        open_hours = str(open_hours_raw).strip() if open_hours_raw not in (None, "") else None
        parsed_hours = parse_open_hours(open_hours)

        desired = {
            "name": name,
            "description": description,
            "city": city,
            "address": address,
            "cuisine": cuisine,
            "lat": lat,
            "lng": lng,
            "rating": rating,
            "open_hours": open_hours,
            "opening_time": parsed_hours.opening_time if parsed_hours else None,
            "closing_time": parsed_hours.closing_time if parsed_hours else None,
            "closes_next_day": parsed_hours.closes_next_day if parsed_hours else False,
            "is_open": is_open_val,
            "price_band": price_band,
        }

        existing = existing_restaurants.get(code)
        if existing is None:
            entity = Restaurant(restaurant_code=code, **desired)
            session.add(entity)
            existing_restaurants[code] = entity
            stats.restaurants_inserted += 1
        else:
            changed = False
            for field_name, new_val in desired.items():
                if getattr(existing, field_name) != new_val:
                    setattr(existing, field_name, new_val)
                    changed = True
            if changed:
                stats.restaurants_updated += 1
            else:
                stats.restaurants_skipped += 1

    # Flush so new restaurants obtain surrogate primary keys for dish foreign keys.
    session.flush()

    existing_allergens: dict[str, Allergen] = {
        a.code: a for a in session.execute(select(Allergen)).scalars().all()
    }
    existing_dishes: dict[str, Dish] = {
        d.dish_code: d for d in session.execute(select(Dish)).scalars().all()
    }
    # Preload current dish -> set(allergen_id) links for idempotent diffing
    existing_links: dict[int, set[int]] = {}
    for link in session.execute(select(DishAllergen)).scalars().all():
        existing_links.setdefault(link.dish_id, set()).add(link.allergen_id)

    seen_dish_codes: set[str] = set()

    for raw in dishes_raw:
        code = str(raw.get("id", "")).strip()
        if not code:
            stats.invalid_records.append(InvalidRecord("dish", None, "Missing 'id'."))
            continue
        if code in seen_dish_codes:
            stats.invalid_records.append(
                InvalidRecord("dish", code, "Duplicate dish id in source batch.")
            )
            stats.dishes_skipped += 1
            continue
        seen_dish_codes.add(code)

        restaurant_code = str(raw.get("restaurant_id") or "").strip()
        parent = existing_restaurants.get(restaurant_code)
        if parent is None:
            stats.invalid_records.append(
                InvalidRecord(
                    "dish", code, f"Broken restaurant reference: {restaurant_code!r}."
                )
            )
            continue

        name = str(raw.get("name") or "").strip()
        if not name:
            stats.invalid_records.append(InvalidRecord("dish", code, "Missing dish name."))
            continue

        price_inr = _parse_positive_int(raw.get("price"))
        if price_inr is None:
            stats.invalid_records.append(
                InvalidRecord("dish", code, f"Invalid price: {raw.get('price')!r}.")
            )
            continue

        prep_minutes = _parse_positive_int(raw.get("prep_minutes"))
        if prep_minutes is None:
            stats.invalid_records.append(
                InvalidRecord(
                    "dish", code, f"Invalid prep_minutes: {raw.get('prep_minutes')!r}."
                )
            )
            continue

        rating = _parse_decimal_rating(raw.get("rating"))
        if rating is None:
            stats.invalid_records.append(
                InvalidRecord("dish", code, f"Invalid rating: {raw.get('rating')!r}.")
            )
            continue

        raw_spice = raw.get("spice_level")
        spice_level: int | None
        if raw_spice is None or raw_spice == "":
            spice_level = None
        elif isinstance(raw_spice, bool):
            stats.invalid_records.append(
                InvalidRecord("dish", code, f"Invalid spice_level: {raw_spice!r}.")
            )
            continue
        else:
            try:
                spice_int = int(raw_spice)
                if isinstance(raw_spice, float) and not raw_spice.is_integer():
                    raise ValueError
            except (TypeError, ValueError):
                stats.invalid_records.append(
                    InvalidRecord("dish", code, f"Invalid spice_level: {raw_spice!r}.")
                )
                continue
            if not (0 <= spice_int <= 5):
                stats.invalid_records.append(
                    InvalidRecord("dish", code, f"spice_level out of 0..5 range: {spice_int}.")
                )
                continue
            spice_level = spice_int

        jain_ok, jain_val = _parse_bool(raw.get("jain_friendly"))
        if not jain_ok:
            stats.invalid_records.append(
                InvalidRecord(
                    "dish", code, f"Invalid jain_friendly: {raw.get('jain_friendly')!r}."
                )
            )
            continue

        veg_type = normalize_veg_type(raw.get("veg_type"))
        is_vegetarian = derive_is_vegetarian(veg_type)
        # Never mark non-veg or unknown as jain_friendly if contradictory
        if jain_val is True and veg_type != "veg":
            jain_val = False

        # Allergen handling: distinguish verified empty list [] from missing/null
        raw_allergens = raw.get("allergens")
        if raw_allergens is None:
            allergens_known = False
            allergen_codes: list[str] = []
        elif isinstance(raw_allergens, list):
            allergens_known = True
            allergen_codes = normalize_allergen_list(raw_allergens)
        elif isinstance(raw_allergens, str):
            allergens_known = True
            allergen_codes = normalize_allergen_list(raw_allergens.split(";"))
        else:
            stats.invalid_records.append(
                InvalidRecord("dish", code, f"Invalid allergens format: {raw_allergens!r}.")
            )
            continue

        # Ensure normalized allergen rows exist
        target_allergen_ids: set[int] = set()
        for acode in allergen_codes:
            allergen_obj = existing_allergens.get(acode)
            if allergen_obj is None:
                allergen_obj = Allergen(code=acode, display_name=allergen_display_name(acode))
                session.add(allergen_obj)
                session.flush()
                existing_allergens[acode] = allergen_obj
                stats.allergens_inserted += 1
            target_allergen_ids.add(allergen_obj.id)

        desc_raw = raw.get("description")
        description = str(desc_raw) if desc_raw not in (None, "") else None
        cuisine_raw = raw.get("cuisine")
        cuisine = str(cuisine_raw).strip() if cuisine_raw not in (None, "") else parent.cuisine
        avail_ok, avail_val = _parse_bool(raw.get("is_available"))
        if not avail_ok:
            stats.invalid_records.append(
                InvalidRecord(
                    "dish", code, f"Invalid is_available: {raw.get('is_available')!r}."
                )
            )
            continue
        is_available = True if avail_val is None else avail_val

        desired_dish = {
            "restaurant_id": parent.id,
            "name": name,
            "description": description,
            "price_inr": price_inr,
            "cuisine": cuisine,
            "veg_type": veg_type,
            "is_vegetarian": is_vegetarian,
            "jain_friendly": jain_val,
            "spice_level": spice_level,
            "prep_minutes": prep_minutes,
            "rating": rating,
            "allergens_known": allergens_known,
            "is_available": is_available,
        }

        existing_dish = existing_dishes.get(code)
        is_new = existing_dish is None
        dish_changed = False
        if existing_dish is None:
            existing_dish = Dish(dish_code=code, **desired_dish)
            session.add(existing_dish)
            session.flush()
            existing_dishes[code] = existing_dish
            stats.dishes_inserted += 1
        else:
            for field_name, new_val in desired_dish.items():
                if getattr(existing_dish, field_name) != new_val:
                    setattr(existing_dish, field_name, new_val)
                    dish_changed = True

        # Synchronize normalized dish_allergens links idempotently
        current_ids = existing_links.get(existing_dish.id, set())
        to_add = target_allergen_ids - current_ids
        to_remove = current_ids - target_allergen_ids
        links_changed = bool(to_add or to_remove)

        if to_add:
            for aid in to_add:
                session.add(DishAllergen(dish_id=existing_dish.id, allergen_id=aid))
            stats.dish_allergen_links_synced += len(to_add)
        if to_remove:
            for link in list(
                session.execute(
                    select(DishAllergen).where(
                        DishAllergen.dish_id == existing_dish.id,
                        DishAllergen.allergen_id.in_(to_remove),
                    )
                )
                .scalars()
                .all()
            ):
                session.delete(link)
            stats.dish_allergen_links_synced += len(to_remove)
        existing_links[existing_dish.id] = target_allergen_ids

        if not is_new:
            if dish_changed or links_changed:
                stats.dishes_updated += 1
            else:
                stats.dishes_skipped += 1

    session.flush()
    stats.duration_seconds = round(time.perf_counter() - started, 4)
    return stats


def import_from_directory(session: Session, raw_dir: Path) -> ImportStats:
    """Load `restaurants.json` and `dishes.json` from `raw_dir` and import into `session`."""
    restaurants_path = raw_dir / "restaurants.json"
    dishes_path = raw_dir / "dishes.json"
    if not restaurants_path.exists() or not dishes_path.exists():
        raise FileNotFoundError(
            f"Expected restaurants.json and dishes.json inside {raw_dir}."
        )
    restaurants_raw = _load_json_array(restaurants_path)
    dishes_raw = _load_json_array(dishes_path)
    return import_records(session, restaurants_raw, dishes_raw)
