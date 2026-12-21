"""Price tools through the MCP surface, with poe.ninja and the trade site faked behind the real clients."""

from __future__ import annotations

import copy
import json

import pytest

from conftest import requires_pob
from pob_mcp import toolset_prices
from price_fakes import FETCH, SEARCH, SECRET_ACCOUNT, SECRET_WHISPER, trade_with
from test_server import call, call_error, session

pytestmark = [pytest.mark.engine, requires_pob]

RARE_RING = "Rarity: RARE\nDoom Loop\nGold Ring\nImplicits: 0\n+40 to maximum Life\n{crafted}+20 to Intelligence\n+30% to Fire Resistance"
SIX_LINK_BOW = "Rarity: UNIQUE\nVoltaxic Rift\nSpine Bow\nSockets: B-B-B-B-B-B"
LIFE = "explicit.stat_3299347043"
CRAFTED_INT = "crafted.stat_328541901"


@pytest.fixture()
def fakes(monkeypatch):
    def install(fetch=FETCH):
        trade, http, _ = trade_with({"/api/trade/search/": SEARCH, "/api/trade/fetch/": fetch})
        monkeypatch.setattr(toolset_prices, "_trade", trade)
        monkeypatch.setattr(toolset_prices, "_ninja", trade.ninja)
        return http

    return install


def _posts(http) -> list[dict]:
    return [json.loads(entry["data"]) for entry in http.calls if entry["data"] is not None]


def _filters(body: dict) -> list[dict]:
    return body["query"]["stats"][0]["filters"]


async def _gear_up(client):
    await call(client, "new_build", class_name="Witch", level=90)
    await call(client, "add_skill_group", gems=["Arc", "Arcane Surge"], set_main=True)
    await call(client, "equip_unique", name="Kaom's Heart")


def _by_slot(result: dict, key: str) -> dict:
    return {entry["for"]: entry for entry in result[key]}


def test_price_build_prices_uniques_gems_links_and_rares(fakes):
    http = fakes()

    async def scenario(client):
        await _gear_up(client)
        await call(client, "equip_item", text=SIX_LINK_BOW, slot="Weapon 1")
        await call(client, "equip_item", text=RARE_RING, slot="Ring 1")
        await call(client, "equip_item", text="Rarity: NORMAL\nIron Ring", slot="Ring 2")
        return await call(client, "price_build"), await call(client, "price_build", include_rares=True)

    without, priced = session(scenario)
    assert without["league"] == "Covens" and without["chaosPerDivine"] == 200 and without["pricedAt"].endswith("+00:00")
    items = _by_slot(without, "priced")
    assert items["Body Armour"]["name"] == "Kaom's Heart" and items["Body Armour"]["chaos"] == 80
    assert items["Weapon 1"]["chaos"] == 300 and items["Weapon 1"]["links"] == 6
    gems = {entry["name"]: entry for entry in without["priced"] if entry["kind"] == "gem"}
    assert gems["Arc"]["chaos"] == 100 and "matchedVariant" not in gems["Arc"]
    assert gems["Arcane Surge Support"]["chaos"] == 5 and gems["Arcane Surge Support"]["matchedVariant"] == "20"
    skipped = _by_slot(without, "unpriced")
    assert "include_rares" in skipped["Ring 1"]["reason"] and "normal" in skipped["Ring 2"]["reason"]
    assert without["total"] == {"chaos": 485.0, "divine": 2.42}
    rare = _by_slot(priced, "priced")["Ring 1"]
    assert rare["kind"] == "rare" and rare["chaos"] == 215 and rare["listings"] == 2
    assert priced["total"]["chaos"] == 700.0 and priced["byKind"]["rare"] == 215
    body = _posts(http)[0]
    assert {f["id"] for f in _filters(body)} >= {LIFE, CRAFTED_INT}
    assert "NOT SUPPORTED" not in json.dumps(body)
    assert SECRET_ACCOUNT not in json.dumps(priced) and SECRET_WHISPER not in json.dumps(priced)


