"""Cached poe.ninja economy client: unique, gem, Viscera and exchange prices plus the Divine Orb rate."""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

from . import net
from .prices_core import NINJA, TIMEOUT, TRADE, Request, TTLCache, as_number, fold_name, read_json

NINJA_MAX_BYTES = 32 * 1024 * 1024
OVERVIEW_WORKERS = 4
LOW_CONFIDENCE_LISTINGS = 5
UNIQUE_TYPES = (
    "UniqueWeapon",
    "UniqueArmour",
    "UniqueAccessory",
    "UniqueFlask",
    "UniqueJewel",
    "UniqueRelic",
    "UniqueTincture",
)
ITEM_TYPES = UNIQUE_TYPES + (
    "SkillGem",
    "Viscera",
    "ClusterJewel",
    "BaseType",
    "Beast",
    "Map",
    "Invitation",
    "UniqueMap",
    "BlightedMap",
)
EXCHANGE_TYPES = (
    "Currency", "Fragment", "Thread", "Essence", "Fossil", "Omen", "Oil", "Tattoo", "Runegraft", "DivinationCard",
    "Scarab", "DeliriumOrb",
)
SEARCH_ORDER = UNIQUE_TYPES + ("SkillGem", "Viscera", "ClusterJewel") + EXCHANGE_TYPES

_NON_CHALLENGE = re.compile(r"standard|hardcore|\bhc\b|ruthless|\bssf\b", re.I)
_RUTHLESS = re.compile(r"\bruthless\b", re.I)
PRIVATE_LEAGUE = re.compile(r"\(PL\d+\)\s*$", re.I)
LEAGUE_ENV = "POB_MCP_LEAGUE"
_DEFAULT_WORDS = ("", "current", "league", "challenge")
_HC_ALIASES = ("hc", "hardcore challenge", "hc challenge", "hardcore current")


