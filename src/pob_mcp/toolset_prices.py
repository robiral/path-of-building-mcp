"""Live price tools: poe.ninja prices, anonymous official trade searches and a build cost estimate."""

from __future__ import annotations

import asyncio
import os
import re
import statistics
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated, Any
from urllib.parse import quote

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from . import net
from .app import run, server, to_text, user_error
from .gameinfo import pob_game_version, same_league
from .paths import find_pob_root
from .prices import Ninja, Trade
from .prices_ninja import LEAGUE_ENV

_ninja = Ninja()
_trade = Trade(ninja=_ninja)

RARE_TOLERANCE = 0.15
RARE_SAMPLE = 5
RARE_FETCH = 10
LOOKUP_LIMIT = 50
UNIQUE_RARITIES = ("UNIQUE", "RELIC")
TAGGED_FLAGS = ("enchant", "crafted", "fractured")

_ANNOTATION = re.compile(r"\s*\[(?:NOT SUPPORTED BY POB|no calculation effect|applied to the passives).*\]$")
_FLAGS = re.compile(r"\s*\(((?:enchant|crafted|fractured|disabled)(?:, (?:enchant|crafted|fractured|disabled))*)\)$")

League = Annotated[str | None, Field(description="Trade league, e.g. 'Standard', 'Hardcore Covens'; omit for the current league (see league_info)")]


class ModRequest(BaseModel):
    """One mod filter for trade_search."""

    text: str = Field(description="Mod line as shown in game or in PoB, e.g. '+80 to maximum Life'")
    min: float | None = Field(default=None, description="Minimum value; defaults to the number in text")
    max: float | None = Field(default=None, description="Maximum value")


def _seq(value: Any) -> list:
    return value if isinstance(value, list) else []


def _league(league: str | None) -> str:
    return _ninja.resolve_league(league)


async def _threaded(func: Callable[..., Any], *args: Any) -> Any:
    try:
        return await asyncio.to_thread(func, *args)
    except ToolError:
        raise
    except Exception as exc:  # noqa: BLE001 - reported to the model
        raise user_error(exc) from exc


def _title(item: dict) -> str:
    name, base = str(item.get("name") or ""), str(item.get("base") or "")
    return name[: -len(base) - 2] if base and name.endswith(", " + base) else name


def _rarity(item: dict) -> str:
    return str(item.get("rarity") or "").upper()


def _links(sockets: Any) -> int:
    return max((len(group.split("-")) for group in str(sockets or "").split()), default=0)


def _mod_line(line: Any) -> str | None:
    text = _ANNOTATION.sub("", str(line or "")).strip()
    flags: list[str] = []
    if match := _FLAGS.search(text):
        flags = match.group(1).split(", ")
        text = text[: match.start()].rstrip()
    if not text or "disabled" in flags:
        return None
    tag = next((flag for flag in TAGGED_FLAGS if flag in flags), None)
    return (f"{{{tag}}}" if tag else "") + text


def rare_text(item: dict) -> str:
    """PoB paste text for an items_list(detail=True) rare, built from its mod lists (never its raw text)."""
    implicits = [m for m in map(_mod_line, _seq(item.get("enchants")) + _seq(item.get("implicits"))) if m]
    explicits = [m for m in map(_mod_line, _seq(item.get("explicits"))) if m]
    lines = ["Rarity: RARE", _title(item), str(item.get("base") or "")]
    if item.get("itemLevel"):
        lines.append(f"Item Level: {item['itemLevel']}")
    lines.append(f"Implicits: {len(implicits)}")
    return "\n".join(lines + implicits + explicits)


def _exact(rows: list[dict], name: str) -> list[dict]:
    return [row for row in rows if str(row.get("name") or "").lower() == name.lower()]


def _closest_gem(rows: list[dict], level: int, quality: int) -> dict | None:
    def distance(row: dict) -> tuple:
        return (
            abs((row.get("gemLevel") or 0) - level),
            abs((row.get("gemQuality") or 0) - quality),
            bool(row.get("corrupted")),
            row["chaos"],
        )

    return min(rows, key=distance) if rows else None


