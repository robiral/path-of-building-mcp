"""Cluster jewels add passives that can be found and allocated; timeless jewels conquer the passives in their radius."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine

LARGE_SOCKET, BASIC_SOCKET = 21984, 36634
CLUSTER = """Rarity: Rare
Test Cluster
Large Cluster Jewel
Adds 8 Passive Skills
2 Added Passive Skills are Jewel Sockets
Added Small Passive Skills grant: 12% increased Fire Damage
1 Added Passive Skill is Prismatic Heart
1 Added Passive Skill is Smoking Remains
1 Added Passive Skill is Burning Bright"""
LETHAL_PRIDE = """Rarity: Unique
Lethal Pride
Timeless Jewel
Limited to: 1 Historic
Radius: Large
Commanded leadership over 10000 warriors under Kaom
Passives in radius are Conquered by the Karui"""
IN_RADIUS = 11420
NEAR_ELDRITCH_BATTERY = 16243


def test_cluster_jewel_notables_are_found_and_allocated(engine):
    engine.call("build_new", className="Witch", level=95)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("tree_allocate", nodes=[LARGE_SOCKET])
    assert engine.call("tree_search", query="Prismatic Heart")["count"] == 0
    engine.call("items_equip", text=CLUSTER, slot=f"Jewel {LARGE_SOCKET}")
    found = engine.call("tree_search", query="Prismatic Heart")["nodes"]
    assert [n["stats"] for n in found] == [["+10% to all Elemental Resistances", "30% increased Elemental Damage"]]
    assert found[0]["reachable"]
    before = engine.call("calc_stats", stats=["FireResist"])["values"]["FireResist"]
    result = engine.call("tree_allocate", nodes=[found[0]["id"]])
    assert result["failed"] == [] and found[0]["id"] in [n["id"] for n in result["allocated"]]
    assert engine.call("calc_stats", stats=["FireResist"])["values"]["FireResist"] == before + 10


def test_timeless_jewel_conquers_the_passives_in_its_radius(engine):
    engine.call("build_new", className="Marauder", level=95)
    engine.call("tree_allocate", nodes=[BASIC_SOCKET])
    plain = engine.call("tree_node", node=IN_RADIUS)
    assert "conqueredBy" not in plain
    engine.call("items_equip", text=LETHAL_PRIDE, slot=f"Jewel {BASIC_SOCKET}")
    conquered = engine.call("tree_node", node=IN_RADIUS)
    assert conquered["conqueredBy"] == {"conqueror": "karui", "seed": 10000}
    assert conquered["stats"][: len(plain["stats"])] == plain["stats"]
    assert len(conquered["stats"]) == len(plain["stats"]) + 1 and all(s.strip() for s in conquered["stats"])
    explicits = engine.call("items_get", slot=f"Jewel {BASIC_SOCKET}")["explicits"]
    conquest = next(line for line in explicits if line.startswith("Passives in radius"))
    assert "conqueredBy" in conquest and "no calculation effect" not in conquest
    strength = engine.call("calc_stats", stats=["Str"])["values"]["Str"]
    engine.call("items_remove", slot=f"Jewel {BASIC_SOCKET}")
    assert engine.call("tree_node", node=IN_RADIUS) == plain
    assert engine.call("calc_stats", stats=["Str"])["values"]["Str"] < strength


def test_a_passive_a_jewel_frees_from_the_tree_costs_one_point(engine):
    engine.call("build_new", className="Witch", level=95)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    used = engine.call("tree_allocate", nodes=[BASIC_SOCKET])["passivePointsUsed"]
    assert engine.call("tree_node", node=NEAR_ELDRITCH_BATTERY)["pointsToAllocate"] > 10
    engine.call("items_equip_unique", name="Impossible Escape", variant="Eldritch Battery", slot=f"Jewel {BASIC_SOCKET}")
    node = engine.call("tree_node", node=NEAR_ELDRITCH_BATTERY)
    assert node["pointsToAllocate"] == 1 and node["path"] == [{"id": NEAR_ELDRITCH_BATTERY, "name": "Fusillade"}]
    assert engine.call("tree_path", node=NEAR_ELDRITCH_BATTERY)["cost"] == 1
    assert engine.call("tree_search", query="Fusillade")["nodes"][0]["pointsToAllocate"] == 1
    ranked = engine.call("calc_rank_passives", stat="TotalDPS", query="Fusillade", limit=5)["results"]
    assert [(r["name"], r["pointsNeeded"]) for r in ranked] == [("Fusillade", 1)]
    result = engine.call("tree_allocate", nodes=[NEAR_ELDRITCH_BATTERY])
    assert result["allocated"][0]["pointsSpent"] == 1 and result["passivePointsUsed"] == used + 1


def test_forbidden_jewels_and_anoints_list_the_passives_they_grant(engine):
    engine.call("build_new", className="Witch", ascendancy="Elementalist", level=95)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("tree_allocate", nodes=[BASIC_SOCKET, 61419])
    engine.call("items_equip_unique", name="Forbidden Flame", variant="Shaper of Flames", slot=f"Jewel {BASIC_SOCKET}")
    assert "grantedByItems" not in engine.call("tree_allocated")
    ignite = engine.call("calc_stats", stats=["IgniteDPS"])["values"]["IgniteDPS"]
    engine.call("items_equip_unique", name="Forbidden Flesh", variant="Shaper of Flames", slot="Jewel 61419")
    assert engine.call("tree_allocated")["grantedByItems"] == ["Shaper of Flames"]
    assert engine.call("calc_stats", stats=["IgniteDPS"])["values"]["IgniteDPS"] > ignite
    engine.call("items_equip", text="Rarity: Rare\nX\nOnyx Amulet\nAllocates Whispers of Doom", slot="Amulet")
    assert engine.call("tree_allocated")["grantedByItems"] == ["Shaper of Flames", "Whispers of Doom"]
