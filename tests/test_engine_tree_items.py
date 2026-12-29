"""Passive tree and item behaviour through the real engine."""

from __future__ import annotations

import pytest

from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine

RARE_BODY = """Rarity: Rare
Test Shell
Vaal Regalia
Item Level: 86
Implicits: 0
+90 to maximum Life
+40% to Fire Resistance
Your hits summon a friendly moon"""


def test_search_and_allocate_with_path_cost(witch):
    found = witch.call("tree_search", query="Elemental Overload")["nodes"][0]
    assert found["type"] == "Keystone"
    cost = found["pointsToAllocate"]
    result = witch.call("tree_allocate", nodes=[found["id"]])
    assert result["allocated"][0]["pointsSpent"] == cost
    assert result["passivePointsUsed"] == cost
    assert any("Crit Multiplier" in change for change in result["statChanges"])


def test_ascendancy_nodes_use_the_in_game_name(engine):
    engine.call("build_new", className="Ranger", ascendancy="Warden", level=90)
    nodes = engine.call("tree_search", query="", ascendancy="Warden", limit=200)["nodes"]
    assert len(nodes) > 10 and {node["ascendancy"] for node in nodes} == {"Warden"}
    ranked = engine.call("calc_rank_passives", stat="Evasion", query="Evasion Rating", limit=50)["results"]
    assert "Warden" in {row.get("ascendancy") for row in ranked}


def test_unreachable_and_unknown_nodes_fail_cleanly(witch):
    result = witch.call("tree_allocate", nodes=["Definitely Not A Node", "Arcanist's Dominion"])
    assert result["failed"][0]["node"] == "Definitely Not A Node"
    assert result["allocated"][0]["node"] == "Arcanist's Dominion"


def test_shared_names_still_resolve_after_a_deallocation(witch):
    for name in ("Intelligence", "Minion Damage"):
        witch.call("tree_allocate", nodes=[name])
        witch.call("tree_deallocate", nodes=[name])
        for _ in range(5):
            assert witch.call("tree_node", node=name)["allocated"] is False


def test_deallocate_removes_dependents(witch):
    witch.call("tree_allocate", nodes=["Arcanist's Dominion"])
    used = witch.call("build_info")["passivePoints"]["used"]
    first_step = witch.call("tree_node", node="Arcanist's Dominion")
    assert first_step["allocated"] is True
    removed = witch.call("tree_deallocate", nodes=["Arcanist's Dominion"])
    assert removed["passivePointsUsed"] == used - 1
    witch.call("tree_allocate", nodes=["Arcanist's Dominion"])
    parent = witch.call("tree_node", node="Arcanist's Dominion")["linked"]
    allocated = [step for step in parent if step["allocated"]]
    assert len(allocated) == 1
    branch = witch.call("tree_deallocate", nodes=[allocated[0]["id"]])
    assert "Arcanist's Dominion" in branch["removed"][0]["alsoRemoved"]
    assert branch["passivePointsUsed"] == used - 2
    assert not witch.call("tree_node", node="Arcanist's Dominion")["allocated"]


def test_mastery_requires_effect_and_applies_it(witch):
    witch.call("tree_allocate", nodes=["Arcanist's Dominion"])
    masteries = witch.call("tree_search", type="mastery", query="cast speed")["nodes"]
    reachable = [m for m in masteries if m.get("pointsToAllocate")]
    assert reachable, "expected a reachable caster mastery near the Witch start"
    target = reachable[0]
    failed = witch.call("tree_allocate", nodes=[target["id"]])
    assert "mastery" in failed["failed"][0]["error"]
    options = witch.call("tree_node", node=target["id"])["masteryOptions"]
    effect = options[0]
    done = witch.call("tree_allocate", nodes=[{"node": target["id"], "effect": effect["effectId"]}])
    assert done["allocated"][0]["effect"] == effect["stats"]


def test_tree_url_roundtrip(witch):
    witch.call("tree_allocate", nodes=["Arcanist's Dominion", "Elemental Overload"])
    url = witch.call("tree_export_url")["url"]
    assert url.startswith("https://www.pathofexile.com/passive-skill-tree/")
    used = witch.call("build_info")["passivePoints"]["used"]
    witch.call("tree_reset")
    assert witch.call("build_info")["passivePoints"]["used"] == 0
    witch.call("tree_import_url", url=url)
    assert witch.call("build_info")["passivePoints"]["used"] == used


def test_equip_rare_flags_unsupported_lines(witch):
    life = witch.call("calc_stats", stats=["Life"])["values"]["Life"]
    result = witch.call("items_equip", text=RARE_BODY)
    assert result["slot"] == "Body Armour"
    explicits = result["equipped"]["explicits"]
    assert any("NOT SUPPORTED BY POB" in line for line in explicits)
    assert witch.call("calc_stats", stats=["Life"])["values"]["Life"] == life + 90


def test_equip_unique_resolves_variant_and_ranges(witch):
    result = witch.call("items_equip_unique", name="Shavronne's Wrappings")
    explicits = result["equipped"]["explicits"]
    assert not any("(variant)" in line for line in explicits)
    assert not any(line.startswith("(") and "-" in line.split(")")[0] for line in explicits)
    assert any("Chaos Damage taken does not bypass Energy Shield" in line for line in explicits)


def test_invalid_slot_and_bad_base(witch):
    with pytest.raises(PobError, match="cannot be equipped"):
        witch.call("items_equip", text=RARE_BODY, slot="Ring 1")
    with pytest.raises(PobError, match="base"):
        witch.call("items_equip", text="Rarity: Rare\nNothing\nNot A Real Base Type")


def test_remove_item_and_flask_toggle(witch):
    witch.call("items_equip", text="Rarity: Magic\nDivine Life Flask of Staunching")
    listed = witch.call("items_list")["equipped"]
    flask = next(e for e in listed if e["slot"].startswith("Flask"))
    assert flask["active"] is False
    assert witch.call("items_set_active", slot=flask["slot"], active=True)["active"] is True
    witch.call("items_remove", slot=flask["slot"])
    assert not any(e["slot"] == flask["slot"] for e in witch.call("items_list")["equipped"])


def test_equip_unique_rejects_plain_base_with_hint(witch):
    with pytest.raises(PobError, match="equip_item"):
        witch.call("items_equip_unique", name="Divine Life Flask", slot="Flask 1")
