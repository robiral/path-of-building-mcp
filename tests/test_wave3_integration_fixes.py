"""Wave 3 integration regressions: loadout pricing shape, armour vs weapon local trade stats, uniques with many
poe.ninja variants, bandit and pantheon kept by character import, and natural camelCase what_if arguments."""

from __future__ import annotations

import asyncio
import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from price_fakes import FETCH, SEARCH, STATS, trade_with

from conftest import requires_pob
from pob_mcp import prices_build, toolset_build, toolset_calc_data, toolset_prices
from pob_mcp.prices_items import local_base, local_scope, parse_item_text
from test_server import call, session

JEWEL_ROUTE = "/poe1/api/economy/stash/current/item/overview?type=UniqueJewel"
TRADE_ROUTES = {"/api/trade/search/": SEARCH, "/api/trade/fetch/": FETCH}
LOCAL_PAIRS = {
    "accuracy": "+# to Accuracy Rating",
    "attack_speed": "#% increased Attack Speed",
    "leech": "#% of Physical Attack Damage Leeched as Life",
    "es": "+# to maximum Energy Shield",
    "armour": "#% increased Armour",
    "evasion": "+# to Evasion Rating",
    "ward": "+# to Ward",
    "block": "+#% Chance to Block",
}
MOD_LINES = {
    "accuracy": "+300 to Accuracy Rating",
    "attack_speed": "10% increased Attack Speed",
    "leech": "0.5% of Physical Attack Damage Leeched as Life",
    "es": "+50 to maximum Energy Shield",
    "armour": "80% increased Armour",
    "evasion": "+120 to Evasion Rating",
    "ward": "+40 to Ward",
    "block": "+5% Chance to Block",
}
DEFENCES = ("es", "armour", "evasion", "ward", "block")


def engine_test(fn):
    return pytest.mark.engine(requires_pob(fn))


def _stats() -> dict:
    entries = [entry for key, text in LOCAL_PAIRS.items() for entry in (
        {"id": f"explicit.{key}_global", "text": text}, {"id": f"explicit.{key}_local", "text": text + " (Local)"})]
    explicit = {"id": "explicit", "entries": STATS["result"][0]["entries"] + entries}
    return {"result": [explicit, *STATS["result"][1:]]}


def _trade(monkeypatch=None, routes: dict | None = None):
    trade, http, _ = trade_with({"/api/trade/data/stats": _stats(), **TRADE_ROUTES, **(routes or {})})
    if monkeypatch is not None:
        monkeypatch.setattr(toolset_prices, "_trade", trade)
        monkeypatch.setattr(toolset_prices, "_ninja", trade.ninja)
    return trade, http


def _posted_ids(http) -> list[set[str]]:
    bodies = [json.loads(entry["data"]) for entry in http.calls if entry["data"] is not None]
    return [{f["id"] for f in body["query"]["stats"][0]["filters"]} for body in bodies]


def _expected(base_kind: str, key: str) -> str:
    local = base_kind == "weapon" or (base_kind == "armour" and key in DEFENCES)
    return f"explicit.{key}_{'local' if local else 'global'}"


def test_read_build_normalises_the_lua_loadout_lists(monkeypatch):
    kaom = {"name": "Kaom's Heart, Glorious Plate", "rarity": "UNIQUE", "slot": "Body Armour"}
    group = {"index": 1, "gems": [{"name": "Arc", "level": 20}]}

    async def fake_run(method, **args):
        return {"loadout": "Gear", "items": [kaom, "junk"], "skills": [group, None]}

    monkeypatch.setattr(toolset_prices, "run", fake_run)
    items, skills, name = asyncio.run(toolset_prices._read_build("Gear"))
    assert items == {"equipped": [{"slot": "Body Armour", "item": kaom}]}
    assert skills == {"groups": [group]} and name == "Gear"


@engine_test
def test_price_build_prices_an_inactive_loadout_without_touching_history(monkeypatch):
    _trade(monkeypatch)

    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        await call(client, "add_skill_group", gems=["Arc"], set_main=True)
        await call(client, "manage_loadouts", action="create", name="Gear")
        await call(client, "equip_unique", name="Kaom's Heart")
        await call(client, "manage_loadouts", action="create", name="Naked", blank=True)
        before = await call(client, "history")
        gear = await call(client, "price_build", loadout="Gear")
        return before, gear, await call(client, "history"), await call(client, "manage_loadouts")

    before, gear, after, listing = session(scenario)
    assert gear["loadout"] == "Gear" and gear["total"]["chaos"] == 180.0
    assert {entry["name"]: entry["chaos"] for entry in gear["priced"]} == {"Kaom's Heart": 80, "Arc": 100}
    assert before == after
    assert [entry["name"] for entry in listing["loadouts"] if entry["active"]] == ["Naked"]


