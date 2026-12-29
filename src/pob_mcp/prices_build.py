"""Build cost estimate behind price_build. No MCP imports: clients are passed in."""

from __future__ import annotations

import re
import statistics
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from .prices import Ninja, Trade
from .prices_core import fold_name
from .prices_league import LEAGUE_NOTES, league_report
from .prices_ledger import (
    Ledger,
    _closest_gem,
    _exact,
    _links,
    _mod_line,
    _rarity,
    _title,
    _unique_rows,
    item_paste,
    rare_text,
    seq,
    tagged_lines,
)

__all__ = [
    "LEAGUE_NOTES", "Ledger", "amulet_anoints", "anoint_recipe", "league_report", "override_names", "price_build",
    "price_rares", "rare_text", "seq", "with_warnings",
]

RARE_TOLERANCE = 0.15
RARE_SAMPLE = 5
RARE_FETCH = 10
RELAX_MIN_FILTERS = 3
UNIQUE_RARITIES = ("UNIQUE", "RELIC")
TRADE_PRICED_UNIQUES = frozenset({
    "watcher's eye", "forbidden flame", "forbidden flesh", "megalomaniac", "voices", "impossible escape",
    "thread of hope", "glorious vanity", "lethal pride", "brutal restraint", "militant faith", "elegant hubris",
    "heroic tragedy",
})
FOULBORN = "foulborn "
CHEAPEST_ROLL = "cheapest roll"
TREE = "Passive tree"

_ANOINT = re.compile(r"^Allocates (.+)$")
_SWAP = re.compile(r"\bswap\b", re.I)
_GRAFT = re.compile(r"^graft\b", re.I)
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")


def priced_at() -> str:
    """The current UTC time as an ISO 8601 string, for ``pricedAt``."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def with_warnings(result: dict, league_warning: str | None, *more: str | None) -> dict:
    """Add ``leagueUnverified`` and a top-level ``warning`` to a tool result when there is anything to say."""
    notes = [note for note in (league_warning, *more) if note]
    if league_warning:
        result["leagueUnverified"] = True
    if notes:
        result["warning"] = " ".join(notes)
    return result


def plain_name(title: str) -> tuple[str, bool]:
    """A unique's poe.ninja name without the ``Foulborn`` prefix, and whether it had one."""
    folded = fold_name(title).strip()
    if folded.lower().startswith(FOULBORN):
        return folded[len(FOULBORN) :].strip(), True
    return folded, False


def _trade_priced(item: dict) -> bool:
    name, mutated = plain_name(_title(item))
    return mutated or name.lower() in TRADE_PRICED_UNIQUES


def _side_slot(entry: dict) -> bool:
    slot = str(entry.get("slot") or "").rsplit(": ", 1)[-1]
    hidden = entry.get("shown") is False or entry.get("active") is False or bool(entry.get("hidden"))
    return bool(_SWAP.search(slot)) or (bool(_GRAFT.match(slot)) and hidden)


def amulet_anoints(items: dict) -> list[tuple[str, str]]:
    """``(slot, notable)`` for every ``Allocates <notable>`` enchant on an equipped amulet."""
    found = []
    for entry in seq(items.get("equipped")):
        item = entry.get("item") if isinstance(entry, dict) else None
        if not isinstance(item, dict) or str(item.get("type") or "").lower() != "amulet":
            continue
        for line in seq(item.get("enchants")):
            text = re.sub(r"^(\{[^{}]*\})+", "", _mod_line(line) or "")
            if match := _ANOINT.match(text):
                found.append((str(entry.get("slot")), match.group(1).strip()))
    return found


def anoint_recipe(search: Any, notable: str) -> list[str]:
    """Oil names (``Golden Oil``) of ``notable`` from a data_search_anoints result, or [] when it is not there."""
    for row in seq(search.get("anoints") if isinstance(search, dict) else None):
        if isinstance(row, dict) and str(row.get("name") or "").lower() == notable.lower():
            return [_CAMEL.sub(" ", str(oil)) for oil in seq(row.get("oils"))]
    return []


