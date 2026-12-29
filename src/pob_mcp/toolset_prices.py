"""Live price tools: poe.ninja prices, anonymous official trade searches and a build cost estimate."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Annotated, Any, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field, model_validator

from .app import run, server, to_text, user_error
from .gameinfo import pob_game_version
from .paths import find_pob_root
from .prices import Ninja, Trade, local_scope
from .prices_build import (
    amulet_anoints,
    anoint_recipe,
    league_report,
    override_names,
    price_build as _estimate,
    priced_at,
    rare_text,
    seq,
    with_warnings,
)
from .prices_query import LISTING_FILTERS
from .prices_stats import match_filter

__all__ = ["ModRequest", "league_info", "league_report", "price_build", "price_check", "rare_text", "trade_search"]

_ninja = Ninja()
_trade = Trade(ninja=_ninja)
_ITEM_TEXT_EXCLUSIVE = ("base", "name", "pseudo")

League = Annotated[str | None, Field(description="Trade league, e.g. 'Standard', 'Hardcore Covens'; omit for the current league (see league_info)")]


class ModRequest(BaseModel):
    """One mod filter for trade_search."""

    text: str = Field(description="Mod line as shown in game or in PoB, e.g. '+80 to maximum Life' or 'Allocates Constitution'")
    min: float | None = Field(default=None, description="Minimum value; defaults to the number in text")
    max: float | None = Field(default=None, description="Maximum value")
    local: bool | None = Field(
        default=None,
        description="Match the (Local) weapon/armour stat; by default weapon bases use it for every mod and armour or"
        " shield bases only for armour, evasion, energy shield, ward and block mods",
    )
    category: Literal["explicit", "implicit", "enchant", "fractured", "crafted", "pseudo"] | None = Field(
        default=None, description="Trade stat category to match first (default explicit, or the line's PoB tag)"
    )

    @model_validator(mode="after")
    def _ordered(self) -> ModRequest:
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"min ({self.min:g}) is greater than max ({self.max:g}) for '{self.text}'")
        return self


async def _threaded(func: Callable[..., Any], *args: Any, pass_tool_errors: bool = True) -> Any:
    try:
        return await asyncio.to_thread(func, *args)
    except Exception as exc:  # noqa: BLE001 - reported to the model
        if pass_tool_errors and isinstance(exc, ToolError):
            raise
        raise user_error(exc) from exc


def _as_items(items: Any) -> dict:
    if isinstance(items, list):
        items = {"equipped": [{"slot": entry.get("slot"), "item": entry} for entry in items if isinstance(entry, dict)]}
    return items if isinstance(items, dict) else {}


def _set_items(data: dict) -> dict:
    items = _as_items(data.get("items", data))
    side = _as_items(data.get("sideItems"))
    if side:
        hidden = [{**entry, "shown": False} for entry in seq(side.get("equipped"))]
        items = {**items, "equipped": seq(items.get("equipped")) + hidden}
    if "overrides" in data:
        items = {**items, "overrides": data["overrides"]}
    return items


async def _read_build(loadout: str | None) -> tuple[dict, dict, str | None]:
    if not loadout:
        return await run("items_list", detail=True, includeSide=True), await run("skills_list"), None
    data = await run("build_loadout_read", name=loadout)
    data = data if isinstance(data, dict) else {}
    skills = data.get("skills")
    if isinstance(skills, list):
        skills = {"groups": [group for group in skills if isinstance(group, dict)]}
    return _set_items(data), (skills if isinstance(skills, dict) else {}), data.get("loadout")


async def _engine_read(notes: list[str], what: str, method: str, **args: Any) -> Any:
    try:
        return await run(method, **args)
    except Exception as exc:  # noqa: BLE001 - an older engine or a missing set must not fail the estimate
        notes.append(f"{what} ({exc}).")
        return None


async def _item_set_entries(item_set: str, notes: list[str], equipped: list) -> list[dict]:
    """The item set's entries labelled by its title, minus items already priced (tree jewels, a shared item)."""
    data = await _engine_read(notes, f"Item set '{item_set}' was not priced", "build_item_set_read", name=item_set)
    data = data if isinstance(data, dict) else {}
    title = data.get("itemSet").get("title") if isinstance(data.get("itemSet"), dict) else None
    label = str(data.get("name") or title or item_set)
    priced = {entry["item"].get("id") for entry in equipped if isinstance(entry, dict) and isinstance(entry.get("item"), dict)}
    priced.discard(None)
    entries = []
    for entry in seq(_set_items(data).get("equipped")):
        if isinstance(entry, dict) and isinstance(entry.get("item"), dict) and entry["item"].get("id") not in priced:
            entries.append({**entry, "slot": f"{label}: {entry.get('slot') or entry['item'].get('slot')}"})
    return entries