@pytest.mark.parametrize(("base", "scope"), [
    ("Sorcerer Gloves", "armour"), ("Vaal Regalia", "armour"), ("Hubris Circlet", "armour"), ("Two-Toned Boots", "armour"),
    ("Titanium Spirit Shield", "armour"), ("Glorious Plate", "armour"), ("Body Armours", "armour"), ("Gloves", "armour"),
    ("Siege Axe", "weapon"), ("Jewelled Foil", "weapon"), ("Spine Bow", "weapon"), ("Void Sceptre", "weapon"),
    ("Gold Ring", None), ("Stygian Vise", None), ("Leather Belt", None), ("Cobalt Jewel", None), ("Divine Life Flask", None),
    ("", None), (None, None),
])
def test_local_scope_separates_armour_from_weapons(base, scope):
    assert local_scope(base) == scope
    assert local_base(base) is (scope is not None)


@pytest.mark.parametrize("key", list(LOCAL_PAIRS))
@pytest.mark.parametrize(("base", "kind"), [("Sorcerer Gloves", "armour"), ("Titanium Spirit Shield", "armour"),
                                            ("Jewelled Foil", "weapon"), ("Gold Ring", "jewellery")])
def test_trade_search_mods_use_local_stats_only_where_they_apply(monkeypatch, base, kind, key):
    _trade(monkeypatch)
    mod = toolset_prices.ModRequest(text=MOD_LINES[key])
    ((stat_id, _, _),), unmatched = toolset_prices._mod_stats([mod], base)
    assert stat_id == _expected(kind, key) and unmatched == []


@pytest.mark.parametrize(("base", "local", "key", "stat"), [
    ("Sorcerer Gloves", True, "accuracy", "explicit.accuracy_local"),
    ("Sorcerer Gloves", False, "es", "explicit.es_global"),
    ("Jewelled Foil", False, "attack_speed", "explicit.attack_speed_global"),
    ("Gold Ring", True, "attack_speed", "explicit.attack_speed_local"),
])
def test_explicit_mod_request_local_overrides_the_base(monkeypatch, base, local, key, stat):
    _trade(monkeypatch)
    mod = toolset_prices.ModRequest(text=MOD_LINES[key], local=local)
    assert toolset_prices._mod_stats([mod], base)[0][0][0] == stat


def test_trade_search_end_to_end_sends_global_accuracy_for_gloves(monkeypatch):
    _, http = _trade(monkeypatch)
    mods = [toolset_prices.ModRequest(text=MOD_LINES["accuracy"]), toolset_prices.ModRequest(text=MOD_LINES["es"])]
    query = {"base": "Sorcerer Gloves", "name": None, "pseudo": None, "item_level_min": None, "links_min": None}
    toolset_prices._trade_search(None, None, query, mods, 0.1, 10)
    assert _posted_ids(http) == [{"explicit.accuracy_global", "explicit.es_local"}]


@pytest.mark.parametrize(("base", "kind"), [("Sorcerer Gloves", "armour"), ("Jewelled Foil", "weapon")])
def test_search_item_text_and_rare_pricing_pick_the_scope_from_the_base(base, kind):
    trade, http = _trade()
    explicits = [MOD_LINES[key] for key in LOCAL_PAIRS]
    text = "\n".join(["Rarity: RARE", "Corpse Grip", base, *explicits])
    assert parse_item_text(text)["localScope"] == kind and parse_item_text(text)["local"] is True
    trade.search_item_text("Covens", text)
    rare = {"name": f"Corpse Grip, {base}", "base": base, "rarity": "RARE", "explicits": explicits}
    prices_build.price_build(trade.ninja, trade, {"equipped": [{"slot": "Gloves", "item": rare}]}, {}, None, True, 6)
    expected = {_expected(kind, key) for key in LOCAL_PAIRS}
    assert _posted_ids(http) == [expected, expected]


