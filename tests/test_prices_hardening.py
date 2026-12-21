"""Offline regressions for price accuracy and network resilience: variants, local mods, leagues, net and poedb."""

from __future__ import annotations

import asyncio
import email.message
import email.utils
import http.client
import json
import threading
import time
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest
from price_fakes import FETCH, NINJA_ROUTES, SEARCH, FakeClock, FakeHTTP, trade_with
from pydantic import ValidationError
from test_prices import _opener, _Response

from pob_mcp import gameinfo, net, prices, prices_build, toolset_prices
from pob_mcp.poedb import PoeDB, html_to_text
from pob_mcp.prices_core import TTLCache
from pob_mcp.prices_items import item_mods, parse_item_text
from pob_mcp.prices_ninja import LEAGUE_ENV

LEAGUES_ROUTE = "/api/trade/data/leagues"
JEWEL_ROUTE = "/poe1/api/economy/stash/current/item/overview?type=UniqueJewel"
GEM_ROUTE = "/poe1/api/economy/stash/current/item/overview?type=SkillGem"
FULL_LEAGUES = ["Hardcore Covens", "Ruthless Covens", "Covens", "Standard", "Hardcore", "Ruthless", "Hardcore Ruthless"]
JEWELS = {
    "lines": [
        {"name": "Impossible Escape", "variant": "Point Blank", "chaosValue": 50, "listingCount": 20},
        {"name": "Impossible Escape", "variant": "Elemental Overload", "chaosValue": 10, "listingCount": 20},
        {"name": "Watcher's Eye", "variant": "Hatred", "chaosValue": 40, "listingCount": 20},
        {"name": "Watcher's Eye", "variant": "Zealotry", "chaosValue": 400, "listingCount": 20},
        {"name": "Watcher's Eye", "variant": "Hatred, Zealotry", "chaosValue": 900, "listingCount": 20},
        {"name": "Forbidden Flame", "variant": "Elementalist", "chaosValue": 100, "listingCount": 20},
        {"name": "Forbidden Flame", "variant": "Necromancer", "chaosValue": 300, "listingCount": 20},
    ]
}
SPELL_ECHO = {"lines": [
    {"name": "Spell Echo Support", "gemLevel": 20, "chaosValue": 10, "listingCount": 50},
    {"name": "Awakened Spell Echo Support", "gemLevel": 5, "chaosValue": 500, "listingCount": 50},
]}
DOWN = net.NetError("Could not reach www.pathofexile.com: offline")


@pytest.fixture(autouse=True)
def _no_league_override(monkeypatch):
    monkeypatch.delenv(LEAGUE_ENV, raising=False)


def _leagues(names: list[str]) -> dict:
    return {"result": [{"id": name, "realm": "pc"} for name in names]}


def _ninja(routes: dict, clock: FakeClock | None = None) -> prices.Ninja:
    return prices.Ninja(request=FakeHTTP({**NINJA_ROUTES, **routes}), clock=clock or FakeClock())


def _equipped(*entries: tuple[str, dict]) -> dict:
    return {"equipped": [{"slot": slot, "item": item} for slot, item in entries]}


def _jewel(name: str, explicits: list[str], **extra) -> dict:
    return {"name": f"{name}, Viridian Jewel", "base": "Viridian Jewel", "rarity": "UNIQUE", "explicits": explicits, **extra}


def _estimate(items: dict, league: str | None = None, routes: dict | None = None) -> dict:
    trade, _, _ = trade_with({JEWEL_ROUTE: JEWELS, **(routes or {})})
    return prices_build.price_build(trade.ninja, trade, items, {}, league, False, 6)


def test_read_build_reads_a_loadout_without_switching(monkeypatch):
    calls: list[tuple[str, dict]] = []

    async def fake_run(method, **args):
        calls.append((method, args))
        if method == "build_loadout_read":
            return {"loadout": "Leveling", "items": {"equipped": []}, "skills": {"groups": []}}
        return {"method": method}

    monkeypatch.setattr(toolset_prices, "run", fake_run)
    items, skills, name = asyncio.run(toolset_prices._read_build("Leveling"))
    assert calls == [("build_loadout_read", {"name": "Leveling"})]
    assert items == {"equipped": []} and skills == {"groups": []} and name == "Leveling"
    calls.clear()
    assert asyncio.run(toolset_prices._read_build(None))[2] is None
    assert [method for method, _ in calls] == ["items_list", "skills_list"]