def test_price_build_lists_rares_in_unknown_currencies_as_unpriced(fakes):
    fetch = copy.deepcopy(FETCH)
    for entry in fetch["result"][:2]:
        entry["listing"]["price"]["currency"] = "mirror-shard-of-nowhere"
    fakes(fetch)

    async def scenario(client):
        await _gear_up(client)
        await call(client, "equip_item", text=RARE_RING, slot="Ring 1")
        return await call(client, "price_build", include_rares=True)

    result = session(scenario)
    assert "poe.ninja" in _by_slot(result, "unpriced")["Ring 1"]["reason"]
    assert "Ring 1" not in _by_slot(result, "priced")
    assert result["total"]["chaos"] == 185.0


def test_price_build_prices_a_loadout_and_switches_back(fakes):
    fakes()

    async def scenario(client):
        await _gear_up(client)
        await call(client, "manage_loadouts", action="create", name="Leveling")
        await call(client, "remove_item", slot="Body Armour", keep_in_inventory=True)
        await call(client, "manage_loadouts", action="switch", name="Default")
        before = await call(client, "history")
        leveling = await call(client, "price_build", loadout="Leveling")
        after = await call(client, "history")
        listing = await call(client, "manage_loadouts")
        named = await call(client, "price_build", loadout="Default")
        return leveling, before, after, listing, named, await call(client, "price_build")

    leveling, before, after, listing, named, default = session(scenario)
    assert "Body Armour" not in _by_slot(leveling, "priced")
    assert leveling["loadout"] == "Leveling" and leveling["total"]["chaos"] == 105.0
    assert {entry["name"] for entry in leveling["priced"]} == {"Arc", "Arcane Surge Support"}
    assert named["loadout"] == "Default" and named["total"]["chaos"] == 185.0
    assert _by_slot(named, "priced")["Body Armour"]["chaos"] == 80
    assert before == after
    assert _by_slot(default, "priced")["Body Armour"]["chaos"] == 80 and default["total"]["chaos"] == 185.0
    assert [entry["name"] for entry in listing["loadouts"] if entry["active"]] == ["Default"]


def test_trade_search_from_mods_and_item_text(fakes):
    http = fakes()

    async def scenario(client):
        mods = [{"text": "+92 to maximum Life", "min": 80}, {"text": "Totally made up mod"}]
        by_mods = await call(client, "trade_search", base="Vaal Regalia", mods=mods, pseudo={"total life": 70})
        by_text = await call(client, "trade_search", item_text=RARE_RING)
        mixed = await call_error(client, "trade_search", item_text=RARE_RING, base="Gold Ring")
        empty = await call_error(client, "trade_search", mods=[{"text": "Totally made up mod"}])
        return by_mods, by_text, mixed, empty

    by_mods, by_text, mixed, empty = session(scenario)
    first, second = _posts(http)
    assert first["query"]["type"] == "Vaal Regalia"
    assert {"id": LIFE, "value": {"min": 80}} in _filters(first)
    assert {"id": "pseudo.pseudo_total_life", "value": {"min": 70}} in _filters(first)
    assert by_mods["league"] == "Covens" and by_mods["unmatched"] == ["Totally made up mod"]
    assert by_mods["listings"][0]["chaos"] == 400 and by_mods["listings"][0]["itemText"].startswith("Rarity: RARE")
    assert by_mods["url"].startswith("https://www.pathofexile.com/trade/search/Covens/")
    assert CRAFTED_INT in {f["id"] for f in _filters(second)} and len(by_text["matched"]) == 3
    assert "cannot be combined" in mixed and "Totally made up mod" in empty
    assert SECRET_ACCOUNT not in json.dumps([by_mods, by_text])


def test_price_check_reports_ninja_prices_and_the_divine_rate(fakes):
    fakes()

    async def scenario(client):
        named = await call(client, "price_check", items=["Kaom's Heart", "Divine Orb"])
        gem = await call(client, "price_check", items=["Arc"], gem_level=20, corrupted=False)
        bad = await call_error(client, "price_check", items=["Arc"], item_type="NotAType")
        return named, gem, bad

    named, gem, bad = session(scenario)
    assert named["league"] == "Covens" and named["chaosPerDivine"] == 200 and named["source"] == "poe.ninja"
    assert named["results"]["Kaom's Heart"][0]["chaos"] == 80
    assert named["results"]["Divine Orb"][0]["chaos"] == 200
    assert [row["chaos"] for row in gem["results"]["Arc"]] == [100]
    assert "item_type" in bad