def override_names(tree: Any) -> list[str]:
    """Tattoo and Runegraft names from tree_allocated's ``overrides`` (a list, or a map of node -> override)."""
    raw = tree.get("overrides") if isinstance(tree, dict) else None
    entries = list(raw.values()) if isinstance(raw, dict) else seq(raw)
    names = []
    for entry in entries:
        name = entry if isinstance(entry, str) else next(
            (entry.get(key) for key in ("name", "override", "tattoo") if isinstance(entry, dict) and entry.get(key)), None)
        count = entry.get("count") if isinstance(entry, dict) and isinstance(entry.get("count"), int) else 1
        names += [str(name)] * max(1, count) if name else []
    return names


def _guard(ledger: Ledger, kind: str, price: Callable[..., None], *args: Any) -> None:
    try:
        price(*args)
    except Exception as exc:  # noqa: BLE001 - one failed section must not fail the whole estimate
        ledger.fail(kind, f"{kind} prices are unavailable: {exc}")


def _lookup(ledger: Ledger, kind: str, ninja: Ninja, names: list[str], league: str, **options: Any) -> dict:
    failures: list[str] = []
    found = ninja.lookup(names, league, limit=None, failures=failures, **options) if names else {}
    for message in dict.fromkeys(failures):
        ledger.fail(kind, message)
    return found


def price_uniques(ledger: Ledger, ninja: Ninja, league: str, uniques: list[tuple[str, dict]]) -> None:
    found = _lookup(ledger, "unique", ninja, sorted({plain_name(_title(item))[0] for _, item in uniques}), league)
    for slot, item in uniques:
        title = _title(item)
        name, mutated = plain_name(title)
        basis = CHEAPEST_ROLL if name.lower() in TRADE_PRICED_UNIQUES else "non-Foulborn version" if mutated else None
        tags = {"mutated": mutated or None, "priceBasis": basis}
        rows, certain = _unique_rows(_exact(found.get(name) or [], name), item, _links(item.get("sockets")))
        if not rows:
            ledger.skip(slot, title, "not listed on poe.ninja", kind="unique")
            continue
        if not certain:
            ledger.ambiguous(slot, title, rows, **tags)
            continue
        row = min(rows, key=lambda candidate: candidate["chaos"])
        ledger.add("unique", slot, title, row["chaos"], source="poe.ninja", links=row.get("links"),
                   variant=row.get("variant"), lowConfidence=row.get("lowConfidence") or None, **tags)


def price_viscera(ledger: Ledger, ninja: Ninja, league: str, viscera: list[tuple[str, dict]]) -> None:
    names = sorted({name for _, item in viscera for name in (_title(item), str(item.get("base") or "")) if name})
    found = _lookup(ledger, "viscera", ninja, names, league, item_type="Viscera")
    for slot, item in viscera:
        title, base = _title(item), str(item.get("base") or "")
        rows = _exact(found.get(title) or [], title) or _exact(found.get(base) or [], base)
        if not rows:
            ledger.skip(slot, title, "not listed on poe.ninja", kind="viscera")
            continue
        ledger.add("viscera", slot, title, min(row["chaos"] for row in rows), source="poe.ninja")


def _build_gems(skills: dict) -> list[tuple[str, dict]]:
    gems = []
    for group in seq(skills.get("groups")):
        if not isinstance(group, dict) or group.get("source") or group.get("enabled") is False:
            continue
        label = group.get("label") or group.get("displayLabel") or f"group {group.get('index')}"
        gems += [(str(label), gem) for gem in seq(group.get("gems")) if isinstance(gem, dict) and gem.get("enabled") is not False]
    return gems


def _gem_names(gem: dict) -> tuple[str, ...]:
    name = str(gem.get("name") or "")
    return (f"{name} Support", name) if gem.get("support") and not name.endswith(" Support") else (name,)