def _pick_unique(rows: list[dict], links: int) -> dict | None:
    wanted = links if links >= 5 else 0
    pool = [row for row in rows if (row.get("links") or 0) == wanted] or rows
    return min(pool, key=lambda row: row["chaos"]) if pool else None


class _Ledger:
    def __init__(self, per_divine: float):
        self.per_divine = per_divine
        self.priced: list[dict] = []
        self.unpriced: list[dict] = []

    def add(self, kind: str, where: str, name: str, chaos: float, **extra: Any) -> None:
        entry = {"kind": kind, "for": where, "name": name, "chaos": round(chaos, 2), "divine": round(chaos / self.per_divine, 3)}
        self.priced.append({**entry, **{key: value for key, value in extra.items() if value not in (None, [], "")}})

    def skip(self, where: str, name: str, reason: str, **extra: Any) -> None:
        self.unpriced.append({"for": where, "name": name, "reason": reason, **{k: v for k, v in extra.items() if v}})

    def summary(self) -> dict:
        total = sum(entry["chaos"] for entry in self.priced)
        by_kind: dict[str, float] = {}
        for entry in self.priced:
            by_kind[entry["kind"]] = round(by_kind.get(entry["kind"], 0.0) + entry["chaos"], 2)
        return {
            "total": {"chaos": round(total, 1), "divine": round(total / self.per_divine, 2)},
            "byKind": by_kind,
            "priced": self.priced,
            "unpriced": self.unpriced,
        }


def _price_uniques(ledger: _Ledger, league: str, uniques: list[tuple[str, dict]]) -> None:
    found = _ninja.lookup(sorted({_title(item) for _, item in uniques}), league, limit=LOOKUP_LIMIT) if uniques else {}
    for slot, item in uniques:
        title = _title(item)
        links = _links(item.get("sockets"))
        row = _pick_unique(_exact(found.get(title) or [], title), links)
        if row is None:
            ledger.skip(slot, title, "not listed on poe.ninja")
            continue
        ledger.add("unique", slot, title, row["chaos"], source="poe.ninja", links=row.get("links"),
                   variant=row.get("variant"), lowConfidence=row.get("lowConfidence") or None)


def _price_viscera(ledger: _Ledger, league: str, viscera: list[tuple[str, dict]]) -> None:
    names = sorted({name for _, item in viscera for name in (_title(item), str(item.get("base") or "")) if name})
    found = _ninja.lookup(names, league, item_type="Viscera", limit=LOOKUP_LIMIT) if names else {}
    for slot, item in viscera:
        title, base = _title(item), str(item.get("base") or "")
        rows = _exact(found.get(title) or [], title) or _exact(found.get(base) or [], base)
        if not rows:
            ledger.skip(slot, title, "not listed on poe.ninja")
            continue
        ledger.add("viscera", slot, title, min(row["chaos"] for row in rows), source="poe.ninja")


def _build_gems(skills: dict) -> list[tuple[str, dict]]:
    gems = []
    for group in _seq(skills.get("groups")):
        if not isinstance(group, dict) or group.get("source") or group.get("enabled") is False:
            continue
        label = group.get("label") or group.get("displayLabel") or f"group {group.get('index')}"
        gems += [(str(label), gem) for gem in _seq(group.get("gems")) if isinstance(gem, dict) and gem.get("enabled") is not False]
    return gems


def _price_gems(ledger: _Ledger, league: str, skills: dict) -> None:
    gems = _build_gems(skills)
    names = sorted({name for _, gem in gems for name in _gem_names(gem)})
    found = _ninja.lookup(names, league, item_type="SkillGem", limit=LOOKUP_LIMIT) if names else {}
    for label, gem in gems:
        level, quality = int(gem.get("level") or 1), int(gem.get("quality") or 0)
        rows = next((hits for name in _gem_names(gem) if (hits := _exact(found.get(name) or [], name))), [])
        row = _closest_gem(rows, level, quality)
        if row is None:
            ledger.skip(label, str(gem.get("name")), "not listed on poe.ninja")
            continue
        exact = row.get("gemLevel") == level and (row.get("gemQuality") or 0) == quality
        ledger.add("gem", label, row["name"], row["chaos"], source="poe.ninja", level=level, quality=quality,
                   matchedVariant=None if exact else row.get("variant") or f"{row.get('gemLevel')}/{row.get('gemQuality') or 0}")