class Ninja:
    """Cached poe.ninja economy client (overviews refreshed every ``ttl`` seconds)."""

    def __init__(self, request: Request = net.request, clock: Callable[[], float] = time.time, ttl: float = 1800.0):
        self._request = request
        self._cache = TTLCache(clock, ttl)

    def trade_leagues(self) -> list[str]:
        """PC league ids the official trade site accepts, in the site's order (challenge leagues first)."""

        def load() -> list[str]:
            body, _ = self._request(TRADE + "data/leagues", net.TRADE_HOSTS, path_prefix=net.TRADE_PREFIX, timeout=TIMEOUT)
            rows = read_json(body, "the trade API").get("result") or []
            leagues = [str(r["id"]) for r in rows if isinstance(r, dict) and r.get("id") and r.get("realm") == "pc"]
            if not leagues:
                raise net.NetError("The trade API listed no PC leagues")
            return leagues

        try:
            return list(self._cache.get(("leagues",), load))
        except net.NetError:
            known = self._cache.stale(("leagues",))
            if known:
                return list(known)
            raise

    def challenge_league(self) -> str:
        """The current softcore trade challenge league, or ``Standard`` when none is running."""
        return next((name for name in self.trade_leagues() if not _NON_CHALLENGE.search(name)), "Standard")

    def current_league(self) -> str:
        """The default league for prices: ``POB_MCP_LEAGUE`` when set (validated), else the challenge league."""
        override = os.environ.get(LEAGUE_ENV, "").strip()
        return self.resolve_league(override, use_default=False) if override else self.challenge_league()

    def resolve_league(self, league: str | None, use_default: bool = True) -> str:
        """Map a user's league wording to a trade league id, or raise ValueError listing the valid ids.

        Accepts the exact id in any case (``Hardcore`` is the permanent hardcore league), ``current``, ``hc`` (the
        hardcore challenge league, or permanent ``Hardcore`` when none is running) and a longer or shorter form of
        an id (``Covens of Umbra`` -> ``Covens``).
        """
        text = (league or "").strip()
        if use_default and text.lower() in _DEFAULT_WORDS:
            return self.current_league()
        leagues = self.trade_leagues()
        lowered = {name.lower(): name for name in leagues}
        key = text.lower()
        if key in lowered:
            return lowered[key]
        if re.search(r"\bssf\b|solo self.found", key):
            raise ValueError(
                "Solo Self-Found leagues have no trade site or prices; price against the matching trade league "
                f"(e.g. '{self.challenge_league()}') only as a guide, or use the economy guide's bands. "
                f"Trade leagues: {', '.join(leagues)}"
            )
        if key in _HC_ALIASES:
            for hardcore in (f"hardcore {self.challenge_league().lower()}", "hardcore"):
                if hardcore in lowered:
                    return lowered[hardcore]
        for name in leagues:
            low = name.lower()
            if key.startswith(low + " ") or low.startswith(key + " "):
                return name
        raise ValueError(f"Unknown league '{text}'. Trade leagues right now: {', '.join(leagues)}")

    def resolve_league_or_unverified(self, league: str | None) -> tuple[str, str | None]:
        """``resolve_league``, but when the trade site is unreachable an explicit league (the argument, else
        ``POB_MCP_LEAGUE``) is used as given; returns ``(league, warning)``, warning None when verified. A private
        league id (``Name (PL12345)``) is used as given with a warning: poe.ninja does not track private leagues."""
        given = (league or "").strip()
        if PRIVATE_LEAGUE.search(given):
            return given, (f"'{given}' is a private league: the trade site searches it, but poe.ninja has no prices for"
                           " it, so listings in other currencies are not converted to chaos.")
        try:
            return self.resolve_league(league), None
        except net.NetError as exc:
            given = (league or "").strip()
            if given.lower() in _DEFAULT_WORDS:
                given = os.environ.get(LEAGUE_ENV, "").strip()
            if not given or given.lower() in _HC_ALIASES or re.search(r"\bssf\b|solo self.found", given.lower()):
                raise
            return given, f"Could not verify league '{given}' on the trade site ({exc}); using it exactly as given."

    def overview(self, league: str, kind: str, type: str) -> dict:
        """Raw poe.ninja overview for ``kind`` ``item`` (stash) or ``exchange`` and a ninja ``type``.

        A failed refresh serves the last overview fetched, however old; Ruthless leagues raise ValueError.
        """
        if kind not in ("item", "exchange"):
            raise ValueError("kind must be 'item' or 'exchange'")
        if _RUTHLESS.search(league):
            raise ValueError(f"poe.ninja does not track Ruthless leagues ('{league}'); price items with trade_search")
        path = "stash/current/item/overview" if kind == "item" else "exchange/current/overview"
        url = NINJA + path + "?" + urlencode({"league": league, "type": type})

        def load() -> dict:
            body, _ = self._request(
                url, net.NINJA_HOSTS, path_prefix=net.NINJA_PREFIX, timeout=TIMEOUT, max_bytes=NINJA_MAX_BYTES
            )
            return read_json(body, "poe.ninja")

        try:
            return self._cache.get((league, kind, type), load)
        except net.NetError:
            stale = self._cache.stale((league, kind, type))
            if stale is None:
                raise
            return stale

    def rates(self, league: str) -> dict:
        """``{"chaosPerDivine", "chaos": {trade id or lowercase name: chaos value}}`` from the Currency exchange."""
        data = self.overview(league, "exchange", "Currency")
        chaos: dict[str, float] = {"chaos": 1.0, "chaos orb": 1.0}
        for row in _exchange_rows(data, "Currency"):
            chaos[row["id"]] = row["chaos"]
            chaos[row["name"].lower()] = row["chaos"]
        per_divine = chaos.get("divine")
        if not per_divine:
            divines_per_chaos = as_number(((data.get("core") or {}).get("rates") or {}).get("divine"))
            per_divine = 1.0 / divines_per_chaos if divines_per_chaos else None
        if not per_divine:
            raise net.NetError(f"poe.ninja has no Divine Orb price for league '{league}'")
        return {"chaosPerDivine": per_divine, "chaos": chaos}

    def lookup(
        self,
        names: Iterable[str] | str,
        league: str,
        item_type: str | None = None,
        gem_level: int | None = None,
        gem_quality: int | None = None,
        corrupted: bool | None = None,
        links: int | None = None,
        limit: int | None = 8,
        failures: list[str] | None = None,
    ) -> dict[str, list[dict]]:
        """Price lines per name: exact case-insensitive name matches (or ``<name> Support``) from the first type that
        has one, else substrings. Curly apostrophes match straight ones. ``limit=None`` returns every matching row.

        A poe.ninja type that cannot be fetched counts as empty and is described in ``failures`` when given.
        """
        wanted = [names] if isinstance(names, str) else list(names)
        types = self._types(item_type)
        per_divine = self.rates(league)["chaosPerDivine"]
        filters = {"gem_level": gem_level, "gem_quality": gem_quality, "corrupted": corrupted, "links": links}
        exact: dict[str, list[dict]] = {}
        partial: dict[str, list[dict]] = {name: [] for name in wanted}
        for start in range(0, len(types), OVERVIEW_WORKERS):
            if all(name in exact for name in wanted):
                break
            batch = types[start : start + OVERVIEW_WORKERS]
            for type_name, rows in zip(batch, self._rows(league, batch, per_divine, failures)):
                for name in wanted:
                    if name in exact:
                        continue
                    query = _key(name)
                    hits = [row for row in rows if _key(row["name"]) == query]
                    hits = hits or [row for row in rows if _key(row["name"]) == query + " support"]
                    if hits:
                        exact[name] = [_public(row) for row in hits if _passes(row, filters)]
                    else:
                        partial[name] += [_public(row) for row in rows if query in _key(row["name"]) and _passes(row, filters)]
        cap = None if limit is None else max(0, limit)
        return {name: (exact[name] if name in exact else partial[name])[:cap] for name in wanted}

    def _types(self, item_type: str | None) -> tuple[str, ...]:
        if item_type is None:
            return SEARCH_ORDER
        known = {name.lower(): name for name in ITEM_TYPES + EXCHANGE_TYPES}
        if item_type.lower() not in known:
            raise ValueError(f"Unknown item_type '{item_type}'; use one of: {', '.join(known.values())}")
        return (known[item_type.lower()],)

    def _rows(self, league: str, batch: tuple[str, ...], per_divine: float, failures: list[str] | None) -> list[list[dict]]:
        def load(type_name: str) -> list[dict]:
            try:
                if type_name in EXCHANGE_TYPES:
                    rows = _exchange_rows(self.overview(league, "exchange", type_name), type_name)
                    return [{**row, "divine": row["chaos"] / per_divine} for row in rows]
                return _item_rows(self.overview(league, "item", type_name), type_name, per_divine)
            except net.NetError as exc:
                if failures is not None:
                    failures.append(f"poe.ninja {type_name} prices are unavailable ({exc})")
                return []

        if len(batch) == 1:
            return [load(batch[0])]
        with ThreadPoolExecutor(max_workers=min(OVERVIEW_WORKERS, len(batch))) as pool:
            return list(pool.map(load, batch))


