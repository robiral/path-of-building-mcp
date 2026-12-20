"""PoB-backed rankers and the compare_items / rank_supports fixes, each checked against applying the change for real."""

from __future__ import annotations

import json

import anyio
import pytest
from mcp import Client

from conftest import lua_exec, requires_pob
from pob_mcp.engine import PobError
from pob_mcp.server import server
from pob_mcp.toolset_calc_data import WHAT_IF_TOOLS

pytestmark = [pytest.mark.engine, requires_pob]

RANKERS = {"rank_masteries", "rank_anoints", "rank_gems", "rank_cluster_notables", "rank_uniques", "rank_pantheons", "rank_tattoos"}


def stat(engine, name):
    return engine.call("calc_stats", stats=[name])["values"][name]


def cyclone(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nVaal Axe", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Cyclone", "Melee Physical Damage"], setMain=True, slot="Weapon 1")


def arc(engine):
    engine.call("build_new", className="Witch", ascendancy="Elementalist", level=90)
    engine.call("skills_add_group", gems=["Arc", "Lightning Penetration"], setMain=True, includeInFullDPS=True)


def test_compare_items_leaves_full_dps_out_unless_asked(engine):
    arc(engine)
    ring = [{"text": "Rarity: Rare\nX\nIron Ring\nAdds 1 to 30 Lightning Damage\n+50 to maximum Life"}]
    by_combined = engine.call("calc_compare_items", candidates=ring, slot="Ring 1", stat="CombinedDPS")
    assert not [line for line in by_combined["results"][0]["changes"] if line.startswith("Full DPS")]
    assert by_combined["results"][0]["statDelta"] > 0 and by_combined["sortedBy"] == "statDelta"
    by_full = engine.call("calc_compare_items", candidates=ring, slot="Ring 1", stat="FullDPS")
    assert [line for line in by_full["results"][0]["changes"] if line.startswith("Full DPS")]
    plain = engine.call("calc_compare_items", candidates=ring, slot="Ring 1")
    assert [line for line in plain["results"][0]["changes"] if line.startswith("Full DPS")] and "sortedBy" not in plain


def test_compare_items_ranks_by_several_stats(engine):
    arc(engine)
    candidates = [{"text": "Rarity: Rare\nX\nIron Ring\n+90 to maximum Life"},
                  {"text": "Rarity: Rare\nX\nIron Ring\nAdds 1 to 60 Lightning Damage"}]
    result = engine.call("calc_compare_items", candidates=candidates, slot="Ring 1", stats=["CombinedDPS", "TotalEHP"])
    rows = result["results"]
    assert result["sortedBy"] == "percentSum" and set(rows[0]["stats"]) == {"CombinedDPS", "TotalEHP"}
    assert rows[0]["percentSum"] >= rows[1]["percentSum"]
    for row in rows:
        total = sum(entry["percent"] or 0 for entry in row["stats"].values())
        assert row["percentSum"] == pytest.approx(total, abs=2e-3) and row["statDelta"] == row["stats"]["CombinedDPS"]["delta"]


def test_compare_items_activates_a_flask_in_an_inactive_slot(engine):
    cyclone(engine)
    engine.call("items_equip", text="Rarity: Normal\nSmall Life Flask", slot="Flask 1")
    engine.call("items_set_active", slot="Flask 1", active=False)
    flask = [{"text": "Rarity: Normal\nQuicksilver Flask"}]
    changes = engine.call("calc_compare_items", candidates=flask, slot="Flask 1")["results"][0]["changes"]
    assert [line for line in changes if "Movement Speed" in line]


def test_rank_supports_reports_socket_colour_quality(engine):
    cyclone(engine)
    ranked = {entry["name"]: entry for entry in engine.call("skills_rank_supports", limit=200)["results"]}
    assert ranked["Brutality"]["socketQuality"] == 10 and ranked["Concentrated Effect"]["socketQuality"] == 0
    engine.call("skills_update_group", index=1, gems=["Cyclone", "Melee Physical Damage", "Concentrated Effect"])
    quality = lua_exec(engine, """
        for _, effect in ipairs(POBMCP.util.env().player.mainSkill.effectList) do
            if effect.grantedEffect.name == "Concentrated Effect" then return effect.socketQuality end
        end""")
    assert quality == 0
    assert "socketQuality" in engine.call("skills_rank_supports", limit=1)["note"]


def test_rank_masteries_matches_setting_the_mastery(engine):
    cyclone(engine)
    engine.call("tree_allocate", nodes=[4139])
    engine.call("tree_set_mastery", node=4139, effect="+30 to maximum Life")
    before = stat(engine, "Life")
    ranked = engine.call("calc_rank_masteries", stat="Life")
    top = ranked["results"][0]
    assert ranked["baseValue"] == pytest.approx(before) and top["node"] == 4139 and top["gain"] > 0
    assert top["current"] == ["+30 to maximum Life"] and "+30 to maximum Life" not in [line for r in ranked["results"] for line in r["stats"]]
    engine.call("tree_set_mastery", node=4139, effect=str(top["effect"]))
    assert stat(engine, "Life") - before == pytest.approx(top["gain"], abs=0.01)