def _gem_names(gem: dict) -> tuple[str, ...]:
    name = str(gem.get("name") or "")
    return (f"{name} Support", name) if gem.get("support") and not name.endswith(" Support") else (name,)


def _price_rares(ledger: _Ledger, league: str, rares: list[tuple[str, dict]], include: bool, limit: int) -> None:
    searched = 0
    for slot, item in rares:
        title = _title(item)
        if not include:
            ledger.skip(slot, title, "rare: pass include_rares=true to price it from trade listings")
            continue
        if searched >= limit:
            ledger.skip(slot, title, "rare: rare_limit reached")
            continue
        searched += 1
        try:
            result = _trade.search_item_text(league, rare_text(item), RARE_TOLERANCE, RARE_FETCH)
        except (net.NetError, ValueError) as exc:
            ledger.skip(slot, title, f"trade search failed: {exc}")
            continue
        prices = sorted(entry["chaos"] for entry in _seq(result.get("listings")) if entry.get("chaos") is not None)[:RARE_SAMPLE]
        if not prices:
            ledger.skip(slot, title, "no trade listings priced in a currency poe.ninja knows", url=result.get("url"))
            continue
        ledger.add("rare", slot, title, statistics.median(prices), source="trade (median of the cheapest listings)",
                   listings=len(prices), url=result.get("url"), unmatched=result.get("unmatched"))


def _price_build(items: dict, skills: dict, league: str | None, include_rares: bool, rare_limit: int) -> dict:
    name = _league(league)
    per_divine = float(_ninja.rates(name)["chaosPerDivine"])
    ledger = _Ledger(per_divine)
    equipped = [
        (str(entry.get("slot")), entry["item"])
        for entry in _seq(items.get("equipped"))
        if isinstance(entry, dict) and isinstance(entry.get("item"), dict)
    ]
    viscera = [(slot, item) for slot, item in equipped if item.get("type") == "Viscera"]
    rest = [(slot, item) for slot, item in equipped if item.get("type") != "Viscera"]
    _price_uniques(ledger, name, [(slot, item) for slot, item in rest if _rarity(item) in UNIQUE_RARITIES])
    _price_viscera(ledger, name, viscera)
    _price_gems(ledger, name, skills)
    _price_rares(ledger, name, [(slot, item) for slot, item in rest if _rarity(item) == "RARE"], include_rares, rare_limit)
    for slot, item in rest:
        if _rarity(item) not in UNIQUE_RARITIES + ("RARE",):
            ledger.skip(slot, _title(item), f"{_rarity(item).lower() or 'unknown'} item: price it with trade_search if it matters")
    return {
        "league": name,
        "pricedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chaosPerDivine": round(per_divine, 2),
        **ledger.summary(),
    }


async def _read_build(loadout: str | None) -> tuple[dict, dict]:
    if not loadout:
        return await run("items_list", detail=True), await run("skills_list")
    listing = await run("build_loadout_list")
    loadouts = [entry for entry in _seq(listing.get("loadouts")) if isinstance(entry, dict)]
    current = next((entry.get("name") for entry in loadouts if entry.get("active")), None)
    if current is None:
        raise ToolError("No loadout is active, so price_build could not switch back; switch to one with manage_loadouts first")
    if str(current).lower() == loadout.strip().lower():
        return await run("items_list", detail=True), await run("skills_list")
    await run("build_loadout_switch", name=loadout)
    try:
        return await run("items_list", detail=True), await run("skills_list")
    finally:
        await run("build_loadout_switch", name=current)


def _price_check(items: list[str], league: str | None, filters: dict) -> dict:
    name = _league(league)
    rates = _ninja.rates(name)
    results = _ninja.lookup(items, name, **filters)
    return {"league": name, "chaosPerDivine": round(rates["chaosPerDivine"], 2), "source": "poe.ninja", "results": results}