def _item_rows(data: dict, type_name: str, per_divine: float) -> list[dict]:
    rows = []
    for line in data.get("lines") or []:
        chaos = as_number(line.get("chaosValue")) if isinstance(line, dict) else None
        if chaos is None or not line.get("name"):
            continue
        count = line.get("listingCount")
        rows.append(
            {
                "name": str(line["name"]),
                "type": type_name,
                "baseType": line.get("baseType"),
                "variant": line.get("variant"),
                "links": line.get("links"),
                "gemLevel": line.get("gemLevel"),
                "gemQuality": line.get("gemQuality"),
                "corrupted": line.get("corrupted"),
                "levelRequired": line.get("levelRequired"),
                "chaos": chaos,
                "divine": as_number(line.get("divineValue")) or chaos / per_divine,
                "listingCount": count,
                "lowConfidence": count < LOW_CONFIDENCE_LISTINGS if isinstance(count, int) else None,
            }
        )
    return rows


def _exchange_rows(data: dict, type_name: str) -> list[dict]:
    core = data.get("core") or {}
    factor = 1.0 if core.get("primary", "chaos") == "chaos" else as_number((core.get("rates") or {}).get("chaos"))
    names = {
        item.get("id"): item.get("name")
        for item in [*(core.get("items") or []), *(data.get("items") or [])]
        if isinstance(item, dict)
    }
    rows = []
    for line in data.get("lines") or []:
        value = as_number(line.get("primaryValue")) if isinstance(line, dict) else None
        name = names.get(line.get("id")) if isinstance(line, dict) else None
        if value is None or not factor or not name:
            continue
        rows.append({"id": str(line["id"]), "name": str(name), "type": type_name, "chaos": value * factor})
    return rows


def _key(name: str) -> str:
    return fold_name(name).strip().lower()


def _passes(row: dict, filters: dict) -> bool:
    gem = row.get("type") == "SkillGem"
    if gem and filters["gem_level"] is not None and row.get("gemLevel") != filters["gem_level"]:
        return False
    if gem and filters["gem_quality"] is not None and (row.get("gemQuality") or 0) != filters["gem_quality"]:
        return False
    if filters["corrupted"] is not None and bool(row.get("corrupted")) != filters["corrupted"]:
        return False
    return filters["links"] is None or (row.get("links") or 0) == filters["links"]


def _public(row: dict) -> dict:
    out = {key: value for key, value in row.items() if value is not None and key != "id"}
    out["chaos"] = round(out["chaos"], 2)
    out["divine"] = round(out["divine"], 3)
    return out
