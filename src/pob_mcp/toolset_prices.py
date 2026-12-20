"""Live price tools: poe.ninja prices, anonymous official trade searches and a build cost estimate."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field, model_validator

from .app import run, server, to_text, user_error
from .gameinfo import pob_game_version
from .paths import find_pob_root
from .prices import Ninja, Trade, local_scope
from .prices_build import league_report, price_build as _estimate, rare_text, seq, with_warnings

__all__ = ["ModRequest", "league_info", "league_report", "price_build", "price_check", "rare_text", "trade_search"]

_ninja = Ninja()
_trade = Trade(ninja=_ninja)

League = Annotated[str | None, Field(description="Trade league, e.g. 'Standard', 'Hardcore Covens'; omit for the current league (see league_info)")]


class ModRequest(BaseModel):
    """One mod filter for trade_search."""

    text: str = Field(description="Mod line as shown in game or in PoB, e.g. '+80 to maximum Life'")
    min: float | None = Field(default=None, description="Minimum value; defaults to the number in text")
    max: float | None = Field(default=None, description="Maximum value")
    local: bool | None = Field(
        default=None,
        description="Match the (Local) weapon/armour stat; by default weapon bases use it for every mod and armour or"
        " shield bases only for armour, evasion, energy shield, ward and block mods",
    )

    @model_validator(mode="after")
    def _ordered(self) -> ModRequest:
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"min ({self.min:g}) is greater than max ({self.max:g}) for '{self.text}'")
        return self


async def _threaded(func: Callable[..., Any], *args: Any) -> Any:
    try:
        return await asyncio.to_thread(func, *args)
    except ToolError:
        raise
    except Exception as exc:  # noqa: BLE001 - reported to the model
        raise user_error(exc) from exc


async def _read_build(loadout: str | None) -> tuple[dict, dict, str | None]:
    if not loadout:
        return await run("items_list", detail=True), await run("skills_list"), None
    data = await run("build_loadout_read", name=loadout)
    data = data if isinstance(data, dict) else {}
    items, skills = data.get("items"), data.get("skills")
    if isinstance(items, list):
        items = {"equipped": [{"slot": entry.get("slot"), "item": entry} for entry in items if isinstance(entry, dict)]}
    if isinstance(skills, list):
        skills = {"groups": [group for group in skills if isinstance(group, dict)]}
    return (items if isinstance(items, dict) else {}), (skills if isinstance(skills, dict) else {}), data.get("loadout")


def _price_check(items: list[str], league: str | None, filters: dict) -> dict:
    if any(not isinstance(item, str) or not item.strip() for item in items):
        raise ValueError("items must be non-blank item names")
    name, warning = _ninja.resolve_league_or_unverified(league)
    rates = _ninja.rates(name)
    results = _ninja.lookup(items, name, **filters)
    result = {"league": name, "chaosPerDivine": round(rates["chaosPerDivine"], 2), "source": "poe.ninja", "results": results}
    return with_warnings(result, warning)


def _mod_stats(mods: list[ModRequest], base: str | None) -> tuple[list[tuple[str, float | None, float | None]], list[str]]:
    stats, unmatched = [], []
    for mod in mods:
        hit = _trade.match_line(mod.text, local=mod.local if mod.local is not None else local_scope(base))
        if hit is None:
            unmatched.append(mod.text)
            continue
        stat_id, value = hit
        low = mod.min if mod.min is not None else (value if value is not None and value > 0 else None)
        if mod.min is None and low is not None and mod.max is not None and low > mod.max:
            low = None
        stats.append((stat_id, low, mod.max))
    return stats, unmatched


def _unmatched_warning(unmatched: Any) -> str | None:
    lines = [str(line) for line in seq(unmatched)]
    if not lines:
        return None
    return f"{len(lines)} mod line(s) matched no trade stat and were left out of the search: {'; '.join(lines)}"


def _trade_search(league: str | None, item_text: str | None, query: dict, mods: list[ModRequest], tolerance: float, limit: int) -> dict:
    name, warning = _ninja.resolve_league_or_unverified(league)
    if item_text:
        if mods or any(value is not None for value in query.values()):
            raise ValueError("item_text searches cannot be combined with base, name, mods, pseudo or other filters")
        result = {"league": name, **_trade.search_item_text(name, item_text, tolerance, limit)}
        return with_warnings(result, warning, _unmatched_warning(result.get("unmatched")))
    stats, unmatched = _mod_stats(mods, query.get("base"))
    if not (stats or query.get("pseudo") or query.get("base") or query.get("name")):
        raise ValueError(f"Nothing to search for; unmatched mod lines: {unmatched}" if unmatched else "Give item_text, or base, name, mods or pseudo")
    result = _trade.search(name, stats=stats, limit=limit, **{key: value for key, value in query.items() if value is not None})
    return with_warnings({"league": name, **result, "unmatched": unmatched}, warning, _unmatched_warning(unmatched))


def _price_build(items: dict, skills: dict, league: str | None, include_rares: bool, rare_limit: int) -> dict:
    return _estimate(_ninja, _trade, items, skills, league, include_rares, rare_limit)


@server.tool()
async def price_check(
    items: Annotated[list[str], Field(min_length=1, description="Names of uniques, gems, Viscera or currency, e.g. ['Kaom's Heart', 'Arc', 'Divine Orb']")],
    league: League = None,
    item_type: Annotated[str | None, Field(description="poe.ninja type to search only, e.g. 'UniqueArmour', 'SkillGem', 'Viscera', 'Currency', 'BaseType'")] = None,
    gem_level: Annotated[int | None, Field(ge=1, le=21)] = None,
    gem_quality: Annotated[int | None, Field(ge=0, le=23)] = None,
    corrupted: bool | None = None,
    links: Annotated[int | None, Field(ge=0, le=6, description="Linked sockets (5 or 6 for linked uniques, 0 for unlinked)")] = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 8,
) -> str:
    """Live poe.ninja prices (chaos and divines, poe.ninja's listing-based estimate) for uniques, gems, Viscera and
    exchange currency, plus the Divine Orb rate; current challenge league by default. lowConfidence means fewer
    than 5 listings."""
    filters = {"item_type": item_type, "gem_level": gem_level, "gem_quality": gem_quality, "corrupted": corrupted,
               "links": links, "limit": limit}
    return to_text(await _threaded(_price_check, items, league, filters))


@server.tool()
async def trade_search(
    league: League = None,
    item_text: Annotated[str | None, Field(description="PoB or in-game item text; searches for similar items (mods at least value * (1 - tolerance))")] = None,
    base: Annotated[str | None, Field(description="Base type, e.g. 'Vaal Regalia'")] = None,
    name: Annotated[str | None, Field(description="Unique name")] = None,
    mods: Annotated[list[ModRequest] | None, Field(description="Mod lines to require")] = None,
    pseudo: Annotated[dict[str, float] | None, Field(description="Pseudo totals with minimums, e.g. {'total life': 70, 'total elemental resistance': 80}")] = None,
    tolerance: Annotated[float, Field(ge=0, le=0.9)] = 0.1,
    item_level_min: Annotated[int | None, Field(ge=1, le=100)] = None,
    links_min: Annotated[int | None, Field(ge=1, le=6)] = None,
    limit: Annotated[int, Field(ge=1, le=10)] = 10,
) -> str:
    """Cheapest online listings on the official trade site (anonymous, rate limited), prices in chaos and divines, with
    the trade-site URL. Each listing has itemText: pass it to what_if([{tool:'equip_item', args:{text, slot}}]) or
    compare_items to rank listings by stat gain per chaos. A warning lists mod lines left out of the search."""
    query = {"base": base, "name": name, "pseudo": pseudo, "item_level_min": item_level_min, "links_min": links_min}
    return to_text(await _threaded(_trade_search, league, item_text, query, mods or [], tolerance, limit))


@server.tool()
async def price_build(
    league: League = None,
    include_rares: Annotated[bool, Field(description="Also price rares from trade searches (2 requests each, rate limited)")] = False,
    rare_limit: Annotated[int, Field(ge=1, le=12)] = 6,
    loadout: Annotated[str | None, Field(description="Price this PoB loadout (read only: the active loadout is unchanged)")] = None,
) -> str:
    """Estimated cost of the current build (or a loadout): uniques, gems and Viscera from poe.ninja, rares from trade
    listings when include_rares, with totals in chaos and divines, the league, pricedAt and the unpriced items.
    Uniques whose poe.ninja variant is ambiguous are listed in unpriced with a price range (uncertainRange)."""
    items, skills, name = await _read_build(loadout)
    result = await _threaded(_price_build, items, skills, league, include_rares, rare_limit)
    return to_text({"loadout": name, **result} if name else result)


@server.tool()
async def league_info() -> str:
    """The game league the MCP prices against (current challenge league from the trade site, or POB_MCP_LEAGUE),
    every trade league, the patch and league the bundled Path of Building models, and a warning when they differ.
    Call it at the start of a build session."""
    root = find_pob_root()
    pob = pob_game_version(root) if root else {"pobVersion": None, "patch": None, "league": None}
    return to_text(await _threaded(league_report, _ninja, pob))