def test_unique_variant_is_matched_from_mod_text_and_selected_variant():
    escape = _jewel("Impossible Escape", ["Passives in Radius of Point Blank can be Allocated without being connected to your tree"])
    flame = _jewel("Forbidden Flame", [], variants=["Elementalist", "Necromancer"], selectedVariant=2)
    eye = _jewel("Watcher's Eye", ["+15% to Critical Strike Multiplier while affected by Hatred",
                                   "Zealotry has 20% increased Aura Effect"])
    result = _estimate(_equipped(("Jewel 1", escape), ("Jewel 2", flame), ("Jewel 3", eye)))
    priced = {entry["for"]: entry for entry in result["priced"]}
    assert priced["Jewel 1"]["chaos"] == 50 and priced["Jewel 1"]["variant"] == "Point Blank"
    assert priced["Jewel 2"]["chaos"] == 300 and priced["Jewel 3"]["chaos"] == 900
    assert result["total"]["chaos"] == 1250.0 and "uncertainRange" not in result


def test_ambiguous_unique_variant_is_a_range_outside_the_total():
    eye = _jewel("Watcher\u2019s Eye", ["+30 to maximum Energy Shield"])
    kaom = {"name": "Kaom's Heart, Glorious Plate", "base": "Glorious Plate", "rarity": "UNIQUE", "explicits": []}
    result = _estimate(_equipped(("Jewel 1", eye), ("Body Armour", kaom)))
    assert [entry["name"] for entry in result["priced"]] == ["Kaom's Heart"] and result["total"]["chaos"] == 80.0
    (entry,) = result["unpriced"]
    assert entry["variantUncertain"] is True and entry["chaosMin"] == 40 and entry["chaosMax"] == 900
    assert entry["divineMin"] == 0.2 and entry["divineMax"] == 4.5 and len(entry["variants"]) == 3
    assert result["uncertainRange"] == {"chaosMin": 40.0, "chaosMax": 900.0, "divineMin": 0.2, "divineMax": 4.5}


def test_six_link_unique_without_variants_keeps_the_linked_price():
    bow = {"name": "Voltaxic Rift, Spine Bow", "base": "Spine Bow", "rarity": "UNIQUE", "sockets": "B-B-B-B-B-B"}
    (entry,) = _estimate(_equipped(("Weapon 1", bow)))["priced"]
    assert entry["chaos"] == 300 and entry["links"] == 6


def _mod_trade(monkeypatch):
    trade, http, _ = trade_with({"/api/trade/search/": SEARCH, "/api/trade/fetch/": FETCH})
    monkeypatch.setattr(toolset_prices, "_trade", trade)
    monkeypatch.setattr(toolset_prices, "_ninja", trade.ninja)
    return http


@pytest.mark.parametrize(
    ("base", "local", "stat"),
    [("Siege Axe", None, "explicit.stat_1940865751"), ("Gold Ring", None, "explicit.stat_960081730"),
     ("Stygian Vise", None, "explicit.stat_960081730"), ("Siege Axe", False, "explicit.stat_960081730"),
     (None, None, "explicit.stat_960081730"), (None, True, "explicit.stat_1940865751")],
)
def test_mod_requests_use_local_stats_for_weapon_and_armour_bases(monkeypatch, base, local, stat):
    _mod_trade(monkeypatch)
    mod = toolset_prices.ModRequest(text="Adds 10 to 20 Physical Damage", local=local)
    assert toolset_prices._mod_stats([mod], base) == ([(stat, 15.0, None)], [])


