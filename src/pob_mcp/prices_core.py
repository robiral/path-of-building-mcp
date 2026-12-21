"""Shared pieces of the price clients: endpoints, JSON decoding, a TTL cache and the trade rate limiter.

No MCP imports: the HTTP function, clocks and sleep are injected so every rule runs offline in tests.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from . import net

NINJA = "https://poe.ninja" + net.NINJA_PREFIX
TRADE = "https://www.pathofexile.com" + net.TRADE_PREFIX
TIMEOUT = 20.0
PSEUDO = {
    "life": "pseudo.pseudo_total_life",
    "energy_shield": "pseudo.pseudo_total_energy_shield",
    "elemental_resistance": "pseudo.pseudo_total_elemental_resistance",
    "resistance": "pseudo.pseudo_total_resistance",
    "chaos_resistance": "pseudo.pseudo_total_chaos_resistance",
    "strength": "pseudo.pseudo_total_strength",
    "dexterity": "pseudo.pseudo_total_dexterity",
    "intelligence": "pseudo.pseudo_total_intelligence",
    "all_attributes": "pseudo.pseudo_total_all_attributes",
}
DEFAULT_POLICIES = {"search": [(5, 10.0)], "fetch": [(12, 4.0)]}

Request = Callable[..., tuple[bytes, dict[str, str]]]


def read_json(body: bytes, source: str) -> dict:
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise net.NetError(f"Unexpected response from {source}") from exc
    if not isinstance(data, dict):
        raise net.NetError(f"Unexpected response from {source}")
    return data


def as_number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _triples(header: str | None) -> list[tuple[float, float, float]]:
    out = []
    for part in (header or "").split(","):
        bits = part.strip().split(":")
        if len(bits) == 3:
            try:
                out.append((float(bits[0]), float(bits[1]), float(bits[2])))
            except ValueError:
                continue
    return out


class TTLCache:
    """Thread-safe value cache with a time-to-live; one load per key at a time, different keys load in parallel."""

    def __init__(self, clock: Callable[[], float], ttl: float):
        self._clock = clock
        self._ttl = ttl
        self._lock = threading.Lock()
        self._values: dict[Any, tuple[float, Any]] = {}
        self._loading: dict[Any, threading.Lock] = {}

    def _fresh(self, key: Any) -> tuple[bool, Any]:
        hit = self._values.get(key)
        return (True, hit[1]) if hit and self._clock() - hit[0] < self._ttl else (False, None)

    def get(self, key: Any, load: Callable[[], Any]) -> Any:
        with self._lock:
            fresh, value = self._fresh(key)
            if fresh:
                return value
            key_lock = self._loading.setdefault(key, threading.Lock())
        with key_lock:
            with self._lock:
                fresh, value = self._fresh(key)
            if fresh:
                return value
            value = load()
            with self._lock:
                self._values[key] = (self._clock(), value)
            return value

    def stale(self, key: Any) -> Any:
        """The last value stored for ``key`` however old, or None."""
        with self._lock:
            hit = self._values.get(key)
            return hit[1] if hit else None


class RateLimiter:
    """Client-side mirror of the trade API's ``X-Rate-Limit-*`` rules: ``max`` requests per ``period`` per policy."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._rules: dict[str, list[tuple[int, float]]] = {name: list(rules) for name, rules in DEFAULT_POLICIES.items()}
        self._times: dict[str, list[float]] = {}
        self._blocked: dict[str, float] = {}

    def update(self, policy: str, rules_header: str | None, state_header: str | None) -> None:
        """Adopt the server's rules (``max:period:penalty,...``) and state (``count:period:active_penalty,...``)."""
        rules = [(int(limit), period) for limit, period, _ in _triples(rules_header) if period > 0]
        with self._lock:
            now = self._clock()
            if rules:
                self._rules[policy] = rules
            times = self._times.setdefault(policy, [])
            for count, period, active in _triples(state_header):
                recent = sum(1 for stamp in times if stamp > now - period)
                times.extend([now] * max(0, int(count) - recent))
                if active > 0:
                    self._penalize(policy, active, now)

    def penalize(self, policy: str, seconds: float) -> None:
        """Refuse or delay every request on ``policy`` for ``seconds`` from now."""
        with self._lock:
            self._penalize(policy, seconds, self._clock())

    def _penalize(self, policy: str, seconds: float, now: float) -> None:
        self._blocked[policy] = max(self._blocked.get(policy, 0.0), now + max(0.0, seconds))

    def wait_time(self, policy: str) -> float:
        """Seconds until one more request on ``policy`` fits every rule and any active penalty has expired."""
        with self._lock:
            return self._wait(policy, self._clock())

    def _wait(self, policy: str, now: float) -> float:
        wait = self._blocked.get(policy, 0.0) - now
        times = self._times.get(policy, [])
        for limit, period in self._rules.get(policy, []):
            recent = [stamp for stamp in times if stamp > now - period]
            if limit > 0 and len(recent) >= limit:
                wait = max(wait, recent[len(recent) - limit] + period - now)
        return max(0.0, wait)

    def acquire(self, policy: str, max_wait: float) -> None:
        """Record a request on ``policy``, sleeping first when the wait is at most ``max_wait``.

        Raises :class:`net.RateLimited` with the remaining wait when it is longer than ``max_wait``.
        """
        deadline = self._clock() + max_wait
        while True:
            with self._lock:
                now = self._clock()
                wait = self._wait(policy, now)
                if wait <= 0:
                    times = self._times.setdefault(policy, [])
                    horizon = max((period for _, period in self._rules.get(policy, [])), default=0.0)
                    times[:] = [stamp for stamp in times if stamp > now - horizon]
                    times.append(now)
                    return
                if now + wait > deadline + 1e-9:
                    raise net.RateLimited(f"Trade API rate limit: retry in {math.ceil(wait)} s", wait)
            self._sleep(wait)


def fold_name(text: Any) -> str:
    """Item name with typographic (curly) apostrophes folded to a plain ``'``."""
    return str(text or "").replace("\u2019", "'").replace("\u2018", "'")


def to_chaos(amount: Any, currency: Any, rates: dict | None) -> float | None:
    """Convert a listing price to chaos with ``Ninja.rates`` output; None when the currency is unknown."""
    value = as_number(amount)
    if value is None or not currency:
        return None
    if currency == "chaos":
        return value
    rate = ((rates or {}).get("chaos") or {}).get(str(currency).lower())
    return value * rate if rate else None


def pseudo_id(key: str) -> str:
    """Resolve a friendly pseudo name (``life``, ``total elemental resistance``) or a raw trade id."""
    if key.startswith("pseudo."):
        return key
    norm = re.sub(r"[\s_-]+", "_", key.strip().lower()).removeprefix("total_")
    if norm in PSEUDO:
        return PSEUDO[norm]
    raise ValueError(f"Unknown pseudo stat '{key}'; use a trade stat id or one of: {', '.join(PSEUDO)}")