async def _anoint_recipes(items: dict, notes: list[str]) -> dict[str, list[str]]:
    recipes: dict[str, list[str]] = {}
    for _, notable in amulet_anoints(items):
        if notable not in recipes:
            found = await _engine_read(notes, f"The '{notable}' anoint recipe was not found", "data_search_anoints", query=notable, limit=50)
            recipes[notable] = anoint_recipe(found, notable)
    return recipes


def _price_check(items: list[str], league: str | None, filters: dict) -> dict:
    if any(not isinstance(item, str) or not item.strip() for item in items):
        raise ValueError("items must be non-blank item names")
    name, warning = _ninja.resolve_league_or_unverified(league)
    rates = _ninja.rates(name)
    failures: list[str] = []
    results = _ninja.lookup(items, name, failures=failures, **filters)
    result = {"league": name, "pricedAt": priced_at(), "chaosPerDivine": round(rates["chaosPerDivine"], 2),
              "source": "poe.ninja", "results": results}
    missing = [item for item, rows in results.items() if not rows]
    if missing:
        result["notFound"] = missing
        if filters.get("item_type") is None:
            result["hint"] = ("Pass item_type to search one poe.ninja type, e.g. 'Tattoo', 'Runegraft', 'Scarab',"
                              " 'DivinationCard', 'DeliriumOrb', 'BaseType' or 'UniqueMap'.")
    return with_warnings(result, warning, *dict.fromkeys(failures))


def _mod_stats(mods: list[ModRequest], base: str | None) -> tuple[list[tuple[str, float | None, float | None] | dict], list[str]]:
    stats: list[tuple[str, float | None, float | None] | dict] = []
    unmatched = []
    for mod in mods:
        local = mod.local if mod.local is not None else local_scope(base)
        hit = _trade.match(mod.text, local=local, category=mod.category or "explicit")
        if hit is None:
            unmatched.append(mod.text)
            continue
        if hit.option is not None:
            stats.append(match_filter(hit, 0.0))
            continue
        low = mod.min if mod.min is not None else (hit.value if hit.value is not None and hit.value > 0 else None)
        if mod.min is None and low is not None and mod.max is not None and low > mod.max:
            low = None
        exact = hit.exact and mod.min is None and mod.max is None
        stats.append((hit.id, low, hit.value if exact else mod.max))
    return stats, unmatched


def _unmatched_warning(unmatched: Any) -> str | None:
    lines = [str(line) for line in seq(unmatched)]
    if not lines:
        return None
    return f"{len(lines)} mod line(s) matched no trade stat and were left out of the search: {'; '.join(lines)}"


def _finish(result: dict, detail: bool) -> dict:
    result["pricedAt"] = priced_at()
    if not detail:
        for listing in seq(result.get("listings")):
            listing.pop("mods", None)
    return result


def _trade_search(league: str | None, item_text: str | None, query: dict, mods: list[ModRequest], tolerance: float,
                  limit: int, detail: bool = True) -> dict:
    name, warning = _ninja.resolve_league_or_unverified(league)
    listing = {key: value for key, value in query.items() if key in LISTING_FILTERS and value is not None}
    if item_text:
        if mods or any(query.get(key) is not None for key in _ITEM_TEXT_EXCLUSIVE):
            raise ValueError("item_text searches cannot be combined with base, name, mods or pseudo; listing filters"
                             " (rarity, links_min, item_level_min, price_max, online, corrupted, category) are fine")
        result = {"league": name, **_trade.search_item_text(name, item_text, tolerance, limit, listing=listing or None)}
        return with_warnings(_finish(result, detail), warning, _unmatched_warning(result.get("unmatched")))
    stats, unmatched = _mod_stats(mods, query.get("base"))
    if not (stats or any(query.get(key) for key in ("pseudo", "base", "name", "category"))):
        raise ValueError(f"Nothing to search for; unmatched mod lines: {unmatched}" if unmatched else "Give item_text, or base, name, category, mods or pseudo")
    result = _trade.search(name, stats=stats, limit=limit, **{key: value for key, value in query.items() if value is not None})
    result = _finish({"league": name, **result, "unmatched": unmatched}, detail)
    return with_warnings(result, warning, _unmatched_warning(unmatched))


