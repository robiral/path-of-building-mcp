"""Cross-wave seams: what_if allow-list parity and argument mapping, imbued supports in coverage, beastcraft
legality, Animate Guardian item sets through audit and pricing, tattoo pricing, PoB-ranked trade listings and
empty-query poedb listings, driven through the MCP surface."""

from __future__ import annotations

import asyncio
import inspect
import re
import time

import pytest
from price_fakes import FETCH, SEARCH, trade_with

from conftest import requires_pob
from pob_mcp import app, toolset_calc_data, toolset_prices
from pob_mcp.paths import PACKAGE_DIR
from pob_mcp.prices_ninja import LEAGUE_ENV
from pob_mcp.server import server
from test_server import call, session

CONSTRICTION_LINE = "Supported Skills cannot be Supported by other Supports"
AG_ON_PLAYER_SET = "Animate Guardian equips the player's own item set"
ECONOMY = "/poe1/api/economy/"
STRENGTH_NODE = "31875"
TATTOO = "Tattoo of the Kitava Rebel"
POEDB_INDEX = [
    {"label": "Arc", "desc": "Gem", "value": "Arc"},
    {"label": "Arcane Surge", "desc": "Gem", "value": "Arcane_Surge"},
    {"label": "Constitution", "desc": "Passive", "value": "Constitution"},
]

def _lua_what_if_methods() -> set[str]:
    text = (PACKAGE_DIR / "lua" / "api" / "calc.lua").read_text(encoding="utf-8")
    block = re.search(r"local WHAT_IF_METHODS = \{(.*?)\n\}", text, re.S).group(1)
    return set(re.findall(r"(\w+) = true", block))


def _sentinel(tool: str, param: str) -> object:
    field = server._tool_manager.get_tool(tool).parameters["properties"][param]
    schema = field.get("anyOf", [field])[0]
    marker = f"<{param}>"
    return {"array": [marker], "object": {param: marker}, "integer": 2, "number": 0.75,
            "boolean": True, "string": marker}[schema["type"]]


def _engine_args(tool: str, args: dict, monkeypatch) -> dict:
    """The engine arguments a direct MCP call of ``tool`` sends, captured instead of reaching the engine."""
    fn = server._tool_manager.get_tool(tool).fn
    seen: dict = {}

    async def fake_run_text(method, **kwargs):
        seen.update(method=method, args={k: v for k, v in kwargs.items() if v is not None})
        return "{}"

    monkeypatch.setattr(inspect.getmodule(fn), "run_text", fake_run_text)
    asyncio.run(fn(**args))
    return seen


def _what_if_args(tool: str, args: dict, monkeypatch) -> dict:
    """The engine operation the what_if tool sends for one ``tool`` step."""
    seen: dict = {}

    async def fake_run_text(method, **kwargs):
        seen.update(kwargs["operations"][0])
        return "{}"

    monkeypatch.setattr(toolset_calc_data, "run_text", fake_run_text)
    asyncio.run(toolset_calc_data.what_if(operations=[{"tool": tool, "args": args}]))
    return seen


def test_python_what_if_tools_equal_the_lua_allow_list():
    assert set(toolset_calc_data.WHAT_IF_TOOLS.values()) == _lua_what_if_methods()
    assert len(set(toolset_calc_data.WHAT_IF_TOOLS.values())) == len(toolset_calc_data.WHAT_IF_TOOLS)


@pytest.mark.parametrize("tool", sorted(toolset_calc_data.WHAT_IF_TOOLS))
def test_what_if_sends_the_engine_arguments_the_tool_sends(tool, monkeypatch):
    params = toolset_calc_data.what_if_params(tool)
    args = {param: _sentinel(tool, param) for param in params}
    direct = _engine_args(tool, args, monkeypatch)
    via = _what_if_args(tool, args, monkeypatch)
    assert via["method"] == direct["method"] == toolset_calc_data.WHAT_IF_TOOLS[tool]
    assert via["args"] == direct["args"]


def test_what_if_preserves_omitted_weapon_swap_default(monkeypatch):
    assert _what_if_args("weapon_swap", {}, monkeypatch) == _engine_args("weapon_swap", {}, monkeypatch)


