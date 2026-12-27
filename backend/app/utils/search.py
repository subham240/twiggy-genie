"""Typo-tolerant food search helpers shared by Commerce API and MCP tools.

Zero extra dependencies — uses normalized spelling aliases + parameterized SQL `ILIKE`,
falling back to `difflib` fuzzy matching against distinct real dish names only when
direct SQL matching returns zero results.
"""

from __future__ import annotations

import difflib
import re
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.dish import Dish
from app.models.restaurant import Restaurant

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Canonical Indian/English food synonym & common misspelling groups (all lowercase)
_VARIANT_GROUPS: tuple[tuple[str, ...], ...] = (
    ("biryani", "biriani", "biriyani", "briyani", "beriyani", "birani", "biryanis", "byriani"),
    ("paneer", "panir", "panner", "panneer"),
    ("dosa", "dossa", "dosai", "dosas"),
    ("idli", "idly", "idlis"),
    ("vada", "wada", "vadas"),
    ("chicken", "chiken", "chkn", "chikn"),
    ("mutton", "muton", "lamb"),
    ("noodles", "noodle", "noodels", "nodles", "nodel", "chowmein", "chowmin"),
    ("chilli", "chili", "chilly"),
    ("manchurian", "manchuriyan", "manchuri"),
    ("paratha", "parata", "parota", "parotta", "parantha"),
    ("kebab", "kabab", "kabob", "kebabs"),
    ("tikka", "tika", "tikkaa"),
    ("gulab", "gulam"),
    ("jamun", "jammun", "jaamun"),
    ("pulao", "pulav", "pilaf", "polao"),
    ("bhature", "bhatura", "bhathure"),
    ("chole", "chhole", "chana"),
    ("dal", "daal", "dhal"),
    ("khichdi", "khichri", "kichdi"),
    ("uttapam", "uthappam", "utthapam"),
    ("samosa", "samossa", "samosas"),
    ("prawn", "prawns", "shrimp", "jhinga"),
    ("fish", "machli", "machhi"),
    ("egg", "eggs", "anda"),
    ("rice", "chawal"),
    ("dessert", "desserts", "sweet", "sweets", "mithai"),
    ("seafood", "sea food"),
)

_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "of",
        "in",
        "for",
        "with",
        "and",
        "or",
        "to",
        "me",
        "my",
        "i",
        "want",
        "need",
        "some",
        "something",
        "food",
        "dish",
        "dishes",
        "item",
        "order",
        "find",
        "show",
        "give",
        "get",
        "only",
        "please",
        "bhai",
        "kuch",
        "ek",
        "kar",
        "do",
        "dikhao",
    }
)


def _lookup_variants(word: str) -> list[str]:
    out = [word]
    if len(word) > 4 and word.endswith("s"):
        out.append(word[:-1])
    for group in _VARIANT_GROUPS:
        if word in group or (len(word) > 4 and word[:-1] in group):
            for variant in group:
                if variant not in out:
                    out.append(variant)
    return out


def expand_food_terms(raw_query: str) -> list[str]:
    """Return deduplicated lowercase search terms + common spelling variants for `raw_query`."""
    cleaned = (raw_query or "").strip().lower()
    if not cleaned:
        return []
    tokens = [t for t in _TOKEN_RE.findall(cleaned) if len(t) >= 2 and t not in _STOP_WORDS]
    if not tokens:
        tokens = [t for t in _TOKEN_RE.findall(cleaned) if len(t) >= 2]
    terms: list[str] = []
    if cleaned not in terms:
        terms.append(cleaned)
    for tok in tokens:
        for variant in _lookup_variants(tok):
            if variant not in terms:
                terms.append(variant)
    return terms[:16]


def build_dish_ilike_clause(terms: list[str], *, exact_names: list[str] | None = None) -> Any:
    """Build a parameterized SQLAlchemy OR clause matching Dish name or cuisine."""
    preds: list[Any] = []
    for t in terms:
        pat = f"%{t}%"
        preds.append(Dish.name.ilike(pat))
        preds.append(Dish.cuisine.ilike(pat))
    if exact_names:
        preds.append(Dish.name.in_(exact_names))
    return or_(*preds) if preds else None


def find_fuzzy_dish_names(
    session: Session,
    raw_query: str,
    *,
    city: str | None = None,
    restaurant_id: int | None = None,
    cutoff: float = 0.72,
    max_matches: int = 20,
) -> list[str]:
    """Fuzzy-match `raw_query` against distinct real dish names (only called when SQL returns 0).

    Because the distinct dish vocabulary in PostgreSQL is small (~50-200 names), this handles
    arbitrary typos (e.g., 'briyni', 'chiken tika', 'masla dosa') without external extensions.
    """
    cleaned = (raw_query or "").strip().lower()
    if not cleaned:
        return []
    query_tokens = [t for t in _TOKEN_RE.findall(cleaned) if len(t) >= 3 and t not in _STOP_WORDS]
    if not query_tokens:
        query_tokens = [cleaned]

    expanded_query_tokens: set[str] = set()
    for qt in query_tokens:
        expanded_query_tokens.update(_lookup_variants(qt))

    stmt = select(Dish.name).distinct().join(Restaurant, Dish.restaurant_id == Restaurant.id)
    if city:
        stmt = stmt.where(func.lower(Restaurant.city) == city.strip().lower())
    if restaurant_id is not None:
        stmt = stmt.where(Dish.restaurant_id == restaurant_id)
    stmt = stmt.where(Dish.is_available.is_(True))

    candidate_names = list(session.execute(stmt).scalars().all())
    scored: list[tuple[float, str]] = []
    for name in candidate_names:
        low_name = name.lower()
        base_name = low_name.split(" (")[0].strip()
        name_words = _TOKEN_RE.findall(base_name)
        best = difflib.SequenceMatcher(None, cleaned, base_name).ratio()
        for qt in expanded_query_tokens:
            for nw in name_words:
                if qt in nw or nw in qt:
                    if len(qt) >= 3 and len(nw) >= 3:
                        best = max(best, 0.90)
                else:
                    best = max(best, difflib.SequenceMatcher(None, qt, nw).ratio())
        if best >= cutoff:
            scored.append((best, name))

    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [name for _score, name in scored[:max_matches]]