async def _rank(result: dict, rank_stat: str, slot: str | None) -> dict:
    listings = [listing for listing in seq(result.get("listings")) if listing.get("itemText")]
    if not listings:
        return result
    notes: list[str] = []
    candidates = [{"text": listing["itemText"]} for listing in listings]
    compared = await _engine_read(notes, "Listings were not ranked", "calc_compare_items", candidates=candidates, slot=slot,
                                  stat=rank_stat, limit=1)
    for row in seq(compared.get("results") if isinstance(compared, dict) else None):
        index = row.get("index") if isinstance(row, dict) else None
        if not isinstance(index, int) or not 0 < index <= len(listings):
            continue
        listing, delta = listings[index - 1], row.get("statDelta")
        if row.get("error"):
            listing["rankError"] = str(row["error"])
        if isinstance(delta, (int, float)):
            listing["statDelta"] = delta
            if listing.get("divine"):
                listing["statDeltaPerDivine"] = round(delta / listing["divine"], 3)
    if isinstance(compared, dict):
        result["rankedBy"] = compared.get("stat") or rank_stat
    return with_warnings(result, None, result.pop("warning", None), *notes)


def _price_build(items: dict, skills: dict, league: str | None, include_rares: bool, rare_limit: int,
                 recipes: dict[str, list[str]] | None = None, overrides: list[str] | None = None,
                 notes: list[str] | None = None, failures: dict[str, list[str]] | None = None) -> dict:
    return _estimate(_ninja, _trade, items, skills, league, include_rares, rare_limit, anoint_recipes=recipes,
                     overrides=overrides, notes=notes, failures=failures)


@server.tool()
async def price_check(
    items: Annotated[list[str], Field(min_length=1, description="Names of uniques, gems, Viscera, currency, tattoos, scarabs or cards, e.g. ['Kaom's Heart', 'Arc', 'Divine Orb']")],
    league: League = None,
    item_type: Annotated[str | None, Field(description="poe.ninja type to search only, e.g. 'UniqueArmour', 'SkillGem', 'Viscera', 'Currency', 'Oil', 'Tattoo', 'Runegraft', 'Scarab', 'DivinationCard', 'BaseType'")] = None,
    gem_level: Annotated[int | None, Field(ge=1, le=21)] = None,
    gem_quality: Annotated[int | None, Field(ge=0, le=23)] = None,
    corrupted: bool | None = None,
    links: Annotated[int | None, Field(ge=0, le=6, description="Linked sockets (5 or 6 for linked uniques, 0 for unlinked)")] = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 8,
) -> str:
    """Live poe.ninja prices (chaos and divines, poe.ninja's listing-based estimate) for uniques, gems, Viscera and
    exchange items, plus the Divine Orb rate and pricedAt; current challenge league by default. lowConfidence means
    fewer than 5 listings; notFound lists names with no match (try item_type). Ruthless leagues are not tracked."""
    filters = {"item_type": item_type, "gem_level": gem_level, "gem_quality": gem_quality, "corrupted": corrupted,
               "links": links, "limit": limit}
    return to_text(await _threaded(_price_check, items, league, filters))


