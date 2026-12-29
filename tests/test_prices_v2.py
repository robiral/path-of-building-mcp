"""Offline acceptance tests for trade option stats, rare/unique pricing accuracy and price_build resilience."""

from __future__ import annotations

import asyncio
import json

import pytest
from price_fakes import FETCH, NINJA_ROUTES, QUERY_ID, SEARCH, STATS, FakeClock, FakeHTTP, trade_with

from pob_mcp import net, prices, prices_build, toolset_prices
from pob_mcp.prices_ledger import Ledger
from pob_mcp.prices_ninja import LEAGUE_ENV
from pob_mcp.prices_stats import StatMatch

ECONOMY = "/poe1/api/economy/"
EMPTY_SEARCH = {"id": QUERY_ID, "total": 0, "result": []}
ANOINT, CLUSTER_GRANT, CLUSTER_COUNT = "enchant.stat_2954116742", "enchant.stat_3948993189", "enchant.stat_3086156145"
ESCAPE, THREAD, XIBAQUA = "explicit.stat_2422708892", "explicit.stat_3642528642", "explicit.pseudo_timeless_jewel_xibaqua"
COLD = "pseudo.pseudo_total_cold_resistance"
OPTION_STATS = {"result": [
    {"id": "explicit", "entries": STATS["result"][0]["entries"] + [
        {"id": ESCAPE, "text": "Passives in Radius of # can be Allocated\nwithout being connected to your tree",
         "option": {"options": [{"id": 9, "text": "Point Blank"}]}},
        {"id": THREAD, "text": "Only affects Passives in # Ring", "option": {"options": [{"id": 3, "text": "Large"}]}},
        {"id": XIBAQUA, "text": "Bathed in the blood of # sacrificed in the name of Xibaqua"},
    ]},
    {"id": "enchant", "entries": [
        {"id": ANOINT, "text": "Allocates #", "option": {"options": [{"id": 4386, "text": "Constitution"}]}},
        {"id": CLUSTER_GRANT, "text": "Added Small Passive Skills grant: #",
         "option": {"options": [{"id": 7, "text": "12% increased Fire Damage"}]}},
        {"id": CLUSTER_COUNT, "text": "Adds # Passive Skills"},
    ]},
    *STATS["result"][1:3],
    {"id": "pseudo", "entries": STATS["result"][3]["entries"] + [{"id": COLD, "text": "+#% total to Cold Resistance"}]},
]}
JEWELS = {"lines": [{"name": "Watcher's Eye", "variant": "Hatred", "chaosValue": 40, "listingCount": 20}]}
OILS = {"core": {"primary": "chaos"}, "lines": [{"id": "golden", "primaryValue": 30}, {"id": "silver", "primaryValue": 10}],
        "items": [{"id": "golden", "name": "Golden Oil"}, {"id": "silver", "name": "Silver Oil"}]}
TATTOOS = {"core": {"primary": "chaos"}, "lines": [{"id": "t", "primaryValue": 5}], "items": [{"id": "t", "name": "Tattoo of the Ramako Scout"}]}
GRAFTS = {"core": {"primary": "chaos"}, "lines": [{"id": "g", "primaryValue": 20}], "items": [{"id": "g", "name": "Runegraft of the Warp"}]}
ROUTES = {
    "/api/trade/data/stats": OPTION_STATS, "/api/trade/search/": SEARCH, "/api/trade/fetch/": FETCH,
    ECONOMY + "stash/current/item/overview?type=UniqueJewel": JEWELS,
    ECONOMY + "exchange/current/overview?type=Oil": OILS,
    ECONOMY + "exchange/current/overview?type=Tattoo": TATTOOS,
    ECONOMY + "exchange/current/overview?type=Runegraft": GRAFTS,
}
KAOM = {"name": "Kaom's Heart, Glorious Plate", "base": "Glorious Plate", "rarity": "UNIQUE", "explicits": []}
ARC = {"groups": [{"label": "Arc", "gems": [{"name": "Arc", "level": 20, "quality": 23, "count": 2}]}]}
RING = {"name": "Doom Loop, Gold Ring", "base": "Gold Ring", "rarity": "RARE",
        "explicits": ["+40 to maximum Life", "+30% to Fire Resistance", "+20 to Intelligence (crafted)"]}


@pytest.fixture(autouse=True)
def _no_league_override(monkeypatch):
    monkeypatch.delenv(LEAGUE_ENV, raising=False)