def test_mod_request_rejects_min_above_max():
    with pytest.raises(ValidationError, match="greater than max"):
        toolset_prices.ModRequest(text="+80 to maximum Life", min=90, max=80)
    assert toolset_prices.ModRequest(text="+80 to maximum Life", min=80, max=80).max == 80


def test_trade_search_warns_about_unmatched_mods_but_still_searches(monkeypatch):
    _mod_trade(monkeypatch)
    mods = [toolset_prices.ModRequest(text="+92 to maximum Life"), toolset_prices.ModRequest(text="Totally made up mod")]
    query = {"base": "Vaal Regalia", "name": None, "pseudo": None, "item_level_min": None, "links_min": None}
    result = toolset_prices._trade_search(None, None, query, mods, 0.1, 10)
    assert result["unmatched"] == ["Totally made up mod"] and "Totally made up mod" in result["warning"]
    assert result["listings"] and "leagueUnverified" not in result
    clean = toolset_prices._trade_search(None, None, query, mods[:1], 0.1, 10)
    assert "warning" not in clean


def test_empty_league_list_is_never_cached():
    clock = FakeClock()
    http = FakeHTTP({**NINJA_ROUTES, LEAGUES_ROUTE: {"result": []}})
    ninja = prices.Ninja(request=http, clock=clock)
    with pytest.raises(net.NetError, match="no PC leagues"):
        ninja.trade_leagues()
    http.routes[LEAGUES_ROUTE] = _leagues(FULL_LEAGUES)
    assert ninja.trade_leagues() == FULL_LEAGUES


def test_last_known_leagues_survive_a_failed_refresh():
    clock = FakeClock()
    http = FakeHTTP({**NINJA_ROUTES, LEAGUES_ROUTE: _leagues(FULL_LEAGUES)})
    ninja = prices.Ninja(request=http, clock=clock)
    assert ninja.trade_leagues() == FULL_LEAGUES
    clock.now += 10 * 3600
    http.routes[LEAGUES_ROUTE] = DOWN
    assert ninja.trade_leagues() == FULL_LEAGUES and ninja.resolve_league("hc") == "Hardcore Covens"


def test_unreachable_trade_site_accepts_an_explicit_league(monkeypatch):
    ninja = _ninja({LEAGUES_ROUTE: DOWN})
    name, warning = ninja.resolve_league_or_unverified("Covens")
    assert name == "Covens" and "Could not verify league 'Covens'" in warning
    for wording in (None, "current", "hc", "SSF Covens"):
        with pytest.raises(net.NetError):
            ninja.resolve_league_or_unverified(wording)
    monkeypatch.setenv(LEAGUE_ENV, "Hardcore Covens")
    assert ninja.resolve_league_or_unverified(None)[0] == "Hardcore Covens"


def test_price_tools_flag_an_unverified_league(monkeypatch):
    _mod_trade(monkeypatch)
    toolset_prices._ninja._request.routes[LEAGUES_ROUTE] = DOWN
    checked = toolset_prices._price_check(["Kaom's Heart"], "Covens", {})
    query = {"base": "Vaal Regalia", "name": None, "pseudo": None, "item_level_min": None, "links_min": None}
    searched = toolset_prices._trade_search("Covens", None, query, [], 0.1, 10)
    built = toolset_prices._price_build({}, {}, "Covens", False, 6)
    for result in (checked, searched, built):
        assert result["league"] == "Covens" and result["leagueUnverified"] is True and "Could not verify" in result["warning"]
    assert checked["results"]["Kaom's Heart"][0]["chaos"] == 80


def test_league_report_survives_an_unreachable_trade_site(monkeypatch):
    pob = {"patch": "3.30", "league": "Covens of Umbra"}
    report = prices_build.league_report(_ninja({LEAGUES_ROUTE: DOWN}), pob)
    assert report["pob"] == pob and report["currentLeague"] is None and report["tradeLeagues"] == []
    assert len(report["warnings"]) == 1 and "unreachable" in report["warnings"][0]
    monkeypatch.setenv(LEAGUE_ENV, "Covens")
    report = prices_build.league_report(_ninja({LEAGUES_ROUTE: DOWN}), pob)
    assert report["currentLeague"] == "Covens" and report["leagueUnverified"] is True
    assert report["tradeUrl"].endswith("/trade/search/Covens")