def price_gems(ledger: Ledger, ninja: Ninja, league: str, skills: dict) -> None:
    gems = _build_gems(skills)
    found = _lookup(ledger, "gem", ninja, sorted({name for _, gem in gems for name in _gem_names(gem)}), league,
                    item_type="SkillGem")
    for label, gem in gems:
        level, quality = int(gem.get("level") or 1), int(gem.get("quality") or 0)
        count = gem.get("count") if isinstance(gem.get("count"), int) and gem["count"] > 1 else 1
        rows = next((hits for name in _gem_names(gem) if (hits := _exact(found.get(name) or [], name))), [])
        row = _closest_gem(rows, level, quality)
        if row is None:
            ledger.skip(label, str(gem.get("name")), "not listed on poe.ninja", kind="gem")
            continue
        exact = row.get("gemLevel") == level and (row.get("gemQuality") or 0) == quality
        ledger.add("gem", label, row["name"], row["chaos"] * count, source="poe.ninja", level=level, quality=quality,
                   count=count if count > 1 else None, approximate=None if exact else True,
                   matchedVariant=None if exact else row.get("variant") or f"{row.get('gemLevel')}/{row.get('gemQuality') or 0}")


def price_anoints(ledger: Ledger, ninja: Ninja, league: str, anoints: list[tuple[str, str, list[str]]]) -> None:
    found = _lookup(ledger, "anoint", ninja, sorted({oil for _, _, oils in anoints for oil in oils}), league, item_type="Oil")
    for slot, notable, oils in anoints:
        name = f"Allocates {notable}"
        rows = [_exact(found.get(oil) or [], oil) for oil in oils]
        missing = [oil for oil, hits in zip(oils, rows) if not hits]
        if not oils or missing:
            reason = f"oils not listed on poe.ninja: {', '.join(missing)}" if missing else "no oil recipe found for this notable"
            ledger.skip(slot, name, reason, kind="anoint")
            continue
        chaos = sum(min(row["chaos"] for row in hits) for hits in rows)
        ledger.add("anoint", slot, name, chaos, source="poe.ninja", oils=oils)


def price_tattoos(ledger: Ledger, ninja: Ninja, league: str, names: list[str]) -> None:
    counts = Counter(names)
    tattoos = _lookup(ledger, "tattoo", ninja, sorted(counts), league, item_type="Tattoo")
    rest = sorted(name for name in counts if not _exact(tattoos.get(name) or [], name))
    grafts = _lookup(ledger, "tattoo", ninja, rest, league, item_type="Runegraft")
    for name, count in sorted(counts.items()):
        rows = _exact(tattoos.get(name) or [], name) or _exact(grafts.get(name) or [], name)
        if not rows:
            ledger.skip(TREE, name, "not listed on poe.ninja", kind="tattoo")
            continue
        kind = "runegraft" if rows[0].get("type") == "Runegraft" else "tattoo"
        ledger.add(kind, TREE, name, min(row["chaos"] for row in rows) * count, source="poe.ninja",
                   count=count if count > 1 else None)


def _trade_result(trade: Trade, league: str, item: dict, relax: bool) -> tuple[dict, bool]:
    text = item_paste(item)
    options = {"drop_crafted": True} if tagged_lines(item, "crafted", "enchant") else {}
    result = trade.search_item_text(league, text, RARE_TOLERANCE, RARE_FETCH, **options)
    required = [match for match in seq(result.get("matched")) if not match.get("optional")]
    if not relax or seq(result.get("listings")) or len(required) < RELAX_MIN_FILTERS:
        return result, False
    count = len(required) - 1
    return trade.search_item_text(league, text, RARE_TOLERANCE, RARE_FETCH, count_min=count, **options), True


