"""craft_rare and search_mods write cluster jewels from their enchant, passive count and notables."""

from __future__ import annotations

import pytest

from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine

LARGE_SOCKET = 21984


def craft(engine, base, mods, **args):
    return engine.call("items_craft_rare", base=base, mods=mods, **args)


def test_a_large_cluster_takes_the_notables_its_enchant_rolls(engine):
    engine.call("build_new", className="Witch", level=95)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("tree_allocate", nodes=[LARGE_SOCKET])
    wanted = ["Burning Bright", "Smoking Remains", "Prismatic Heart", "Cooked Alive", "Fire Resistance"]
    jewel = craft(engine, "Large Cluster Jewel", wanted, cluster="fire damage", equip=True, slot=f"Jewel {LARGE_SOCKET}")
    assert jewel["cluster"] == {"enchant": "Fire Damage", "passives": 8}
    assert "Implicits: 3\n{enchant}Adds 8 Passive Skills\n{enchant}2 Added Passive Skills are Jewel Sockets\n" in jewel["text"]
    assert "{enchant}Added Small Passive Skills grant: 12% increased Fire Damage\n1 Added Passive Skill is Burning Bright\n" in jewel["text"]
    skipped = {entry["request"]: entry["reason"] for entry in jewel["skipped"]}
    assert skipped == {"Prismatic Heart": "no free prefix left for '# Added Passive Skill is Prismatic Heart' (limit 2)",
                       "Cooked Alive": "no natural mod on Large Cluster Jewel (Fire Damage) at item level 84 matches"}
    assert [pick["affixType"] for pick in jewel["picks"]] == ["Prefix", "Prefix", "Suffix"]
    node = engine.call("tree_search", query="Smoking Remains")["nodes"][0]
    assert engine.call("tree_allocate", nodes=[node["id"]])["failed"] == []
    medium = craft(engine, "Medium Cluster Jewel", ["Burning Bright"], cluster="Fire Damage", passives=5)
    assert "Implicits: 3\n{enchant}Adds 5 Passive Skills\n{enchant}1 Added Passive Skill is a Jewel Socket\n" in medium["text"]
    with pytest.raises(PobError, match="only count through the passives it adds"):
        engine.call("items_rank_mods", slot=f"Jewel {LARGE_SOCKET}")


def test_a_small_cluster_takes_one_notable(engine):
    engine.call("build_new", className="Marauder", level=90)
    small = craft(engine, "Small Cluster Jewel", ["Fettle", "Fettle", "Surefooted Striker"], cluster="Life", passives=3)
    assert "Implicits: 2\n{enchant}Adds 3 Passive Skills\n{enchant}Added Small Passive Skills grant: 4% increased maximum Life\n" in small["text"]
    assert [pick["request"] for pick in small["picks"]] == ["Fettle"]
    reasons = [entry["reason"] for entry in small["skipped"]]
    assert reasons[0] == "'# Added Passive Skill is Fettle' cannot roll beside the mods already picked"
    assert reasons[1] == "no natural mod on Small Cluster Jewel (Life) at item level 84 matches"


def test_the_enchant_and_passive_count_are_checked(engine):
    engine.call("build_new", className="Marauder", level=90)
    with pytest.raises(PobError, match="Pass cluster as one Large Cluster Jewel enchant: Attack Damage, .*Fire Damage"):
        craft(engine, "Large Cluster Jewel", ["Burning Bright"])
    with pytest.raises(PobError, match="enchant: Attack Damage while Dual Wielding, Attack Damage while holding a Shield$"):
        craft(engine, "Large Cluster Jewel", ["Burning Bright"], cluster="attack damage while")
    assert craft(engine, "Large Cluster Jewel", ["Burning Bright"], cluster="Attack Damage")["cluster"]["enchant"] == "Attack Damage"
    with pytest.raises(PobError, match="A Small Cluster Jewel adds 2 to 3 passives"):
        craft(engine, "Small Cluster Jewel", ["Fettle"], cluster="Life", passives=4)
    with pytest.raises(PobError, match="A Medium Cluster Jewel adds 4 to 6 passives"):
        craft(engine, "Medium Cluster Jewel", ["x"], cluster="Damage over Time", passives=3)
    assert craft(engine, "Medium Cluster Jewel", ["x"], cluster="Damage over Time")["cluster"]["enchant"] == "Damage over Time"
    found = engine.call("data_search_mods", base="Large Cluster Jewel", cluster="Fire Damage", query="Added Passive Skill is", limit=300)
    texts = [mod["text"] for mod in found["mods"]]
    assert found["cluster"] == {"enchant": "Fire Damage", "passives": 8} and "1 Added Passive Skill is Burning Bright" in texts
    assert "1 Added Passive Skill is Cooked Alive" not in texts
    with pytest.raises(PobError, match="Pass cluster as one Small Cluster Jewel enchant: .*Life") as error:
        engine.call("data_search_mods", base="Small Cluster Jewel")
    assert "Strength" not in str(error.value) and "Intelligence" not in str(error.value)