def test_outdated_pob_warning_names_the_upgrade_path():
    report = prices_build.league_report(_ninja({}), {"patch": "3.29", "league": "Allflame"})
    assert "Upgrade pob-mcp or run pob-mcp setup --ref <tag> (untested)" in report["warnings"][0]


def test_foulborn_mutated_and_veiled_mods_are_kept():
    item = {"explicitMods": ["+40 to maximum Life"], "mutatedMods": ["Foulborn line"], "veiledMods": ["Veiled Prefix"]}
    assert item_mods(item) == [("explicit", "+40 to maximum Life"), ("mutated", "Foulborn line"), ("veiled", "Veiled Prefix")]


@pytest.mark.parametrize(
    ("wording", "league"),
    [("hc", "Hardcore Covens"), ("Hardcore", "Hardcore"), ("hardcore", "Hardcore"), ("Hardcore Ruthless", "Hardcore Ruthless"),
     ("ruthless", "Ruthless"), ("Covens of Umbra", "Covens"), ("hardcore covens", "Hardcore Covens"), (None, "Covens")],
)
def test_resolve_league_against_a_full_league_list(wording, league):
    assert _ninja({LEAGUES_ROUTE: _leagues(FULL_LEAGUES)}).resolve_league(wording) == league


def test_hc_falls_back_to_permanent_hardcore_without_a_challenge_league():
    ninja = _ninja({LEAGUES_ROUTE: _leagues(["Standard", "Hardcore", "Ruthless", "Hardcore Ruthless"])})
    assert ninja.resolve_league("hc") == "Hardcore" and ninja.challenge_league() == "Standard"


def test_same_league_needs_a_whole_name_prefix():
    assert gameinfo.same_league("Covens", "Covens of Umbra") and gameinfo.same_league("MIRAGE", "mirage")
    assert not gameinfo.same_league("Covens of Umbra", "Covens Reborn")
    assert not gameinfo.same_league("Hardcore Covens", "Hardcore Mirage")


def test_generic_changelog_headings_are_not_leagues(tmp_path):
    headings = ["Balance Changes", "Bug Fixes", "Skill Gems", "Passive Tree", "Items", "General", "Known Issues",
                "3.21 Changes", "Implemented Enhancements", "New Calculations", "Misc", "Documentation",
                "3.26 Mercenaries of Trarthus"]
    text = "VERSION[2.60.0][2026/01/01]\n\n" + "".join(f"--- {heading} ---\n* x\n" for heading in headings)
    (tmp_path / "changelog.txt").write_text(text, encoding="utf-8")
    assert gameinfo.pob_game_version(tmp_path)["league"] == "Mercenaries of Trarthus"
    assert gameinfo.pob_game_version(tmp_path)["patch"] == "3.26"


def test_price_check_refuses_blank_names(monkeypatch):
    _mod_trade(monkeypatch)
    with pytest.raises(ValueError, match="non-blank"):
        toolset_prices._price_check(["Kaom's Heart", "  "], None, {})


def test_lookup_folds_curly_apostrophes_and_finds_support_gems():
    ninja = _ninja({GEM_ROUTE: SPELL_ECHO})
    assert ninja.lookup(["Kaom\u2019s Heart"], "Covens")["Kaom\u2019s Heart"][0]["chaos"] == 80
    assert [row["name"] for row in ninja.lookup(["Spell Echo"], "Covens")["Spell Echo"]] == ["Spell Echo Support"]


def test_trade_search_folds_curly_apostrophes(monkeypatch):
    http = _mod_trade(monkeypatch)
    toolset_prices._trade.search("Covens", name="Kaom\u2019s Heart")
    posts = [json.loads(call["data"]) for call in http.calls if call["data"] is not None]
    assert posts[-1]["query"]["name"] == "Kaom's Heart"


