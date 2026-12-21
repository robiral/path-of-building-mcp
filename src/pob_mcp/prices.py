"""Live prices: poe.ninja economy overviews and the official trade site (anonymous), with rate limiting.

This module holds the trade client and re-exports the rest of the price API. No MCP imports.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Iterable
from typing import Any
from urllib.parse import quote

from . import net
from .prices_core import PSEUDO, TIMEOUT, TRADE, RateLimiter, Request, TTLCache, as_number, pseudo_id, read_json, to_chaos
from .prices_items import LocalScope, item_text, listing_summary, local_base, local_scope, parse_item_text
from .prices_ninja import EXCHANGE_TYPES, ITEM_TYPES, SEARCH_ORDER, UNIQUE_TYPES, Ninja
from .prices_query import RARITIES, search_body
from .prices_stats import (
    STAT_CATEGORIES,
    STATS_MAX_BYTES,
    StatMatch,
    StatTables,
    _split_category,
    _stat_filter,
    as_filter,
    build_tables,
    match_filter,
    match_line,
)

__all__ = [
    "EXCHANGE_TYPES",
    "ITEM_TYPES",
    "PSEUDO",
    "RARITIES",
    "SEARCH_ORDER",
    "STAT_CATEGORIES",
    "UNIQUE_TYPES",
    "Ninja",
    "RateLimiter",
    "StatMatch",
    "Trade",
    "item_text",
    "local_base",
    "local_scope",
    "parse_item_text",
    "pseudo_id",
    "to_chaos",
]

TRADE_SITE = "https://www.pathofexile.com/trade/search/"
FETCH_BATCH = 10
DEFAULT_PENALTY = 10.0
FOULBORN = "foulborn "

_HASH = re.compile(r"[0-9a-f]{16,128}")
_QUERY_ID = re.compile(r"[A-Za-z0-9_-]{1,4096}")


def _pseudo_key(text: str) -> str:
    words = re.sub(r"[+#%_-]", " ", text.lower()).split()
    return " ".join(word for word in words if word != "to")


def _optional(line: str, category: str, cluster: bool) -> bool:
    tag = _split_category(line, category)[0]
    return tag == "crafted" or (tag == "enchant" and not cluster)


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

    def stat_tables(self) -> StatTables:
        """The cached text and option indexes of the trade site's stat list."""

        def load() -> StatTables:
            body, _ = self._request(
                TRADE + "data/stats", net.TRADE_HOSTS, path_prefix=net.TRADE_PREFIX, timeout=TIMEOUT, max_bytes=STATS_MAX_BYTES
            )
            return build_tables(read_json(body, "the trade API"))

        return self._cache.get(("stats",), load)

    def stats_index(self) -> dict[str, dict[str, str]]:
        """Normalised stat text -> trade stat id, per category (explicit, implicit, crafted, enchant, fractured, pseudo)."""
        return self.stat_tables().text

    def match(self, line: str, *, local: bool | LocalScope | None = False, category: str = "explicit") -> StatMatch | None:
        """The trade stat of a mod line with its value, option id and exactness (see ``prices_stats.match_line``)."""
        return match_line(self.stat_tables(), line, local=local, category=category)

    def match_line(
        self, line: str, *, local: bool | LocalScope | None = False, category: str = "explicit"
    ) -> tuple[str, float | None] | None:
        """Trade stat id and value for a mod line, or None; option stats return a None value (use ``match``)."""
        hit = self.match(line, local=local, category=category)
        return (hit.id, hit.value) if hit else None

    def pseudo_id(self, key: str) -> str:
        """A pseudo stat id from a trade id, a friendly alias (``life``) or the stat's text (``total maximum life``)."""
        try:
            return pseudo_id(key)
        except ValueError:
            wanted = _pseudo_key(key)
            table = self.stats_index().get("pseudo") or {}
            found = [stat_id for text, stat_id in table.items() if _pseudo_key(text) in (wanted, "total " + wanted)]
            if found:
                return found[0]
            raise ValueError(
                f"Unknown pseudo stat '{key}'; use a trade stat id, one of {', '.join(PSEUDO)}, or a pseudo stat's text"
                " such as 'total maximum life' or 'total to cold resistance'"
            ) from None

    def _pseudo_filter(self, key: str, bound: Any) -> dict:
        low, high = (bound.get("min"), bound.get("max")) if isinstance(bound, dict) else (bound, None)
        if (low is not None and as_number(low) is None) or (high is not None and as_number(high) is None):
            raise ValueError(f"Pseudo '{key}' needs a number or {{min, max}} numbers")
        return _stat_filter(self.pseudo_id(key), low, high)

    def search(
        self,
        league: str,
        *,
        name: str | None = None,
        base: str | None = None,
        stats: Iterable[tuple[str, float | None, float | None] | dict] = (),
        pseudo: dict[str, Any] | None = None,
        limit: int = 10,
        count_min: int | None = None,
        **listing: Any,
    ) -> dict:
        """Cheapest listings first: one search POST, then one fetch of up to ``min(limit, 10)`` results.

        ``stats`` holds ``(id, min, max)`` tuples or filter dicts; ``pseudo`` maps names to a minimum or
        ``{min, max}``; ``listing`` takes the ``prices_query.LISTING_FILTERS`` (rarity, online, price_max, ...).
        """
        filters = [as_filter(entry) for entry in stats]
        pseudo_filters = [self._pseudo_filter(key, bound) for key, bound in (pseudo or {}).items()]
        body = search_body(name=name, base=base, filters=filters, pseudo=pseudo_filters, count_min=count_min, **listing)
        found = self._call("search", TRADE + "search/" + quote(league, safe=""), json.dumps(body).encode())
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

    def search_item_text(
        self,
        league: str,
        text: str,
        tolerance: float = 0.1,
        limit: int = 10,
        *,
        drop_crafted: bool = False,
        count_min: int | None = None,
        listing: dict[str, Any] | None = None,
    ) -> dict:
        """Search for items like PoB/in-game ``text``: each matched mod needs at least ``value * (1 - tolerance)``.

        Option stats match their option and exact stats (passive counts, timeless seeds) their value. With
        ``drop_crafted`` crafted lines and enchants (except cluster jewel enchants) are sent disabled and listed in
        ``excluded``. A Foulborn unique is searched by its plain name with the Foulborn filter.
        """
        parsed = parse_item_text(text)
        cluster = "cluster jewel" in str(parsed["base"] or "").lower()
        filters, matched, unmatched, excluded, seen = [], [], [], [], set()
        for category, line in parsed["mods"]:
            hit = self.match(line, local=parsed["localScope"], category=category)
            if not hit:
                unmatched.append(line)
                continue
            if hit.id in seen:
                continue
            seen.add(hit.id)
            stat = match_filter(hit, tolerance)
            value = stat.get("value") or {}
            entry = {"line": line, "id": hit.id, "min": value.get("min")}
            entry.update({key: value[key] for key in ("max", "option") if key in value})
            if drop_crafted and _optional(line, category, cluster):
                stat["disabled"] = entry["optional"] = True
                excluded.append(line)
            filters.append(stat)
            matched.append(entry)
        unique = parsed["rarity"] in ("UNIQUE", "RELIC")
        name = parsed["name"] if unique else None
        options: dict[str, Any] = {"rarity": None if unique or not parsed["rarity"] else "nonunique"}
        if name and name.lower().startswith(FOULBORN):
            name, options["foulborn"] = name[len(FOULBORN) :], True
        options.update(listing or {})
        result = self.search(league, name=name, base=parsed["base"], stats=filters, limit=limit, count_min=count_min, **options)
        result["matched"] = matched
        result["unmatched"] = unmatched
        if excluded:
            result["excluded"] = excluded
        return result

    def _rates(self, league: str) -> dict | None:
        try:
            return self.ninja.rates(league)
        except (net.NetError, ValueError):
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
