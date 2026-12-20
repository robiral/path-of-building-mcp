"""Trade search request bodies: stat groups and listing filters. No MCP imports and no network."""

from __future__ import annotations

import re
from typing import Any

from .prices_core import fold_name

RARITIES = ("normal", "magic", "rare", "unique", "nonunique")
LISTING_FILTERS = (
    "rarity", "online", "item_level_min", "links_min", "category", "corrupted", "fractured", "synthesised", "foulborn",
    "price_max", "price_currency",
)
_CATEGORY = re.compile(r"[a-z]+(?:\.[a-z]+)?")
_CURRENCY = re.compile(r"[a-z][a-z_-]{0,39}")


def _checked(value: str, pattern: re.Pattern, what: str) -> str:
    text = str(value).strip().lower()
    if not pattern.fullmatch(text):
        raise ValueError(f"Invalid trade {what} '{value}'")
    return text


def _stat_groups(filters: list[dict], pseudo: list[dict], count_min: int | None) -> list[dict]:
    if count_min is not None and filters:
        groups = [{"type": "count", "value": {"min": count_min}, "filters": filters}]
        return groups + ([{"type": "and", "filters": pseudo}] if pseudo else [])
    return [{"type": "and", "filters": filters + pseudo}] if filters or pseudo else []


def search_body(
    *,
    name: str | None = None,
    base: str | None = None,
    filters: list[dict] | None = None,
    pseudo: list[dict] | None = None,
    count_min: int | None = None,
    rarity: str | None = None,
    online: bool = True,
    item_level_min: int | None = None,
    links_min: int | None = None,
    category: str | None = None,
    corrupted: bool | None = None,
    fractured: bool | None = None,
    synthesised: bool | None = None,
    foulborn: bool | None = None,
    price_max: float | None = None,
    price_currency: str | None = None,
) -> dict:
    """The JSON body of a trade search sorted by price; ``count_min`` turns the stat filters into a count group."""
    query: dict[str, Any] = {"status": {"option": "online" if online else "any"}}
    if name:
        query["name"] = fold_name(name).strip()
    if base:
        query["type"] = fold_name(base).strip()
    stats = _stat_groups(list(filters or []), list(pseudo or []), count_min)
    if stats:
        query["stats"] = stats
    groups: dict[str, Any] = {}
    type_filters: dict[str, Any] = {}
    if rarity:
        if rarity.lower() not in RARITIES:
            raise ValueError(f"rarity must be one of: {', '.join(RARITIES)}")
        type_filters["rarity"] = {"option": rarity.lower()}
    if category:
        type_filters["category"] = {"option": _checked(category, _CATEGORY, "category")}
    if type_filters:
        groups["type_filters"] = {"filters": type_filters}
    misc: dict[str, Any] = {}
    if item_level_min is not None:
        misc["ilvl"] = {"min": item_level_min}
    flags = (("corrupted", corrupted), ("fractured_item", fractured), ("synthesised_item", synthesised),
             ("foulborn_item", foulborn))
    for key, flag in flags:
        if flag is not None:
            misc[key] = {"option": "true" if flag else "false"}
    if misc:
        groups["misc_filters"] = {"filters": misc}
    if links_min is not None:
        groups["socket_filters"] = {"filters": {"links": {"min": links_min}}}
    price: dict[str, Any] = {}
    if price_max is not None:
        price["max"] = price_max
    if price_currency:
        price["option"] = _checked(price_currency, _CURRENCY, "currency")
    if price:
        groups["trade_filters"] = {"filters": {"price": price}}
    if groups:
        query["filters"] = groups
    return {"query": query, "sort": {"price": "asc"}}
