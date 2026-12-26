"""Pure normalization utilities for dietary tags and allergen codes."""

from __future__ import annotations

from collections.abc import Iterable

VALID_VEG_TYPES = frozenset({"veg", "egg", "nonveg", "unknown"})

_VEG_ALIASES = {
    "veg": "veg",
    "vegetarian": "veg",
    "egg": "egg",
    "eggetarian": "egg",
    "eggitarian": "egg",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "non vegetarian": "nonveg",
}

ALLERGEN_DISPLAY_NAMES = {
    "dairy": "Dairy",
    "gluten": "Gluten",
    "soy": "Soy",
    "peanut": "Peanut",
    "tree_nut": "Tree Nut",
    "egg": "Egg",
    "shellfish": "Shellfish",
}


def normalize_veg_type(raw: str | None) -> str:
    """Conservatively normalize veg_type; unknown or blank values map to 'unknown'."""
    if not raw or not isinstance(raw, str):
        return "unknown"
    key = " ".join(raw.strip().lower().split())
    return _VEG_ALIASES.get(key, "unknown")


def derive_is_vegetarian(veg_type: str) -> bool | None:
    """Conservatively derive vegetarian boolean; returns None for unknown values."""
    if veg_type == "veg":
        return True
    if veg_type in ("egg", "nonveg"):
        return False
    return None


def normalize_allergen_code(raw: str) -> str:
    """Normalize an allergen token to lowercase snake_case without losing distinctions."""
    cleaned = raw.strip().lower().replace("-", "_").replace(" ", "_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_")


def normalize_allergen_list(raw_values: Iterable[str]) -> list[str]:
    """Normalize, deduplicate, and sort allergen codes deterministically."""
    result = {normalize_allergen_code(v) for v in raw_values if isinstance(v, str) and v.strip()}
    result.discard("")
    return sorted(result)


def allergen_display_name(code: str) -> str:
    """Return human-readable allergen label."""
    if code in ALLERGEN_DISPLAY_NAMES:
        return ALLERGEN_DISPLAY_NAMES[code]
    return code.replace("_", " ").title()