def _trade(routes: dict | None = None, monkeypatch=None):
    trade, http, clock = trade_with({**ROUTES, **(routes or {})})
    if monkeypatch is not None:
        monkeypatch.setattr(toolset_prices, "_trade", trade)
        monkeypatch.setattr(toolset_prices, "_ninja", trade.ninja)
    return trade, http


def _posts(http) -> list[dict]:
    return [json.loads(call["data"]) for call in http.calls if call["data"] is not None]


def _filters(body: dict, group: int = 0) -> list[dict]:
    return body["query"]["stats"][group]["filters"]


def _equipped(*entries) -> dict:
    return {"equipped": [{"slot": slot, "item": item, **extra} for slot, item, *rest in entries for extra in (rest or [{}])]}


def _build(trade, items, skills=None, include=False, **options) -> dict:
    return prices_build.price_build(trade.ninja, trade, items, skills or {}, None, include, 6, **options)


@pytest.mark.parametrize(("line", "stat", "option"), [
    ("{enchant}Allocates Constitution", ANOINT, 4386),
    ("Allocates Constitution", ANOINT, 4386),
    ("Added Small Passive Skills grant: 12% increased Fire Damage (enchant)", CLUSTER_GRANT, 7),
    ("Passives in Radius of Point Blank can be Allocated without being connected to your tree", ESCAPE, 9),
    ("Only affects Passives in Large Ring", THREAD, 3),
])
def test_option_stats_match_whole_lines(line, stat, option):
    trade, _ = _trade()
    assert trade.match(line) == StatMatch(stat, None, option, True)
    assert trade.match_line(line) == (stat, None)


def test_mod_request_option_stat_is_sent_as_an_option_filter(monkeypatch):
    _, http = _trade(monkeypatch=monkeypatch)
    mods = [toolset_prices.ModRequest(text="Allocates Constitution")]
    query = {"base": "Onyx Amulet", "name": None, "pseudo": None, "item_level_min": None, "links_min": None}
    toolset_prices._trade_search(None, None, query, mods, 0.1, 10)
    assert _filters(_posts(http)[0]) == [{"id": ANOINT, "value": {"option": 4386}}]


def test_cluster_enchants_are_options_and_passive_counts_are_exact():
    trade, http = _trade()
    text = ("Rarity: RARE\nHypnotic Spiral\nLarge Cluster Jewel\nImplicits: 0\n{enchant}Adds 8 Passive Skills\n"
            "{enchant}Added Small Passive Skills grant: 12% increased Fire Damage\n{crafted}+30 to Intelligence\n+40 to maximum Life")
    result = trade.search_item_text("Covens", text, drop_crafted=True)
    assert _filters(_posts(http)[0]) == [
        {"id": CLUSTER_COUNT, "value": {"min": 8, "max": 8}},
        {"id": CLUSTER_GRANT, "value": {"option": 7}},
        {"id": "crafted.stat_328541901", "value": {"min": 27}, "disabled": True},
        {"id": "explicit.stat_3299347043", "value": {"min": 36}},
    ]
    assert result["excluded"] == ["{crafted}+30 to Intelligence"]


def test_timeless_jewel_seed_is_an_exact_value():
    trade, http = _trade()
    trade.search_item_text("Covens", "Rarity: UNIQUE\nGlorious Vanity\nTimeless Jewel\nBathed in the blood of 7000 sacrificed in the name of Xibaqua")
    body = _posts(http)[0]
    assert body["query"]["name"] == "Glorious Vanity" and _filters(body) == [{"id": XIBAQUA, "value": {"min": 7000, "max": 7000}}]


def test_item_text_search_keeps_crafted_but_price_rares_disables_and_reports_it():
    trade, http = _trade()
    trade.search_item_text("Covens", prices_build.rare_text(RING))
    ledger = Ledger(200.0)
    prices_build.price_rares(ledger, trade, "Covens", [("Ring 1", RING)], True, 6)
    kept, dropped = (_filters(body) for body in _posts(http))
    assert {"id": "crafted.stat_328541901", "value": {"min": 18}} in kept
    assert all("disabled" not in entry for entry in kept)
    assert {"id": "crafted.stat_328541901", "value": {"min": 17}, "disabled": True} in dropped
    assert ledger.priced[0]["excluded"] == ["{crafted}+20 to Intelligence"] and "relaxed" not in ledger.priced[0]


