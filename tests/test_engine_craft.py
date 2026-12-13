"""Equipped rare and magic items are checked against the mods their base can roll or have crafted."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine

REGALIA = "Rarity: Rare\nX\nVaal Regalia\nItem Level: {ilvl}\n"
AXE = "Rarity: Rare\nX\nVaal Axe\nItem Level: 84\n"
RING = "Rarity: Rare\nX\nTwo-Stone Ring\nItem Level: 84\nImplicits: 1\n+14% to Fire and Cold Resistances\n"
LIFE = "+95 to maximum Life\n"
CASES = [
    ("legal", REGALIA + LIFE + "+40% to Fire Resistance\n+40% to Cold Resistance\n+30 to Strength", None, (1, 3)),
    ("four prefixes", REGALIA + LIFE + "+60 to maximum Mana\n+50 to maximum Energy Shield\n80% increased Energy Shield",
     "needs 4 prefixes; this item can have 3", (4, 0)),
    ("above every tier", REGALIA + "+250 to maximum Life", "outside the IncreasedLife range 3-174", (1, 0)),
    ("tier above the item level", REGALIA + "+185 to maximum Life", "range 3-174 at this item level", (1, 0)),
    ("wrong base", REGALIA + "Adds 10 to 20 Physical Damage to Attacks", "is not a prefix or suffix", (0, 0)),
    ("crafted", REGALIA + LIFE + "{crafted}+20% to Lightning Resistance", None, (1, 1)),
    ("craft for another base", REGALIA + "{crafted}20% increased Attack Speed", "is not a bench craft this base can have",
     (0, 0)),
    ("crafted in a taken group", REGALIA + LIFE + "{crafted}+30 to maximum Life",
     "would be a crafted IncreasedLife mod, but the item already has a IncreasedLife mod", (1, 0)),
    ("two crafted", REGALIA + "{crafted}+20% to Lightning Resistance\n{crafted}+30 to maximum Life",
     "has 2 crafted mods; only 1", (1, 1)),
    ("multimod", REGALIA + "{crafted}+20% to Lightning Resistance\n{crafted}+30 to maximum Life\n"
     "{crafted}Can have up to 3 Crafted Modifiers", None, (1, 2)),
    ("influence mod without the influence", REGALIA + LIFE + "+1 to Level of Socketed Skill Gems",
     "'+1 to Level of Socketed Skill Gems' is not a prefix or suffix", (1, 0)),
    ("influence mod", REGALIA.replace("Item Level", "Shaper Item\nItem Level") + LIFE + "+1 to Level of Socketed Skill Gems",
     None, (2, 0)),
    ("merged hybrid line", AXE + "230% increased Physical Damage\n+150 to Accuracy Rating\n+30 to Strength", None, (2, 1)),
    ("merged line above both mods", AXE + "400% increased Physical Damage\n+150 to Accuracy Rating", "outside", (1, 0)),
    ("repeated line", AXE + "+150 to Accuracy Rating\n+200 to Accuracy Rating", None, (0, 1)),
    ("repeated lines are summed", AXE + "+500 to Accuracy Rating\n+500 to Accuracy Rating", "range 80-780", (0, 1)),
    ("hybrid half", REGALIA + "+30 to maximum Life\n{crafted}+20% to Fire Resistance\n{crafted}+15 to maximum Life",
     "would be a crafted", (1, 1)),
    ("line from a prefix and a suffix", RING + "+40% to Item Rarity", None, (1, 1)),
    ("line above a prefix and a suffix", RING + "+60% to Item Rarity", "outside", (0, 1)),
]
SLOTS = {"Vaal Axe": "Weapon 1", "Two-Stone Ring": "Ring 1"}


@pytest.mark.parametrize("name,text,issue,counts", CASES, ids=[c[0] for c in CASES])
def test_rare_items_are_checked_against_their_mods(engine, name, text, issue, counts):
    engine.call("build_new", className="Witch", level=90)
    slot = next((slot for base, slot in SLOTS.items() if base in text), "Body Armour")
    check = engine.call("items_equip", text=text.replace("{ilvl}", "84"), slot=slot)["craftCheck"]
    assert check["legal"] is (issue is None), check
    assert (check["prefixes"], check["suffixes"]) == counts
    if issue:
        assert any(issue in found for found in check["issues"]), check["issues"]
    else:
        assert "issues" not in check


def test_item_level_limits_and_other_rarities(engine):
    engine.call("build_new", className="Witch", level=90)
    high = engine.call("items_equip", text=REGALIA.replace("{ilvl}", "86") + "+185 to maximum Life", slot="Body Armour")
    assert high["craftCheck"]["legal"] and high["craftCheck"]["itemLevel"] == 86
    bare = engine.call("items_equip", text="Rarity: Rare\nX\nVaal Regalia\n+185 to maximum Life", slot="Body Armour")
    assert bare["craftCheck"]["legal"] and "Item Level" in bare["craftCheck"]["note"]
    magic = "Rarity: Magic\nHealthy Vaal Regalia\nVaal Regalia\nItem Level: 84\n+95 to maximum Life\n+60 to maximum Mana"
    check = engine.call("items_equip", text=magic, slot="Body Armour")["craftCheck"]
    assert check["limits"] == {"prefixes": 1, "suffixes": 1} and not check["legal"]
    engine.call("tree_allocate", nodes=[36634])
    jewel = "Rarity: Rare\nX\nCobalt Jewel\nItem Level: 84\n12% increased Spell Damage\n+12% to Global Critical Strike Multiplier\n"
    check = engine.call("items_equip", text=jewel + "3% increased Cast Speed", slot="Jewel 36634")["craftCheck"]
    assert check["limits"] == {"prefixes": 2, "suffixes": 2} and check["issues"] == ["needs 3 suffixes; this item can have 2"]
    assert engine.call("items_get", slot="Jewel 36634")["craftCheck"] == check
    assert "craftCheck" not in engine.call("items_equip_unique", name="Kaom's Heart")
    assert "craftCheck" not in engine.call("items_get", slot="Body Armour")
    engine.call("tree_allocate", nodes=[21984])
    cluster = "Rarity: Rare\nX\nLarge Cluster Jewel\nAdds 8 Passive Skills\n1 Added Passive Skill is Prismatic Heart"
    assert "craftCheck" not in engine.call("items_equip", text=cluster, slot="Jewel 21984")