@server.tool()
async def trade_search(
    league: League = None,
    item_text: Annotated[str | None, Field(description="PoB or in-game item text; searches for similar items (mods at least value * (1 - tolerance)); combine with listing filters only")] = None,
    base: Annotated[str | None, Field(description="Base type, e.g. 'Vaal Regalia'")] = None,
    name: Annotated[str | None, Field(description="Unique name")] = None,
    mods: Annotated[list[ModRequest] | None, Field(description="Mod lines to require; anoints, cluster enchants and jewel options match as options")] = None,
    pseudo: Annotated[dict[str, float | dict[str, float]] | None, Field(description="Pseudo totals: a minimum or {min, max}, e.g. {'total life': 70, 'total to cold resistance': {'min': 30}}")] = None,
    tolerance: Annotated[float, Field(ge=0, le=0.9)] = 0.1,
    item_level_min: Annotated[int | None, Field(ge=1, le=100)] = None,
    links_min: Annotated[int | None, Field(ge=1, le=6)] = None,
    rarity: Annotated[Literal["normal", "magic", "rare", "unique", "nonunique"] | None, Field(description="Item rarity")] = None,
    category: Annotated[str | None, Field(description="Trade item category, e.g. 'accessory.ring', 'armour.chest', 'jewel', 'weapon.bow'")] = None,
    online: Annotated[bool, Field(description="Only sellers online now")] = True,
    price_max: Annotated[float | None, Field(gt=0, description="Highest asking price (in price_currency, else chaos equivalent)")] = None,
    price_currency: Annotated[str | None, Field(description="Trade currency id for price_max, e.g. 'chaos', 'divine'")] = None,
    corrupted: bool | None = None,
    fractured: bool | None = None,
    synthesised: bool | None = None,
    rank_stat: Annotated[str | None, Field(description="Rank listings by the change in this stat, e.g. 'CombinedDPS', 'Life' (adds statDelta and statDeltaPerDivine)")] = None,
    slot: Annotated[str | None, Field(description="Slot to try listings in for rank_stat (auto-picked if omitted)")] = None,
    detail: Annotated[bool, Field(description="Include each listing's mod list (itemText always has them)")] = False,
    limit: Annotated[int, Field(ge=1, le=10)] = 10,
) -> str:
    """Cheapest listings on the official trade site (anonymous, rate limited), prices in chaos and divines, with the
    trade-site URL and pricedAt. Each listing has itemText for what_if or compare_items; rank_stat compares them
    against the equipped item in one call. A warning lists mod lines left out of the search."""
    query = {"base": base, "name": name, "pseudo": pseudo, "item_level_min": item_level_min, "links_min": links_min,
             "rarity": rarity, "category": category, "online": online, "price_max": price_max,
             "price_currency": price_currency, "corrupted": corrupted, "fractured": fractured, "synthesised": synthesised}
    result = await _threaded(_trade_search, league, item_text, query, mods or [], tolerance, limit, detail)
    return to_text(await _rank(result, rank_stat, slot) if rank_stat else result)


@server.tool()
async def price_build(
    league: League = None,
    include_rares: Annotated[bool, Field(description="Also price rares, roll-sensitive and Foulborn uniques from trade searches (2 requests each, rate limited)")] = False,
    rare_limit: Annotated[int, Field(ge=1, le=12)] = 6,
    loadout: Annotated[str | None, Field(description="Price this PoB loadout (read only: the active loadout is unchanged)")] = None,
    item_set: Annotated[str | None, Field(description="Also price this item set, e.g. an Animate Guardian set (added to the total)")] = None,
) -> str:
    """Estimated cost of the current build (or a loadout): uniques, gems, Viscera, anoint oils and tattoos from
    poe.ninja, rares from trade listings when include_rares, with totals in chaos and divines, coverage, complete,
    the league, pricedAt and the unpriced items. Weapon swap and hidden graft slots are in excludedSlots, outside
    the total; uniques with an ambiguous poe.ninja variant are in unpriced with a price range (uncertainRange)."""
    items, skills, name = await _read_build(loadout)
    notes: list[str] = []
    failures: dict[str, list[str]] = {"item_set": [], "tattoo": []}
    if item_set:
        equipped = seq(items.get("equipped"))
        extra = await _item_set_entries(item_set, failures["item_set"], equipped)
        items = {**items, "equipped": equipped + extra}
    recipes = await _anoint_recipes(items, notes)
    if loadout:
        tree = items
        if "overrides" not in tree:
            failures["tattoo"].append("Tattoos were not priced (loadout did not report tree overrides).")
    else:
        tree = await _engine_read(failures["tattoo"], "Tattoos were not priced", "tree_allocated")
    result = await _threaded(_price_build, items, skills, league, include_rares, rare_limit, recipes,
                             override_names(tree), notes, failures)
    return to_text({"loadout": name, **result} if name else result)


@server.tool()
async def league_info() -> str:
    """The game league the MCP prices against (current challenge league from the trade site, or POB_MCP_LEAGUE),
    every trade league, the patch and league the bundled Path of Building models, and a warning when they differ.
    Call it at the start of a build session."""
    root = find_pob_root()
    pob = pob_game_version(root) if root else {"pobVersion": None, "patch": None, "league": None}
    return to_text(await _threaded(league_report, _ninja, pob))
