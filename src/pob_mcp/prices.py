"""Live prices: poe.ninja economy overviews and the official trade site (anonymous), with rate limiting.

This module holds the trade client and re-exports the rest of the price API. No MCP imports.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections.abc import Callable, Iterable
from typing import Any
from urllib.parse import quote

from . import net
from .prices_core import PSEUDO, TIMEOUT, TRADE, RateLimiter, Request, TTLCache, fold_name, pseudo_id, read_json, to_chaos
from .prices_items import LocalScope, item_text, listing_summary, local_base, local_scope, parse_item_text
from .prices_ninja import EXCHANGE_TYPES, ITEM_TYPES, SEARCH_ORDER, UNIQUE_TYPES, Ninja

__all__ = [
    "EXCHANGE_TYPES",
    "ITEM_TYPES",
    "PSEUDO",
    "SEARCH_ORDER",
    "UNIQUE_TYPES",
    "Ninja",
    "RateLimiter",
    "Trade",
    "item_text",
    "local_base",
    "local_scope",
    "parse_item_text",
    "pseudo_id",
    "to_chaos",
]

TRADE_SITE = "https://www.pathofexile.com/trade/search/"
STATS_MAX_BYTES = 16 * 1024 * 1024
FETCH_BATCH = 10
DEFAULT_PENALTY = 10.0
STAT_CATEGORIES = ("explicit", "implicit", "crafted", "enchant", "fractured", "pseudo")
RARITIES = ("normal", "magic", "rare", "unique", "nonunique")

_HASH = re.compile(r"[0-9a-f]{16,128}")
_QUERY_ID = re.compile(r"[A-Za-z0-9_-]{1,4096}")
_STAT_ID = re.compile(r"[a-z_]+\.[\w.|]+")
_TAG = re.compile(r"^\{([^{}]*)\}")
_SUFFIX = re.compile(r"\s*\((crafted|implicit|enchant|fractured)\)$", re.I)
_NUMBER = re.compile(r"([+-]?)(\d+(?:\.\d+)?)")
_SWAPS = (("reduced", "increased"), ("increased", "reduced"), ("less", "more"), ("more", "less"))
_ARMOUR_LOCAL = re.compile(r"\b(armour|evasion|energy shield|ward|chance to block)\b", re.I)


def _stat_filter(stat_id: str, low: float | None, high: float | None) -> dict:
    if not isinstance(stat_id, str) or not _STAT_ID.fullmatch(stat_id):
        raise ValueError(f"Invalid trade stat id '{stat_id}'")
    value = {key: bound for key, bound in (("min", low), ("max", high)) if bound is not None}
    return {"id": stat_id, "value": value} if value else {"id": stat_id}


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _split_category(line: str, default: str) -> tuple[str, str]:
    category, text = default, line.strip()
    while match := _TAG.match(text):
        tag = match.group(1).split(":", 1)[0].lower()
        if tag in ("crafted", "enchant", "fractured", "implicit"):
            category = tag
        text = text[match.end() :]
    if match := _SUFFIX.search(text):
        category = match.group(1).lower()
        text = text[: match.start()]
    return category, text.strip()


def _template(text: str) -> tuple[str, float | None]:
    values: list[float] = []

    def replace(match: re.Match) -> str:
        values.append(float(match.group(2)) * (-1 if match.group(1) == "-" else 1))
        return "+#" if match.group(1) else "#"

    template = _NUMBER.sub(replace, text)
    if len(values) >= 2 and _norm(template).startswith("adds # to #"):
        return template, (values[0] + values[1]) / 2
    return template, values[0] if values else None


def _prefers_local(key: str, local: bool | LocalScope | None) -> bool:
    if local == "armour":
        return _ARMOUR_LOCAL.search(key) is not None
    return local is True or local == "weapon"


def _round_down(value: float, tolerance: float) -> float | int:
    # WHY: the epsilon stops binary rounding (26 * 0.85 = 22.0999...) from dropping a step when rounding down.
    scaled = value * (1 - tolerance) + 1e-9
    return int(math.floor(scaled)) if float(value).is_integer() else math.floor(scaled * 10) / 10


class Trade:
    """Anonymous official trade API client: stat matching, search + fetch, prices converted with poe.ninja rates."""

    def __init__(
        self,
        request: Request = net.request,
        limiter: RateLimiter | None = None,
        ninja: Ninja | None = None,
        max_wait: float = 10.0,
        clock: Callable[[], float] = time.time,
        ttl: float = 24 * 3600.0,
    ):
        self._request = request
        self.limiter = limiter or RateLimiter()
        self.ninja = ninja or Ninja(request=request)
        self.max_wait = max_wait
        self._cache = TTLCache(clock, ttl)

    def stats_index(self) -> dict[str, dict[str, str]]:
        """Normalised stat text -> trade stat id, per category (explicit, implicit, crafted, enchant, fractured, pseudo)."""

        def load() -> dict[str, dict[str, str]]:
            body, _ = self._request(
                TRADE + "data/stats", net.TRADE_HOSTS, path_prefix=net.TRADE_PREFIX, timeout=TIMEOUT, max_bytes=STATS_MAX_BYTES
            )
            index: dict[str, dict[str, str]] = {category: {} for category in STAT_CATEGORIES}
            for group in read_json(body, "the trade API").get("result") or []:
                entries = group.get("entries") if isinstance(group, dict) else None
                for entry in [entry for entry in entries or [] if isinstance(entry, dict)]:
                    stat_id, text = str(entry.get("id") or ""), entry.get("text")
                    category = stat_id.split(".", 1)[0]
                    if category in index and isinstance(text, str):
                        index[category].setdefault(_norm(text), stat_id)
            return index

        return self._cache.get(("stats",), load)

    def match_line(
        self, line: str, *, local: bool | LocalScope | None = False, category: str = "explicit"
    ) -> tuple[str, float | None] | None:
        """Trade stat id and value for a mod line, or None.

        PoB tags (``{crafted}``, ``{enchant}``, ``{fractured}``, ``{range:..}``, ...) and in-game suffixes pick the
        category; the line's category is tried before explicit. ``local`` True or ``"weapon"`` prefers ``(Local)`` stats;
        ``"armour"`` prefers them only for armour, evasion, energy shield, ward and block lines, so accuracy, attack
        speed or leech on gloves and helmets match the global stat. "reduced"/"less" fall back to the "increased"/"more" stat with a negated value.
        """
        category, text = _split_category(line, category)
        template, value = _template(text)
        index = self.stats_index()
        key = _norm(template)
        candidates = [(key, value)]
        for word, other in _SWAPS:
            if re.search(rf"\b{word}\b", key):
                candidates.append((re.sub(rf"\b{word}\b", other, key, count=1), -value if value is not None else None))
        categories = [category] + ([] if category == "explicit" else ["explicit"])
        for candidate, candidate_value in candidates:
            prefer = _prefers_local(candidate, local)
            for name in categories:
                table = index.get(name) or {}
                for option in (candidate + " (local)", candidate) if prefer else (candidate, candidate + " (local)"):
                    if option in table:
                        return table[option], candidate_value
        return None

    def search(
        self,
        league: str,
        *,
        name: str | None = None,
        base: str | None = None,
        stats: Iterable[tuple[str, float | None, float | None]] = (),
        pseudo: dict[str, float] | None = None,
        item_level_min: int | None = None,
        links_min: int | None = None,
        rarity: str | None = None,
        online: bool = True,
        limit: int = 10,
    ) -> dict:
        """Cheapest listings first: one search POST, then one fetch of up to ``min(limit, 10)`` results."""
        filters = [_stat_filter(stat_id, low, high) for stat_id, low, high in stats]
        filters += [_stat_filter(pseudo_id(key), low, None) for key, low in (pseudo or {}).items()]
        query: dict[str, Any] = {"status": {"option": "online" if online else "any"}}
        if name:
            query["name"] = fold_name(name).strip()
        if base:
            query["type"] = fold_name(base).strip()
        if filters:
            query["stats"] = [{"type": "and", "filters": filters}]
        groups: dict[str, Any] = {}
        if rarity:
            if rarity.lower() not in RARITIES:
                raise ValueError(f"rarity must be one of: {', '.join(RARITIES)}")
            groups["type_filters"] = {"filters": {"rarity": {"option": rarity.lower()}}}
        if item_level_min is not None:
            groups["misc_filters"] = {"filters": {"ilvl": {"min": item_level_min}}}
        if links_min is not None:
            groups["socket_filters"] = {"filters": {"links": {"min": links_min}}}
        if groups:
            query["filters"] = groups
        body = json.dumps({"query": query, "sort": {"price": "asc"}}).encode()
        found = self._call("search", TRADE + "search/" + quote(league, safe=""), body)
        query_id = str(found.get("id") or "")
        hashes = [h for h in found.get("result") or [] if isinstance(h, str) and _HASH.fullmatch(h)]
        hashes = hashes[: max(0, min(limit, FETCH_BATCH))]
        rates = self._rates(league)
        listings = []
        if hashes and not _QUERY_ID.fullmatch(query_id):
            raise net.NetError("The trade API returned an unexpected query id")
        if hashes:
            fetched = self._call("fetch", TRADE + "fetch/" + ",".join(hashes) + "?query=" + query_id)
            listings = [listing_summary(entry, rates) for entry in fetched.get("result") or [] if isinstance(entry, dict)]
        return {
            "total": found.get("total", 0),
            "queryId": query_id,
            "url": TRADE_SITE + quote(league, safe="") + "/" + query_id,
            "chaosPerDivine": (rates or {}).get("chaosPerDivine"),
            "listings": listings,
        }

    def search_item_text(self, league: str, text: str, tolerance: float = 0.1, limit: int = 10) -> dict:
        """Search for items like PoB/in-game ``text``: each matched mod needs at least ``value * (1 - tolerance)``."""
        parsed = parse_item_text(text)
        stats, matched, unmatched, seen = [], [], [], set()
        for category, line in parsed["mods"]:
            hit = self.match_line(line, local=parsed["localScope"], category=category)
            if not hit:
                unmatched.append(line)
                continue
            stat_id, value = hit
            if stat_id in seen:
                continue
            seen.add(stat_id)
            low = _round_down(value, tolerance) if value is not None and value > 0 else None
            stats.append((stat_id, low, None))
            matched.append({"line": line, "id": stat_id, "min": low})
        unique = parsed["rarity"] in ("UNIQUE", "RELIC")
        result = self.search(
            league,
            name=parsed["name"] if unique else None,
            base=parsed["base"],
            stats=stats,
            rarity=None if unique or not parsed["rarity"] else "nonunique",
            limit=limit,
        )
        result["matched"] = matched
        result["unmatched"] = unmatched
        return result

    def _rates(self, league: str) -> dict | None:
        try:
            return self.ninja.rates(league)
        except net.NetError:
            return None

    def _call(self, policy: str, url: str, data: bytes | None = None) -> dict:
        retried = False
        while True:
            self.limiter.acquire(policy, self.max_wait)
            try:
                body, headers = self._request(
                    url,
                    net.TRADE_HOSTS,
                    data=data,
                    content_type="application/json" if data is not None else None,
                    path_prefix=net.POST_PREFIX if data is not None else net.TRADE_PREFIX,
                    timeout=TIMEOUT,
                )
            except net.RateLimited as exc:
                self._update_limits(policy, exc.headers)
                self.limiter.penalize(policy, exc.retry_after or DEFAULT_PENALTY)
                if retried:
                    raise
                retried = True
                continue
            self._update_limits(policy, headers)
            return read_json(body, "the trade API")

    def _update_limits(self, policy: str, headers: dict[str, str]) -> None:
        lower = {str(key).lower(): value for key, value in (headers or {}).items()}
        names = [name.strip().lower() for name in (lower.get("x-rate-limit-rules") or "").split(",") if name.strip()]
        if names:
            rules = ",".join(lower.get(f"x-rate-limit-{name}", "") for name in names)
            state = ",".join(lower.get(f"x-rate-limit-{name}-state", "") for name in names)
            self.limiter.update(policy, rules, state)
