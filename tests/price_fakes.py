"""Shared fakes and canned API payloads for the offline price tests."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

from pob_mcp import net, prices

HASHES = ["a" * 64, "b" * 64]
QUERY_ID = "H4s_1-z" + "A" * 400


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


class FakeHTTP:
    """Stands in for ``net.request``; applies the real allow-list checks so URLs stay inside the boundary."""

    def __init__(self, routes: dict[str, object]):
        self.routes = routes
        self.calls: list[dict] = []

    def __call__(self, url, allowed, *, data=None, content_type=None, path_prefix=None, timeout=None, max_bytes=None):
        net.check_url(url, allowed, path_prefix)
        if data is not None:
            net._check_post(url)
        self.calls.append({"url": url, "data": data, "content_type": content_type})
        parts = urlsplit(url)
        key = parts.path + ("?type=" + parse_qs(parts.query)["type"][0] if "type" in parse_qs(parts.query) else "")
        for prefix, response in self.routes.items():
            if key.startswith(prefix):
                if isinstance(response, Exception):
                    raise response
                body, headers = response if isinstance(response, tuple) else (response, {})
                return json.dumps(body).encode(), headers
        if "/exchange/" in parts.path:
            return b'{"lines":[],"items":[],"core":{"primary":"chaos"}}', {}
        if "/stash/" in parts.path:
            return b'{"lines":[]}', {}
        raise AssertionError(f"unexpected request {url}")


CURRENCY = {
    "core": {"items": [{"id": "chaos", "name": "Chaos Orb"}], "rates": {"divine": 0.005}, "primary": "chaos"},
    "lines": [{"id": "divine", "primaryValue": 200.0}, {"id": "exalted", "primaryValue": 10.0}],
    "items": [{"id": "divine", "name": "Divine Orb"}, {"id": "exalted", "name": "Exalted Orb"}],
}
GEMS = {
    "lines": [
        {"name": "Arc", "variant": "21/20c", "gemLevel": 21, "gemQuality": 20, "corrupted": True, "chaosValue": 400, "divineValue": 2, "listingCount": 50},
        {"name": "Arc", "variant": "20/20", "gemLevel": 20, "gemQuality": 20, "chaosValue": 100, "listingCount": 3},
        {"name": "Arc", "variant": "20/20c", "gemLevel": 20, "gemQuality": 20, "corrupted": True, "chaosValue": 50, "listingCount": 9},
        {"name": "Arc", "variant": "1", "gemLevel": 1, "chaosValue": 1, "listingCount": 99},
        {"name": "Arcane Surge Support", "variant": "20", "gemLevel": 20, "chaosValue": 5, "listingCount": 40},
    ]
}
WEAPONS = {
    "lines": [
        {"name": "Voltaxic Rift", "baseType": "Spine Bow", "chaosValue": 20, "listingCount": 30},
        {"name": "Voltaxic Rift", "baseType": "Spine Bow", "links": 6, "chaosValue": 300, "listingCount": 6},
    ]
}
ARMOUR = {"lines": [{"name": "Kaom's Heart", "baseType": "Glorious Plate", "chaosValue": 80, "divineValue": 0.4, "listingCount": 400}]}
LEAGUES = {
    "result": [
        {"id": "Hardcore Covens", "realm": "pc"},
        {"id": "Covens", "realm": "xbox"},
        {"id": "Ruthless Covens", "realm": "pc"},
        {"id": "Covens", "realm": "pc"},
        {"id": "Standard", "realm": "pc"},
    ]
}
NINJA_ROUTES = {
    "/poe1/api/economy/exchange/current/overview?type=Currency": CURRENCY,
    "/poe1/api/economy/stash/current/item/overview?type=SkillGem": GEMS,
    "/poe1/api/economy/stash/current/item/overview?type=UniqueWeapon": WEAPONS,
    "/poe1/api/economy/stash/current/item/overview?type=UniqueArmour": ARMOUR,
    "/api/trade/data/leagues": LEAGUES,
}
STATS = {
    "result": [
        {
            "id": "explicit",
            "entries": [
                {"id": "explicit.stat_3299347043", "text": "+# to maximum Life"},
                {"id": "explicit.stat_3032590688", "text": "Adds # to # Physical Damage to Attacks"},
                {"id": "explicit.stat_960081730", "text": "Adds # to # Physical Damage"},
                {"id": "explicit.stat_1940865751", "text": "Adds # to # Physical Damage (Local)"},
                {"id": "explicit.stat_328541901", "text": "+# to Intelligence"},
                {"id": "explicit.stat_2250533757", "text": "#% increased Movement Speed"},
                {"id": "explicit.stat_3372524247", "text": "+#% to Fire Resistance"},
            ],
        },
        {"id": "implicit", "entries": [{"id": "implicit.stat_3299347043", "text": "+# to maximum Life"}]},
        {"id": "crafted", "entries": [{"id": "crafted.stat_328541901", "text": "+# to Intelligence"}]},
        {"id": "pseudo", "entries": [{"id": "pseudo.pseudo_total_life", "text": "+# total maximum Life"}]},
    ]
}
SECRET_ACCOUNT = "SecretAccountName"
SECRET_WHISPER = "@SecretCharacter Hi, I would like to buy your Gloom Veil"
FETCH = {
    "result": [
        {
            "id": HASHES[0],
            "listing": {
                "indexed": "2026-12-01T00:00:00Z",
                "price": {"type": "~price", "amount": 2, "currency": "divine"},
                "account": {"name": SECRET_ACCOUNT, "lastCharacterName": "SecretCharacter"},
                "whisper": SECRET_WHISPER,
            },
            "item": {
                "name": "<<set:MS>><<set:M>><<set:S>>Gloom Veil",
                "typeLine": "Vaal Regalia",
                "rarity": "Rare",
                "ilvl": 84,
                "corrupted": True,
                "sockets": [{"group": 0, "sColour": "B"}, {"group": 0, "sColour": "B"}, {"group": 1, "sColour": "G"}],
                "properties": [{"name": "Quality", "values": [["+20%", 1]]}],
                "implicitMods": ["+20 to maximum Life"],
                "explicitMods": [{"description": "+92 to maximum Life"}],
                "craftedMods": ["+30 to Intelligence"],
            },
        },
        {
            "id": HASHES[1],
            "listing": {"price": {"amount": 30, "currency": "chaos"}, "account": {"name": SECRET_ACCOUNT}, "whisper": SECRET_WHISPER},
            "item": {"name": "", "typeLine": "Vaal Regalia", "frameType": 0, "ilvl": 70},
        },
        None,
    ]
}
SEARCH = {"id": QUERY_ID, "total": 2, "result": HASHES + ["not-a-hash"]}


def trade_with(routes: dict, clock: FakeClock | None = None, max_wait: float = 10.0) -> tuple[prices.Trade, FakeHTTP, FakeClock]:
    clock = clock or FakeClock()
    http = FakeHTTP({**NINJA_ROUTES, "/api/trade/data/stats": STATS, **routes})
    limiter = prices.RateLimiter(clock=clock, sleep=clock.sleep)
    return prices.Trade(request=http, limiter=limiter, ninja=prices.Ninja(request=http, clock=clock), max_wait=max_wait), http, clock