def price_rares(ledger: Ledger, trade: Trade, league: str, rares: list[tuple[str, dict]], include: bool, limit: int) -> None:
    """Price rares (and roll-sensitive or Foulborn uniques) from trade listings, at most ``limit`` searches.

    Crafted and enchant lines of a rare are sent disabled and listed in ``excluded``; a rare search with no
    listings is retried once needing all but one of its mods (``relaxed``).
    """
    searched = 0
    for slot, item in rares:
        title = _title(item)
        kind = "unique" if _rarity(item) in UNIQUE_RARITIES else "rare"
        if not include:
            ledger.skip(slot, title, "rare: pass include_rares=true to price it from trade listings", kind=kind)
            continue
        if searched >= limit:
            ledger.skip(slot, title, f"{kind}: rare_limit reached", kind=kind)
            continue
        searched += 1
        try:
            result, relaxed = _trade_result(trade, league, item, kind == "rare")
        except Exception as exc:  # noqa: BLE001 - one bad rare must not fail the whole estimate
            ledger.skip(slot, title, f"trade search failed: {exc}", kind=kind)
            continue
        prices = sorted(entry["chaos"] for entry in seq(result.get("listings")) if entry.get("chaos") is not None)[:RARE_SAMPLE]
        if not prices:
            ledger.skip(slot, title, "no trade listings priced in a currency poe.ninja knows", url=result.get("url"), kind=kind)
            continue
        ledger.add(kind, slot, title, statistics.median(prices), source="trade (median of the cheapest listings)",
                   listings=len(prices), url=result.get("url"), unmatched=result.get("unmatched"),
                   excluded=result.get("excluded"), relaxed=relaxed or None,
                   mutated=plain_name(title)[1] or None)


def price_build(ninja: Ninja, trade: Trade, items: dict, skills: dict, league: str | None, include_rares: bool,
                rare_limit: int, *, anoint_recipes: dict[str, list[str]] | None = None,
                overrides: list[str] | None = None, notes: list[str] | None = None,
                failures: dict[str, list[str]] | None = None) -> dict:
    """Price the equipped items, gems, anoints and tattoos of an items_list(detail=True) / skills_list pair.

    Weapon-swap and hidden Graft slots are priced under ``excludedSlots``, outside the total. Anoints are priced
    only when ``anoint_recipes`` (notable -> oil names) is given; ``overrides`` lists the tree's tattoos.
    """
    name, warning = ninja.resolve_league_or_unverified(league)
    per_divine = float(ninja.rates(name)["chaosPerDivine"])
    entries = [entry for entry in seq(items.get("equipped")) if isinstance(entry, dict) and isinstance(entry.get("item"), dict)]
    ledger = Ledger(per_divine, {str(entry.get("slot")) for entry in entries if _side_slot(entry)})
    for kind, messages in (failures or {}).items():
        for message in messages:
            ledger.fail(kind, message)
    equipped = [(str(entry.get("slot")), entry["item"]) for entry in entries]
    viscera = [(slot, item) for slot, item in equipped if item.get("type") == "Viscera"]
    rest = [(slot, item) for slot, item in equipped if item.get("type") != "Viscera"]
    uniques = [(slot, item) for slot, item in rest if _rarity(item) in UNIQUE_RARITIES]
    traded = [(slot, item) for slot, item in uniques if include_rares and _trade_priced(item)]
    _guard(ledger, "unique", price_uniques, ledger, ninja, name, [pair for pair in uniques if pair not in traded])
    _guard(ledger, "viscera", price_viscera, ledger, ninja, name, viscera)
    _guard(ledger, "gem", price_gems, ledger, ninja, name, skills)
    if anoint_recipes is not None:
        anoints = [(slot, notable, anoint_recipes.get(notable) or []) for slot, notable in amulet_anoints(items)]
        _guard(ledger, "anoint", price_anoints, ledger, ninja, name, anoints)
    if overrides:
        _guard(ledger, "tattoo", price_tattoos, ledger, ninja, name, overrides)
    rares = traded + [(slot, item) for slot, item in rest if _rarity(item) == "RARE"]
    price_rares(ledger, trade, name, rares, include_rares, rare_limit)
    for slot, item in rest:
        if _rarity(item) not in UNIQUE_RARITIES + ("RARE",):
            rarity = _rarity(item).lower() or "unknown"
            ledger.skip(slot, _title(item), f"{rarity} item: price it with trade_search if it matters", kind=rarity)
    result = {"league": name, "pricedAt": priced_at(), "chaosPerDivine": round(per_divine, 2), **ledger.summary()}
    return with_warnings(result, warning, *ledger.failures, *(notes or []))