def _stepping(trade, http, responses: list) -> None:
    def request(url, allowed, **kwargs):
        if kwargs.get("data") is not None and responses:
            http.routes["/api/trade/search/"] = responses.pop(0)
        return http(url, allowed, **kwargs)

    trade._request = request


@pytest.mark.parametrize(("explicits", "searches", "priced"), [
    (["+40 to maximum Life", "+30% to Fire Resistance", "+30 to Intelligence", "10% increased Movement Speed"], 2, True),
    (["+40 to maximum Life", "+30% to Fire Resistance"], 1, False),
])
def test_empty_rare_search_is_retried_once_with_a_count_group(explicits, searches, priced):
    trade, http = _trade()
    _stepping(trade, http, [EMPTY_SEARCH, SEARCH])
    ledger = Ledger(200.0)
    prices_build.price_rares(ledger, trade, "Covens", [("Ring 1", {**RING, "explicits": explicits})], True, 6)
    posts = _posts(http)
    assert len(posts) == searches and bool(ledger.priced) is priced
    if priced:
        group = posts[1]["query"]["stats"][0]
        assert group["type"] == "count" and group["value"] == {"min": 3} and len(group["filters"]) == 4
        assert ledger.priced[0]["relaxed"] is True


def test_roll_sensitive_unique_goes_to_trade_only_with_include_rares():
    trade, http = _trade()
    eye = {"name": "Watcher's Eye, Prismatic Jewel", "base": "Prismatic Jewel", "rarity": "UNIQUE",
           "explicits": ["+15% to Critical Strike Multiplier while affected by Hatred"]}
    cheap = _build(trade, _equipped(("Jewel 1", eye)))["priced"][0]
    assert cheap["chaos"] == 40 and cheap["priceBasis"] == "cheapest roll" and not _posts(http)
    traded = _build(trade, _equipped(("Jewel 1", eye)), include=True)["priced"][0]
    assert traded["kind"] == "unique" and traded["chaos"] == 215 and _posts(http)[0]["query"]["name"] == "Watcher's Eye"


def test_foulborn_unique_uses_the_plain_name_and_the_foulborn_filter():
    trade, http = _trade()
    foulborn = {**KAOM, "name": "Foulborn Kaom's Heart, Glorious Plate"}
    entry = _build(trade, _equipped(("Body Armour", foulborn)))["priced"][0]
    assert entry["chaos"] == 80 and entry["mutated"] is True and entry["name"] == "Foulborn Kaom's Heart"
    traded = _build(trade, _equipped(("Body Armour", foulborn)), include=True)["priced"][0]
    query = _posts(http)[0]["query"]
    assert query["name"] == "Kaom's Heart" and query["filters"]["misc_filters"]["filters"]["foulborn_item"] == {"option": "true"}
    assert traded["mutated"] is True and traded["kind"] == "unique"


def test_anoint_oils_and_tattoos_are_priced():
    trade, _ = _trade()
    amulet = {"name": "Doom Choker, Onyx Amulet", "base": "Onyx Amulet", "rarity": "RARE", "type": "Amulet",
              "enchants": ["Allocates Constitution (enchant)"]}
    items = _equipped(("Amulet", amulet))
    assert prices_build.amulet_anoints(items) == [("Amulet", "Constitution")]
    recipe = prices_build.anoint_recipe({"anoints": [{"name": "Constitution", "oils": ["GoldenOil", "GoldenOil", "SilverOil"]}]}, "constitution")
    assert recipe == ["Golden Oil", "Golden Oil", "Silver Oil"]
    names = prices_build.override_names({"overrides": [{"name": "Tattoo of the Ramako Scout", "count": 2}, "Runegraft of the Warp", {"name": "Odd Thing"}]})
    result = _build(trade, items, anoint_recipes={"Constitution": recipe}, overrides=names)
    priced = {entry["name"]: entry for entry in result["priced"]}
    assert priced["Allocates Constitution"]["chaos"] == 70 and priced["Allocates Constitution"]["kind"] == "anoint"
    assert priced["Tattoo of the Ramako Scout"]["chaos"] == 10 and priced["Tattoo of the Ramako Scout"]["count"] == 2
    assert priced["Runegraft of the Warp"]["kind"] == "runegraft" and result["byKind"]["anoint"] == 70
    assert {entry["name"]: entry["kind"] for entry in result["unpriced"]} == {"Doom Choker": "rare", "Odd Thing": "tattoo"}