def test_item_id_reaches_the_engine_as_id_for_every_tool(monkeypatch):
    via = _what_if_args("minion_item_set", {"action": "equip", "name": "Guardian", "itemId": 7}, monkeypatch)
    assert via["args"] == {"action": "equip", "name": "Guardian", "id": 7}
    assert _engine_args("minion_item_set", {"action": "equip", "name": "Guardian", "item_id": 7}, monkeypatch)["args"] == via["args"]
    camel = _what_if_args("modify_item", {"itemId": 7, "quality": 20}, monkeypatch)
    assert camel["args"] == {"id": 7, "quality": 20}


def test_item_set_entries_use_the_set_title_and_skip_priced_items(monkeypatch):
    jewel = {"id": 5, "name": "Cobalt Jewel", "rarity": "RARE"}
    replies = {"itemSet": {"id": 3, "title": "Guardian"},
               "items": [{"id": 9, "name": "Kaom's Heart, Glorious Plate", "slot": "Body Armour"}, {**jewel, "slot": "Jewel 1"}]}

    async def fake_run(method, **args):
        assert method == "build_item_set_read" and args == {"name": "3"}
        return replies

    monkeypatch.setattr(toolset_prices, "run", fake_run)
    entries = asyncio.run(toolset_prices._item_set_entries("3", [], [{"slot": "Jewel 1", "item": jewel}]))
    assert [entry["slot"] for entry in entries] == ["Guardian: Body Armour"]


def _trade(monkeypatch, routes: dict | None = None):
    monkeypatch.delenv(LEAGUE_ENV, raising=False)
    trade, http, _ = trade_with({"/api/trade/search/": SEARCH, "/api/trade/fetch/": FETCH, **(routes or {})})
    monkeypatch.setattr(toolset_prices, "_trade", trade)
    monkeypatch.setattr(toolset_prices, "_ninja", trade.ninja)
    return http


@pytest.mark.engine
@requires_pob
def test_engine_what_if_methods_match_python():
    async def scenario(client):
        return await app.run("calc_what_if_methods")

    assert set(session(scenario)["methods"]) == set(toolset_calc_data.WHAT_IF_TOOLS.values())


@pytest.mark.engine
@requires_pob
def test_animate_guardian_set_clears_the_audit_and_is_priced(monkeypatch):
    _trade(monkeypatch, {ECONOMY + "stash/current/item/overview?type=UniqueArmour": {"lines": [
        {"name": "Kaom's Heart", "baseType": "Glorious Plate", "chaosValue": 80, "listingCount": 400},
        {"name": "Leer Cast", "baseType": "Festival Mask", "chaosValue": 30, "listingCount": 400}]}})

    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        await call(client, "add_skill_group", gems=["Animate Guardian"], set_main=True)
        await call(client, "equip_unique", name="Leer Cast")
        helmet = next(entry["item"]["id"] for entry in (await call(client, "list_items"))["equipped"] if entry["slot"] == "Helmet")
        before = await call(client, "build_audit")
        created = await call(client, "minion_item_set", action="create", name="Guardian", unique="Kaom's Heart", group=1)
        shared = await call(client, "minion_item_set", action="equip", name="Guardian", item_id=helmet)
        after = await call(client, "build_audit")
        priced = await call(client, "price_build", item_set="guardian")
        return before, created, shared, after, priced

    before, created, shared, after, priced = session(scenario)
    assert any(AG_ON_PLAYER_SET in entry["issue"] for entry in before["fix"])
    assert created["assigned"] == ["Animate Guardian"] and created["equippedSlot"] == "Body Armour"
    assert shared["equippedSlot"] == "Helmet"
    assert not any(AG_ON_PLAYER_SET in entry["issue"] for entry in after["fix"] + after["consider"])
    chaos = {entry["for"]: entry["chaos"] for entry in priced["priced"]}
    assert chaos.get("Guardian: Body Armour") == 80 and chaos.get("Helmet") == 30 and "Guardian: Helmet" not in chaos