def test_unique_with_more_than_fifty_variants_matches_every_variant():
    lines = [{"name": "Watcher's Eye", "variant": f"Aura{i:02d}", "chaosValue": 10 + i, "listingCount": 20} for i in range(60)]
    trade, _ = _trade(routes={JEWEL_ROUTE: {"lines": lines}})
    assert len(trade.ninja.lookup(["Watcher's Eye"], "Covens", limit=None)["Watcher's Eye"]) == 60
    assert len(trade.ninja.lookup(["Watcher's Eye"], "Covens")["Watcher's Eye"]) == 8
    eye = {"name": "Watcher's Eye, Prismatic Jewel", "base": "Prismatic Jewel", "rarity": "UNIQUE",
           "explicits": ["+20% to Critical Strike Multiplier while affected by Aura57"]}
    result = prices_build.price_build(trade.ninja, trade, {"equipped": [{"slot": "Jewel 1", "item": eye}]}, {}, None, False, 6)
    assert result["priced"][0]["variant"] == "Aura57" and result["total"]["chaos"] == 67.0
    assert result["unpriced"] == [] and "uncertainRange" not in result


def test_character_data_keeps_the_builds_quest_choices():
    build = {"className": "Witch", "level": 90, "bandit": "Alira", "pantheonMajorGod": "Lunaris", "pantheonMinorGod": "None"}
    _, window = toolset_build._character_data(None, {"hashes": [1, 2]}, build)
    assert (window["passives"]["bandit_choice"], window["passives"]["pantheon_major"]) == ("Alira", "Lunaris")
    oauth = {"passives": {"hashes": [1], "bandit_choice": "Oak", "pantheon_minor": "Abberath"}}
    _, kept = toolset_build._character_data(None, oauth, build)
    assert kept["passives"]["bandit_choice"] == "Oak" and kept["passives"]["pantheon_minor"] == "Abberath"
    assert kept["passives"]["pantheon_major"] == "Lunaris" and "pantheon_major" not in oauth["passives"]


@engine_test
def test_import_character_json_preserves_bandit_and_pantheon():
    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90, bandit="Alira")
        await call(client, "set_character", pantheon_major="Lunaris", pantheon_minor="Abberath")
        await call(client, "allocate_passives", nodes=["Arcane Potency"])
        passives = await call(client, "allocated_passives", detail=True)
        hashes = sorted(node["id"] for key in ("Normal", "Notable", "Keystone") for node in passives[key])
        loaded = await call(client, "load_build", source=(await call(client, "export_build"))["code"])
        return loaded, await call(client, "import_character_json", passives_json={"hashes": hashes})

    loaded, info = session(scenario)
    for result in (loaded, info):
        assert (result["bandit"], result["pantheonMajorGod"], result["pantheonMinorGod"]) == ("Alira", "Lunaris", "Abberath")


@pytest.mark.parametrize(("tool", "args", "expected"), [
    ("remove_item", {"itemId": 3, "keepInInventory": True}, {"id": 3, "keepInInventory": True}),
    ("remove_item", {"item_id": 3}, {"id": 3}),
    ("remove_item", {"id": 3}, {"id": 3}),
    ("add_skill_group", {"gems": ["Arc"], "includeInFullDps": True}, {"gems": ["Arc"], "includeInFullDPS": True}),
    ("set_character", {"pantheonMajor": "Lunaris", "pantheonMinorGod": "Abberath"},
     {"pantheonMajorGod": "Lunaris", "pantheonMinorGod": "Abberath"}),
])
def test_what_if_accepts_natural_camel_case_aliases(tool, args, expected):
    assert toolset_calc_data._what_if_operation(1, {"tool": tool, "args": args})["args"] == expected


@pytest.mark.parametrize(("tool", "key"), [("remove_item", "itemID"), ("remove_item", "item"), ("set_character", "pantheon"),
                                           ("equip_unique", "extraMods"), ("add_skill_group", "includeInFullDpsx")])
def test_what_if_still_rejects_unknown_keys(tool, key):
    with pytest.raises(ToolError, match=rf"has no argument '{key}'\. Allowed: "):
        toolset_calc_data._what_if_operation(1, {"tool": tool, "args": {key: 1}})


def test_every_what_if_parameter_has_a_natural_camel_alias():
    for tool in toolset_calc_data.WHAT_IF_TOOLS:
        keys = toolset_calc_data.what_if_keys(tool)
        for param in toolset_calc_data.what_if_params(tool):
            natural = toolset_calc_data._natural_camel(param)
            assert keys[param] == toolset_calc_data._camel(param)
            if natural in toolset_calc_data.REJECTED_ALIASES:
                assert natural not in keys
            else:
                assert natural in keys and keys[natural] == keys[param], (tool, natural)
