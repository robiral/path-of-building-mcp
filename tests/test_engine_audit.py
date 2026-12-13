"""build_audit lists what a build still needs before it is finished."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine


def issues(audit, kind):
    return [entry["issue"] for entry in audit[kind]]


def how(audit, prefix):
    return next(entry["how"] for entry in audit["fix"] if entry["issue"].startswith(prefix))


def test_an_empty_build_lists_every_gap(engine):
    engine.call("build_new", className="Marauder", level=90)
    audit = engine.call("build_audit")
    fix, consider = issues(audit, "fix"), issues(audit, "consider")
    assert audit["finished"] is False and "the build has no skills" in fix
    assert "Fire resistance is -60% (cap 75%, 135 short)" in fix and "113 of 113 passive points are unspent" in fix
    assert "8 of 8 ascendancy points are unspent" in fix and "Helmet is empty" in fix and "Weapon 1 is empty" in fix
    assert "Chaos resistance is -60% (cap 75%, 135 short)" in consider and "Weapon 2 is empty" in consider
    assert "Flask 1, Flask 2, Flask 3, Flask 4, Flask 5 are empty" in consider
    assert all(entry["how"] and entry["area"] for entry in audit["fix"] + audit["consider"])


def test_gear_sockets_points_and_coverage(engine):
    engine.call("build_new", className="Marauder", level=2)
    axe = "Rarity: Rare\nX\nVaal Axe\nItem Level: 84\nSockets: R-R\n+500 to Accuracy Rating\n+500 to Accuracy Rating"
    engine.call("items_equip", text=axe, slot="Weapon 1")
    engine.call("items_equip_unique", name="Headhunter")
    engine.call("skills_add_group", gems=["Cyclone", "Melee Physical Damage", "Brutality"], setMain=True, slot="Weapon 1")
    engine.call("tree_allocate", nodes=["Heart of the Warrior", 36634])
    engine.call("items_equip", text="Rarity: Normal\nCoral Amulet", slot="Amulet")
    audit = engine.call("build_audit")
    fix, consider = issues(audit, "fix"), issues(audit, "consider")
    assert any(line.startswith("Weapon 1: 'X, Vaal Axe' could not exist:") and "range 80-780" in line for line in fix)
    assert "You have too many gems in your Weapon 1 slot" in fix
    assert any(line.endswith(" passive points used; a level 2 character has 2") for line in fix)
    assert "Weapon 2 is empty" not in consider + fix
    assert any("not calculated by PoB" in line for line in consider) and "Jewel 36634 is allocated but empty" in consider
    assert any("Dexterity requirement" in line for line in fix)
    assert how(audit, "You do not meet the Dexterity").startswith("rank_passives(stat='Dex') or rank_item_mods(slot, stat='Dex')") and "update_skill_group" in how(audit, "You have too many gems")
    assert "enchants=" in how(audit, "You have eligible items missing an anoint")


def test_warnings_carry_a_fix(engine):
    engine.call("build_new", className="Marauder", level=1)
    engine.call("skills_add_group", gems=["Cyclone", "Melee Physical Damage", "Brutality", "Pulverise"], setMain=True)
    for aura in ["Hatred", "Anger", "Wrath"]:
        engine.call("skills_add_group", gems=[aura])
    audit = engine.call("build_audit")
    assert how(audit, "Your unreserved Mana is negative") == how(audit, "You do not have enough Unreserved Mana%")
    assert "enabled=false" in how(audit, "Your unreserved Mana") and "stat='Int'" in how(audit, "You do not meet the Intelligence")
    assert how(audit, "You do not have enough Mana to use: Cyclone").startswith("raise the pool")
    engine.call("items_equip", text="Rarity: Normal\nStone Axe", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Split Arrow"], setMain=True)
    assert how(engine.call("build_audit"), "Main skill disabled").startswith("set_main_skill")


def test_a_complete_build_is_finished(engine):
    engine.call("build_new", className="Marauder", level=1)
    gear = [("Weapon 1", "Stone Axe"), ("Helmet", "Iron Hat"), ("Body Armour", "Plate Vest"), ("Gloves", "Iron Gauntlets"),
            ("Boots", "Iron Greaves"), ("Amulet", "Coral Amulet\nImplicits: 1\n{enchant}Allocates Constitution"), ("Ring 1", "Iron Ring"), ("Ring 2", "Iron Ring"), ("Belt", "Rustic Sash")]
    for slot, base in gear + [(f"Flask {n}", "Small Life Flask") for n in range(1, 5)]:
        engine.call("items_equip", text=f"Rarity: Normal\n{base}", slot=slot)
    engine.call("skills_add_group", gems=["Ground Slam"], setMain=True)
    engine.call("tree_allocate", nodes=[50904])
    resist = "+200 to Strength\n+135% to all Elemental Resistances\n+60% to Chaos Resistance"
    engine.call("config_custom_mods", text=resist)
    audit = engine.call("build_audit")
    assert audit["finished"] is True and audit["fix"] == [] and issues(audit, "consider") == ["Flask 5 is empty"]
    engine.call("config_custom_mods", mode="add", text="+5% to maximum Fire Resistance")
    assert issues(engine.call("build_audit"), "fix") == ["Fire resistance is 75% (cap 80%, 5 short)"]