@pytest.mark.engine
@requires_pob
def test_tattoo_and_runegraft_overrides_are_ranked_and_priced(monkeypatch):
    http = _trade(monkeypatch, {ECONOMY + "exchange/current/overview?type=Tattoo": {
        "core": {"primary": "chaos"}, "lines": [{"id": "t", "primaryValue": 5}], "items": [{"id": "t", "name": TATTOO}]}})

    async def scenario(client):
        await call(client, "new_build", class_name="Marauder", ascendancy="Juggernaut", level=90)
        await call(client, "allocate_passives", nodes=[STRENGTH_NODE])
        await call(client, "set_tattoo", node=STRENGTH_NODE, tattoo=TATTOO)
        mastery = (await call(client, "search_passives", query="Life Mastery", node_type="mastery", limit=1))["nodes"][0]
        await call(client, "set_mastery", node=str(mastery["id"]), effect="1")
        graft = (await call(client, "search_tattoos", node=str(mastery["id"]), kind="runegraft", limit=1))["tattoos"][0]
        http.routes[ECONOMY + "exchange/current/overview?type=Runegraft"] = {
            "core": {"primary": "chaos"}, "lines": [{"id": "g", "primaryValue": 20}], "items": [{"id": "g", "name": graft["name"]}]}
        await call(client, "set_tattoo", node=str(mastery["id"]), tattoo=graft["name"])
        allocated = await call(client, "allocated_passives")
        ranked = await call(client, "rank_tattoos", stat="Life", limit=3, time_limit_seconds=30)
        priced = await call(client, "price_build")
        return graft["name"], allocated, ranked, priced

    graft, allocated, ranked, priced = session(scenario)
    assert {entry["tattoo"] for entry in allocated["overrides"]} == {TATTOO, graft}
    assert isinstance(ranked, dict) and "error" not in ranked
    tree = [entry for entry in priced["priced"] if entry["for"] == "Passive tree"]
    assert sum(entry["chaos"] for entry in tree) == 25


@pytest.mark.engine
@requires_pob
def test_pantheon_aspect_beastcraft_is_legal():
    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        return await call(client, "craft_rare", base="Vaal Regalia", mods=["maximum Life", "beastcraft: Aspect of Arakaali"])

    crafted = session(scenario)
    assert any(pick["source"] == "beastcraft" for pick in crafted["picks"])
    assert crafted["craftCheck"]["legal"] is True
    assert {"affixType": "Suffix", "group": "GrantsArakaaliAspect", "sources": ["beastcraft"]} in crafted["craftCheck"]["affixes"]


@pytest.mark.engine
@requires_pob
def test_imbued_constriction_is_scanned_by_build_coverage():
    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        await call(client, "add_skill_group", gems=["Arc", "Controlled Destruction"], slot="Body Armour",
                   imbued_support="Constriction", set_main=True)
        return await call(client, "unsupported_mechanics", scope="build", query=CONSTRICTION_LINE, limit=5)

    findings = session(scenario)["findings"]
    assert [(f["kind"], f["name"]) for f in findings] == [("gem", "Constriction")]
    assert findings[0]["model"]["outsideCalc"]["category"] == "applied elsewhere"


@pytest.mark.engine
@requires_pob
def test_trade_search_ranks_listings_with_pob(monkeypatch):
    _trade(monkeypatch)

    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        return await call(client, "trade_search", base="Vaal Regalia", rank_stat="TotalEHP", slot="Body Armour")

    result = session(scenario)
    assert result["rankedBy"] == "TotalEHP"
    assert len(result["listings"]) == 2
    for listing in result["listings"]:
        assert isinstance(listing["statDelta"], (int, float)) and listing["statDelta"] > 0
        assert listing["statDeltaPerDivine"] == round(listing["statDelta"] / listing["divine"], 3)


@pytest.mark.engine
@requires_pob
def test_poedb_search_lists_a_category_through_mcp(monkeypatch):
    monkeypatch.setattr(toolset_calc_data._poedb, "_index", POEDB_INDEX)
    monkeypatch.setattr(toolset_calc_data._poedb, "_index_time", time.time())

    async def scenario(client):
        return (await call(client, "poedb_search", query="", category="Gem"),
                await call(client, "poedb_search", category="Passive"))

    gems, passives = session(scenario)
    assert [hit["title"] for hit in gems["results"]] == ["Arc", "Arcane Surge"]
    assert [hit["title"] for hit in passives["results"]] == ["Constitution"]
