"""craft_rare writes rares from mod requests with tiers the base can have at its item level."""

from __future__ import annotations

import pytest

from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine


def craft(engine, base, mods, **extra):
    return engine.call("items_craft_rare", base=base, mods=mods, **extra)


def groups(result):
    return [(pick["group"], pick["affixType"]) for pick in result["picks"]]


def skipped(result):
    return {entry["request"]: entry["reason"] for entry in result.get("skipped", [])}


def test_requests_take_the_best_tier_within_the_limits(engine):
    engine.call("build_new", className="Witch", level=90)
    mods = ["maximum Life", "+40% to Fire Resistance", "Cold Resistance", "Lightning Resistance", "crafted: Strength"]
    result = craft(engine, "Vaal Regalia", mods)
    assert groups(result) == [("IncreasedLife", "Prefix"), ("FireResistance", "Suffix"), ("ColdResistance", "Suffix"),
                              ("LightningResistance", "Suffix")]
    assert "no free suffix left for '+# to Strength' (limit 3)" in skipped(result)["crafted: Strength"]
    assert "Item Level: 84\nQuality: 20\nImplicits: 0\n{range:0.5}+(160-174) to maximum Life\n" in result["text"]
    assert "{range:0.8}+(36-41)% to Fire Resistance" in result["text"]
    assert result["craftCheck"]["legal"] and (result["prefixes"], result["suffixes"]) == (1, 3)
    equipped = craft(engine, "Vaal Regalia", mods[:2], equip=True)
    assert equipped["slot"] == "Body Armour" and equipped["craftCheck"]["legal"] and equipped["statChanges"]
    assert engine.call("items_get", slot="Body Armour")["explicits"] == ["+167 to maximum Life", "+40% to Fire Resistance"]


def test_tiers_rolls_and_item_level(engine):
    engine.call("build_new", className="Witch", level=90)
    best = craft(engine, "Vaal Regalia", ["maximum Life"], itemLevel=86, roll=1)["picks"][0]
    assert "189" in best["mod"] and best["roll"] == 1 and best["tier"] == 1
    second = craft(engine, "Vaal Regalia", ["maximum Life"], tier=2)["picks"][0]
    assert second["tier"] == 2 and second["mod"] != "+(160-174) to maximum Life"
    low = craft(engine, "Vaal Axe", ["+5 to Strength"])["picks"][0]
    assert low["tier"] == low["tiers"] and low["roll"] == 0
    assert "25% chance to Maim on Hit" in craft(engine, "Vaal Axe", ["Attack Speed"])["text"]


def test_bench_crafts_and_essences(engine):
    engine.call("build_new", className="Witch", level=90)
    crafts = ["crafted: Fire Resistance", "crafted: Cold Resistance", "crafted: Chaos Resistance"]
    result = craft(engine, "Vaal Regalia", ["maximum Life", *crafts])
    assert result["picks"][-1]["mod"] == "Can have up to 3 Crafted Modifiers" and result["picks"][-1]["added"]
    assert "at most two bench crafts" in skipped(result)["crafted: Chaos Resistance"]
    assert "{crafted}{range:0.5}+(29-35)% to Cold Resistance" in result["text"] and result["craftCheck"]["legal"]
    full = craft(engine, "Vaal Regalia", ["Fire Resistance", "Cold Resistance", "crafted: maximum Mana", "crafted: Lightning Resistance"])
    assert "also needs a suffix" in skipped(full)["crafted: Lightning Resistance"]
    first = craft(engine, "Vaal Regalia", ["crafted: Fire Resistance", "Fire Resistance", "crafted: Attack Speed", "bench: Life"])
    assert [pick["source"] for pick in first["picks"]] == ["natural"]
    assert "already used by 'Fire Resistance'" in skipped(first)["crafted: Fire Resistance"]
    assert "no crafted mod on Vaal Regalia" in skipped(first)["crafted: Attack Speed"]
    assert "unknown source 'bench'" in skipped(first)["bench: Life"]
    assert craft(engine, "Vaal Regalia", ["crafted: maximum Life"], itemLevel=10)["picks"][0]["mod"] == "+(71-85) to maximum Life"
    essences = craft(engine, "Vaal Axe", ["essence: Critical Strike Chance", "essence: Attack Speed"])
    assert "only one essence mod" in skipped(essences)["essence: Attack Speed"]


def test_groups_wordings_and_influences(engine):
    engine.call("build_new", className="Witch", level=90)
    ring = craft(engine, "Two-Stone Ring", ["Item Rarity", "Item Rarity", "maximum Life", "crafted: maximum Life"])
    assert groups(ring) == [("ItemFoundRarityIncrease", "Suffix"), ("ItemFoundRarityIncreasePrefix", "Prefix"),
                            ("IncreasedLife", "Prefix")]
    assert "already used by 'maximum Life'" in skipped(ring)["crafted: maximum Life"]
    assert ring["skipped"][0]["alternatives"] and ring["craftCheck"]["legal"]
    jewel = craft(engine, "Cobalt Jewel", ["Spell Damage", "Cast Speed", "maximum Life", "Critical Strike Multiplier"])
    assert [pick["mod"] for pick in jewel["picks"]][0] == "(10-12)% increased Spell Damage"
    assert ("PercentIncreasedLifeForJewel", "Prefix") in groups(jewel)
    assert "(limit 2)" in skipped(jewel)["Critical Strike Multiplier"]
    gem = "Level of Socketed Skill Gems"
    assert "no natural mod on Vaal Regalia" in skipped(craft(engine, "Vaal Regalia", [gem]))[gem]
    shaper = craft(engine, "Vaal Regalia", [gem], influences=["Shaper"])
    assert "Shaper Item" in shaper["text"] and shaper["craftCheck"]["legal"] and shaper["picks"][0]["group"]


def test_refusals_and_what_if(engine):
    engine.call("build_new", className="Witch", level=90)
    for base, mods, message in [("Large Cluster Jewel", ["Life"], "cannot be a rare"), ("Nope", ["Life"], "Unknown item base"),
                                ("Vaal Regalia", [], "Provide 'mods'"), ("Quicksilver Flask", ["Life"], "cannot be a rare")]:
        with pytest.raises(PobError, match=message):
            craft(engine, base, mods)
    operation = {"method": "items_craft_rare", "args": {"base": "Vaal Regalia", "mods": ["maximum Life"], "equip": True}}
    result = engine.call("calc_what_if", operations=[operation])
    assert any("Life" in change for change in result["statChanges"])
    with pytest.raises(PobError, match="Nothing equipped"):
        engine.call("items_get", slot="Body Armour")