def test_one_failed_overview_never_aborts_the_estimate():
    trade, _ = _trade({ECONOMY + "stash/current/item/overview?type=UniqueArmour": net.NetError("poe.ninja down")})
    result = _build(trade, _equipped(("Body Armour", KAOM)), ARC)
    assert [entry["kind"] for entry in result["priced"]] == ["gem"] and "UniqueArmour" in result["warning"]
    assert result["complete"] is False and result["coverage"]["excludedKinds"] == ["unique"]
    broken = _build(trade, {}, {"groups": [{"label": "x", "gems": [{"name": "Arc", "level": "high"}]}]})
    assert "gem prices are unavailable" in broken["warning"] and broken["coverage"]["excludedKinds"] == ["gem"]


def test_stale_overview_survives_a_failed_refresh():
    clock = FakeClock()
    http = FakeHTTP(dict(NINJA_ROUTES))
    ninja = prices.Ninja(request=http, clock=clock)
    assert ninja.lookup(["Kaom's Heart"], "Covens")["Kaom's Heart"][0]["chaos"] == 80
    clock.now += 7200
    for route in list(http.routes):
        http.routes[route] = net.NetError("offline")
    assert ninja.lookup(["Kaom's Heart"], "Covens")["Kaom's Heart"][0]["chaos"] == 80


def test_swap_and_hidden_graft_slots_are_outside_the_total():
    trade, _ = _trade()
    bow = {"name": "Voltaxic Rift, Spine Bow", "base": "Spine Bow", "rarity": "UNIQUE", "sockets": "B-B-B-B-B-B"}
    graft = {"name": "Battered Graft", "base": "Battered Graft", "rarity": "NORMAL", "type": "Graft"}
    items = _equipped(("Body Armour", KAOM), ("Weapon 1 Swap", bow), ("Graft 1", graft, {"shown": False}))
    result = _build(trade, items)
    assert result["total"]["chaos"] == 80 and [entry["for"] for entry in result["priced"]] == ["Body Armour"]
    assert result["excludedSlots"]["total"]["chaos"] == 300 and result["excludedSlots"]["unpriced"][0]["for"] == "Graft 1"
    assert result["coverage"] == {"priced": 1, "unpriced": 0, "excludedKinds": []} and result["complete"] is True


def test_gems_honour_count_and_flag_approximate_levels():
    trade, _ = _trade()
    (gem,) = _build(trade, {}, ARC)["priced"]
    assert gem["chaos"] == 200 and gem["count"] == 2 and gem["approximate"] is True and gem["matchedVariant"] == "20/20"


def test_ruthless_is_refused_and_private_leagues_are_searchable():
    trade, _ = _trade()
    with pytest.raises(ValueError, match="Ruthless"):
        prices_build.price_build(trade.ninja, trade, {}, {}, "Ruthless Covens", False, 6)
    name, warning = trade.ninja.resolve_league_or_unverified("My League (PL12345)")
    assert name == "My League (PL12345)" and "private league" in warning
    divine, chaos = trade.search("Ruthless Covens", base="Vaal Regalia")["listings"]
    assert divine["chaos"] is None and chaos["chaos"] == 30


def test_level_required_is_kept_only_when_poe_ninja_sends_it():
    rows = {"lines": [{"name": "Kaom's Heart", "chaosValue": 80, "levelRequired": 68}, {"name": "Kaom's Heart", "chaosValue": 90}]}
    trade, _ = _trade({ECONOMY + "stash/current/item/overview?type=UniqueArmour": rows})
    first, second = trade.ninja.lookup(["Kaom's Heart"], "Covens")["Kaom's Heart"]
    assert first["levelRequired"] == 68 and "levelRequired" not in second


def test_price_check_reports_not_found_with_an_item_type_hint(monkeypatch):
    _trade(monkeypatch=monkeypatch)
    result = toolset_prices._price_check(["Kaom's Heart", "Nope Item"], None, {})
    assert result["notFound"] == ["Nope Item"] and "item_type" in result["hint"] and result["pricedAt"].endswith("+00:00")
    assert "hint" not in toolset_prices._price_check(["Nope Item"], None, {"item_type": "SkillGem"})