def test_rank_anoints_replaces_the_current_anoint(engine):
    arc(engine)
    amulet = "Rarity: Rare\nX\nOnyx Amulet\n{enchant}Allocates Whispers of Doom\n+20 to all Attributes"
    engine.call("items_equip", text=amulet, slot="Amulet")
    before = stat(engine, "CombinedDPS")
    ranked = engine.call("calc_rank_anoints", limit=5)
    top = ranked["results"][0]
    assert ranked["currentAnoint"] == ["Whispers of Doom"] and "Whispers of Doom" not in [r["name"] for r in ranked["results"]]
    assert top["exact"] is True and top["amuletText"] == "Allocates " + top["name"] and len(top["oils"]) == 3
    engine.call("items_equip", text=amulet.replace("Allocates Whispers of Doom", top["amuletText"]), slot="Amulet")
    assert stat(engine, "CombinedDPS") - before == pytest.approx(top["gain"], abs=0.01)
    assert [r["name"] for r in engine.call("calc_rank_anoints", query="Heart of Thunder")["results"]] == ["Heart of Thunder"]


def test_rank_gems_adds_a_temporary_group(engine):
    arc(engine)
    before = stat(engine, "CombinedDPS")
    ranked = engine.call("calc_rank_gems", kind="aura", limit=5)
    top = ranked["results"][0]
    assert len(engine.call("skills_list")["groups"]) == 1 and stat(engine, "CombinedDPS") == before
    assert top["fits"] is True and top["gain"] > 0
    engine.call("skills_add_group", gems=[top["name"]])
    assert stat(engine, "CombinedDPS") - before == pytest.approx(top["gain"], abs=0.01)
    curses = engine.call("calc_rank_gems", kind="curse")
    assert curses["curses"]["active"] == 0 and curses["curses"]["limit"] >= 1 and curses["kind"] == "curse"
    assert top["name"] not in [r["name"] for r in engine.call("calc_rank_gems", kind="aura", limit=100)["results"]]
    with pytest.raises(PobError, match="kind must be one of"):
        engine.call("calc_rank_gems", kind="totem")


def test_rank_cluster_notables_by_size(engine):
    arc(engine)
    ranked = engine.call("calc_rank_cluster_notables", size="medium", limit=10)
    gains = [r["gain"] for r in ranked["results"]]
    assert gains == sorted(gains, reverse=True) and gains[0] > 0
    assert all("Medium Cluster Jewel" in r["sizes"] and r["enchants"] for r in ranked["results"])


def test_rank_uniques_matches_equipping_the_unique(engine):
    arc(engine)
    before = stat(engine, "CombinedDPS")
    ranked = engine.call("calc_rank_uniques", slot="Ring 1", limit=5)
    top = ranked["results"][0]
    assert ranked["slot"] == "Ring 1" and top["gain"] > 0 and all(r["requiredLevel"] <= 90 for r in ranked["results"])
    engine.call("items_equip_unique", name=top["name"], slot="Ring 1")
    assert stat(engine, "CombinedDPS") - before == pytest.approx(top["gain"], abs=0.01)
    engine.call("build_set_character", level=20)
    assert all(r["requiredLevel"] <= 20 for r in engine.call("calc_rank_uniques", slot="Ring 2", limit=100)["results"])
    socket = engine.call("tree_search", query="Jewel Socket", node_type="Socket", limit=1)["nodes"][0]["id"]
    with pytest.raises(PobError, match="is not allocated"):
        engine.call("calc_rank_uniques", slot=f"Jewel {socket}")


def test_rank_pantheons_restores_the_config(engine):
    cyclone(engine)
    before = stat(engine, "TotalEHP")
    ranked = engine.call("calc_rank_pantheons")
    assert ranked["current"] == {"major": "None", "minor": "None"} and stat(engine, "TotalEHP") == before
    kinds = {r["kind"] for r in ranked["results"]}
    assert kinds == {"major", "minor"} and all(isinstance(r["unsupported"], int) for r in ranked["results"])
    top = next(r for r in ranked["results"] if r["kind"] == "major")
    engine.call("build_set_character", pantheonMajorGod=top["god"])
    assert stat(engine, "TotalEHP") - before == pytest.approx(top["gain"], abs=0.01)


def test_rank_tattoos_never_touch_the_tattoo_data(engine):
    cyclone(engine)
    engine.call("tree_allocate", nodes=[44606])
    before = stat(engine, "CombinedDPS")
    ranked = engine.call("calc_rank_tattoos", limit=50)
    assert {r["kind"] for r in ranked["results"]} >= {"tattoo"} and ranked["results"][0]["gain"] > 0
    target = ranked["results"][0]["nodeId"]
    assert lua_exec(engine, f"return POBMCP.util.build().spec.allocNodes[{target}] ~= nil") is True
    assert stat(engine, "CombinedDPS") == before
    assert lua_exec(engine, """
        for _, node in pairs(POBMCP.util.build().spec.tree.tattoo.nodes) do
            if type(node.id) ~= "string" then return false end
        end
        return true""") is True
    runegrafts = engine.call("calc_rank_tattoos", kind="runegraft", limit=50)["results"]
    assert all(r["kind"] == "runegraft" for r in runegrafts)
    with pytest.raises(PobError, match="kind must be"):
        engine.call("calc_rank_tattoos", kind="rune")


def test_rankers_are_mcp_tools():
    async def scenario(client):
        names = {tool.name for tool in (await client.list_tools()).tools}
        await client.call_tool("new_build", {"class_name": "Marauder", "level": 90})
        result = await client.call_tool("rank_pantheons", {})
        return names, json.loads(result.content[0].text)

    async def main():
        async with Client(server) as client:
            return await scenario(client)

    names, pantheons = anyio.run(main)
    assert RANKERS <= names and pantheons["stat"] == "TotalEHP"
    assert WHAT_IF_TOOLS["add_spectre"] == "skills_add_spectre" and "add_spectre" in names