def _trade_search(league: str | None, item_text: str | None, query: dict, mods: list[ModRequest], tolerance: float, limit: int) -> dict:
    name = _league(league)
    if item_text:
        if mods or any(value is not None for value in query.values()):
            raise ValueError("item_text searches cannot be combined with base, name, mods, pseudo or other filters")
        return {"league": name, **_trade.search_item_text(name, item_text, tolerance, limit)}
    stats, unmatched = [], []
    for mod in mods:
        hit = _trade.match_line(mod.text)
        if hit is None:
            unmatched.append(mod.text)
            continue
        stat_id, value = hit
        low = mod.min if mod.min is not None else (value if value is not None and value > 0 else None)
        stats.append((stat_id, low, mod.max))
    if not (stats or query.get("pseudo") or query.get("base") or query.get("name")):
        raise ValueError(f"Nothing to search for; unmatched mod lines: {unmatched}" if unmatched else "Give item_text, or base, name, mods or pseudo")
    result = _trade.search(name, stats=stats, limit=limit, **{key: value for key, value in query.items() if value is not None})
    return {"league": name, **result, "unmatched": unmatched}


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
    """Live poe.ninja prices (chaos and divines, median of listings) for uniques, gems, Viscera and exchange currency,
    plus the Divine Orb rate; current challenge league by default. lowConfidence means fewer than 5 listings."""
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
    compare_items to rank listings by stat gain per chaos."""
    query = {"base": base, "name": name, "pseudo": pseudo, "item_level_min": item_level_min, "links_min": links_min}
    return to_text(await _threaded(_trade_search, league, item_text, query, mods or [], tolerance, limit))


@server.tool()
async def price_build(
    league: League = None,
    include_rares: Annotated[bool, Field(description="Also price rares from trade searches (2 requests each, rate limited)")] = False,
    rare_limit: Annotated[int, Field(ge=1, le=12)] = 6,
    loadout: Annotated[str | None, Field(description="Price this PoB loadout (switches to it and back)")] = None,
) -> str:
    """Estimated cost of the current build (or a loadout): uniques, gems and Viscera from poe.ninja, rares from trade
    listings when include_rares, with totals in chaos and divines, the league, pricedAt and the unpriced items."""
    items, skills = await _read_build(loadout)
    return to_text(await _threaded(_price_build, items, skills, league, include_rares, rare_limit))


def league_report(ninja: Ninja, pob: dict) -> dict:
    """What league prices default to, which leagues exist, and whether PoB's data matches the live league."""
    challenge = ninja.challenge_league()
    current = ninja.current_league()
    leagues = ninja.trade_leagues()
    report: dict = {
        "currentLeague": current,
        "challengeLeague": challenge,
        "override": os.environ.get(LEAGUE_ENV) or None,
        "tradeLeagues": leagues,
        "tradeUrl": f"https://www.pathofexile.com/trade/search/{quote(current)}",
        "pob": pob,
        "notes": [
            "Prices, trade searches and price_build use currentLeague unless a tool gets league=...",
            "Hardcore, Ruthless and Standard have separate economies; poe.ninja does not track Ruthless leagues.",
            "Solo Self-Found has no trade: plan gear from drops, crafting and vendor recipes (guide 'economy').",
            "Items and mechanics of a league (e.g. Viscera in Covens of Umbra) exist only in that league and"
            " Standard after it ends.",
        ],
        "warnings": [],
    }
    if challenge == "Standard":
        report["warnings"].append("No challenge league is running on the trade site; prices default to Standard.")
    elif not same_league(challenge, pob.get("league")):
        report["warnings"].append(
            f"The live challenge league is '{challenge}' but this Path of Building models patch {pob.get('patch')}"
            f" ({pob.get('league')}): new skills, items, tree changes and balance from the new patch are missing."
            " Update the PoB source (pob-mcp setup) and tell the user PoB's numbers may be out of date."
        )
    return report


@server.tool()
async def league_info() -> str:
    """The game league the MCP prices against (current challenge league from the trade site, or POB_MCP_LEAGUE),
    every trade league, the patch and league the bundled Path of Building models, and a warning when they differ.
    Call it at the start of a build session."""
    root = find_pob_root()
    pob = pob_game_version(root) if root else {"pobVersion": None, "patch": None, "league": None}
    return to_text(await _threaded(league_report, _ninja, pob))
