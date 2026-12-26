"""Backend-enforced dietary, allergen, and restaurant availability safety checks.

All safety rules fail closed: unknown dietary classification or unknown allergen
information is never treated as safe.
"""

from __future__ import annotations

from app.models.dish import Dish
from app.models.restaurant import Restaurant


class SafetyViolationError(Exception):
    """Raised when a dish or restaurant violates a mandatory safety/business invariant."""

    def __init__(self, code: str, message: str, *, status_code: int = 422) -> None:
        self.code = code
        self.status_code = status_code
        super().__init__(message)


def validate_restaurant_open(restaurant: Restaurant | None) -> None:
    """Block ordering from missing or closed restaurants."""
    if restaurant is None:
        raise SafetyViolationError(
            "RESTAURANT_NOT_FOUND", "Restaurant does not exist.", status_code=404
        )
    if not restaurant.is_open:
        raise SafetyViolationError(
            "RESTAURANT_CLOSED",
            f"Restaurant '{restaurant.name}' is currently closed and not accepting orders.",
            status_code=409,
        )


def validate_dish_available(dish: Dish | None) -> None:
    """Ensure dish exists, has a positive price, and is currently available."""
    if dish is None:
        raise SafetyViolationError("DISH_NOT_FOUND", "Dish does not exist.", status_code=404)
    if not dish.is_available:
        raise SafetyViolationError(
            "DISH_UNAVAILABLE",
            f"Dish '{dish.name}' is currently unavailable.",
            status_code=409,
        )
    if dish.price_inr <= 0:
        raise SafetyViolationError(
            "INVALID_DISH_PRICE",
            f"Dish '{dish.name}' does not have a valid price.",
            status_code=409,
        )


def validate_dietary_compatibility(dish: Dish, dietary_preference: str) -> None:
    """Fail-closed dietary check across veg, nonveg, jain, and eggetarian profiles."""
    veg_type = dish.veg_type
    if veg_type not in ("veg", "egg", "nonveg"):
        raise SafetyViolationError(
            "DIETARY_UNKNOWN",
            f"Dish '{dish.name}' has an unknown dietary classification and cannot be verified as safe for '{dietary_preference}'.",
            status_code=422,
        )

    if dietary_preference == "veg":
        if veg_type != "veg" or dish.is_vegetarian is not True:
            raise SafetyViolationError(
                "DIETARY_CONFLICT",
                f"Dish '{dish.name}' is not compatible with your 'veg' dietary preference.",
                status_code=422,
            )
    elif dietary_preference == "jain":
        if veg_type != "veg" or dish.is_vegetarian is not True or dish.jain_friendly is not True:
            raise SafetyViolationError(
                "DIETARY_CONFLICT",
                f"Dish '{dish.name}' is not verified as Jain-friendly.",
                status_code=422,
            )
    elif dietary_preference == "eggetarian":
        if veg_type not in ("veg", "egg"):
            raise SafetyViolationError(
                "DIETARY_CONFLICT",
                f"Dish '{dish.name}' is not compatible with your 'eggetarian' dietary preference.",
                status_code=422,
            )
    elif dietary_preference == "nonveg":
        return
    else:
        raise SafetyViolationError(
            "DIETARY_UNKNOWN",
            f"Unsupported dietary preference '{dietary_preference}'.",
            status_code=422,
        )


def validate_allergen_safety(dish: Dish, restricted_allergen_codes: set[str]) -> None:
    """Fail-closed allergen check using canonical dish_allergens links."""
    if not restricted_allergen_codes:
        return

    if not dish.allergens_known:
        raise SafetyViolationError(
            "ALLERGEN_UNKNOWN",
            f"Allergen information for '{dish.name}' is unknown and cannot be treated as safe.",
            status_code=422,
        )

    dish_codes = {a.code for a in dish.allergens}
    conflicts = sorted(dish_codes & restricted_allergen_codes)
    if conflicts:
        raise SafetyViolationError(
            "ALLERGEN_CONFLICT",
            f"Dish '{dish.name}' contains restricted allergen(s): {', '.join(conflicts)}.",
            status_code=422,
        )