def test_item_text_combines_with_listing_filters_and_trims_mods(monkeypatch):
    _, http = _trade(monkeypatch=monkeypatch)
    query = {"base": None, "rarity": "rare", "price_max": 5, "price_currency": "divine", "online": False,
             "corrupted": False, "category": "accessory.ring"}
    result = toolset_prices._trade_search(None, prices_build.rare_text(RING), query, [], 0.1, 10, False)
    body = _posts(http)[0]["query"]
    assert body["status"] == {"option": "any"} and body["filters"]["trade_filters"]["filters"]["price"] == {"max": 5, "option": "divine"}
    assert body["filters"]["type_filters"]["filters"] == {"rarity": {"option": "rare"}, "category": {"option": "accessory.ring"}}
    assert body["filters"]["misc_filters"]["filters"] == {"corrupted": {"option": "false"}}
    listing = result["listings"][0]
    assert "mods" not in listing and listing["links"] == 2 and listing["influences"] == [] and result["pricedAt"]
    with pytest.raises(ValueError, match="cannot be combined"):
        toolset_prices._trade_search(None, prices_build.rare_text(RING), {"name": "Doom Loop"}, [], 0.1, 10)


def test_pseudo_names_resolve_from_the_stat_list_with_ranges(monkeypatch):
    _, http = _trade(monkeypatch=monkeypatch)
    mods = [toolset_prices.ModRequest(text="+40 total maximum Life", category="pseudo")]
    query = {"base": "Gold Ring", "pseudo": {"total to cold resistance": {"min": 30, "max": 60}, "life": 50}}
    toolset_prices._trade_search(None, None, query, mods, 0.1, 10)
    assert _filters(_posts(http)[0]) == [
        {"id": "pseudo.pseudo_total_life", "value": {"min": 40.0}},
        {"id": COLD, "value": {"min": 30, "max": 60}},
        {"id": "pseudo.pseudo_total_life", "value": {"min": 50}},
    ]
    with pytest.raises(ValueError, match="Unknown pseudo"):
        toolset_prices._trade_search(None, None, {"pseudo": {"luck": 5}}, [], 0.1, 10)


def test_rank_stat_compares_listings_in_one_engine_call(monkeypatch):
    _trade(monkeypatch=monkeypatch)
    calls = []

    async def fake_run(method, **args):
        calls.append((method, args))
        return {"stat": "Life", "results": [{"index": 2, "statDelta": 30}, {"index": 1, "statDelta": 10}]}

    monkeypatch.setattr(toolset_prices, "run", fake_run)
    query = {"base": "Vaal Regalia"}
    result = asyncio.run(toolset_prices._rank(toolset_prices._trade_search(None, None, query, [], 0.1, 10), "Life", "Body Armour"))
    first, second = result["listings"]
    assert len(calls) == 1 and calls[0][0] == "calc_compare_items" and len(calls[0][1]["candidates"]) == 2
    assert first["statDeltaPerDivine"] == 5.0 and second["statDeltaPerDivine"] == 200.0 and result["rankedBy"] == "Life"


def test_price_build_tool_reads_item_set_anoints_and_tattoos(monkeypatch):
    _trade(monkeypatch=monkeypatch)
    amulet = {"name": "Doom Choker, Onyx Amulet", "base": "Onyx Amulet", "rarity": "RARE", "type": "Amulet",
              "enchants": ["Allocates Constitution (enchant)"]}
    replies = {
        "items_list": {"equipped": [{"slot": "Amulet", "item": amulet}]},
        "skills_list": {"groups": []},
        "build_item_set_read": {"name": "AG", "items": [{**KAOM, "slot": "Body Armour"}]},
        "data_search_anoints": {"anoints": [{"name": "Constitution", "oils": ["GoldenOil", "SilverOil"]}]},
        "tree_allocated": {"overrides": [{"name": "Tattoo of the Ramako Scout"}]},
    }

    async def fake_run(method, **args):
        return replies[method]

    monkeypatch.setattr(toolset_prices, "run", fake_run)
    result = json.loads(asyncio.run(toolset_prices.price_build(item_set="AG")))
    assert {entry["for"]: entry["chaos"] for entry in result["priced"]} == {"AG: Body Armour": 80, "Amulet": 40, "Passive tree": 5}
    del replies["build_item_set_read"]
    missing = json.loads(asyncio.run(toolset_prices.price_build(item_set="AG")))
    assert "Item set 'AG' was not priced" in missing["warning"] and missing["total"]["chaos"] == 45