def test_rare_text_without_a_name_keeps_the_base_and_first_mod():
    parsed = parse_item_text(prices_build.rare_text({"base": "Gold Ring", "explicits": ["+40 to maximum Life"]}))
    assert parsed["base"] == "Gold Ring" and parsed["mods"] == [("explicit", "+40 to maximum Life")]


class _FlakyTrade:
    def __init__(self):
        self.calls = 0

    def search_item_text(self, league, text, tolerance, limit):
        self.calls += 1
        if self.calls == 1:
            raise KeyError("listing")
        return {"listings": [{"chaos": 30.0}], "url": "https://www.pathofexile.com/trade/search/Covens/x"}


def test_one_malformed_rare_does_not_stop_the_others():
    ledger = prices_build.Ledger(200.0)
    rares = [("Ring 1", {"name": "Doom Loop", "base": "Gold Ring"}), ("Ring 2", {"name": "Grim Band", "base": "Gold Ring"})]
    prices_build.price_rares(ledger, _FlakyTrade(), "Covens", rares, True, 6)
    assert [entry["for"] for entry in ledger.priced] == ["Ring 2"]
    assert ledger.unpriced[0]["for"] == "Ring 1" and "trade search failed" in ledger.unpriced[0]["reason"]


def _rate_limited(monkeypatch, retry_after: str | None) -> net.RateLimited:
    headers = email.message.Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    _opener(monkeypatch, urllib.error.HTTPError("https://www.pathofexile.com/api/trade/fetch/x", 429, "Too Many", headers, None))
    with pytest.raises(net.RateLimited) as caught:
        net.request("https://www.pathofexile.com/api/trade/fetch/x", net.TRADE_HOSTS)
    return caught.value


def test_retry_after_http_date_and_missing_header(monkeypatch):
    later = email.utils.format_datetime(datetime.now(timezone.utc) + timedelta(seconds=120), usegmt=True)
    assert _rate_limited(monkeypatch, later).retry_after == pytest.approx(120, abs=5)
    assert _rate_limited(monkeypatch, None).retry_after == net.DEFAULT_RETRY_AFTER > 0
    assert _rate_limited(monkeypatch, "soon").retry_after == net.DEFAULT_RETRY_AFTER


class _BrokenResponse(_Response):
    def __init__(self, error: Exception):
        super().__init__(b"", {})
        self.error = error

    def read(self, _n: int) -> bytes:
        raise self.error


@pytest.mark.parametrize("error", [http.client.IncompleteRead(b"par"), ConnectionResetError("reset")])
def test_response_read_errors_become_net_errors(monkeypatch, error):
    _opener(monkeypatch, _BrokenResponse(error))
    with pytest.raises(net.NetError, match="Connection to poe.ninja failed"):
        net.request("https://poe.ninja/poe1/api/economy/x", net.NINJA_HOSTS)


def test_ttl_cache_loads_a_key_once_under_concurrency():
    cache, started, release, loads = TTLCache(time.monotonic, 60.0), threading.Event(), threading.Event(), []

    def load():
        loads.append(1)
        started.set()
        release.wait(2)
        return "overview"

    first = threading.Thread(target=cache.get, args=("key", load))
    first.start()
    started.wait(2)
    second = threading.Thread(target=cache.get, args=("key", load))
    second.start()
    time.sleep(0.1)
    release.set()
    first.join(2)
    second.join(2)
    assert len(loads) == 1 and cache.get("key", load) == "overview"


def test_stray_close_tag_does_not_leak_skipped_navigation():
    text = html_to_text("<div>keep<nav>menu</b>secret</nav>after</div>")
    assert "secret" not in text and "menu" not in text and "keep" in text and "after" in text


def test_poedb_search_accepts_numeric_page_values():
    db = PoeDB()
    db._index, db._index_time = [{"label": "Arc", "desc": "Gem", "value": 123}, {"label": "Arc", "desc": "Gem", "value": "Arc"}], time.time()
    assert sorted(hit["url"].rsplit("/", 1)[1] for hit in db.search("arc")) == ["123", "Arc"]
