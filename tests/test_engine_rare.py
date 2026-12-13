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
    for base, mods, message in [("Large Cluster Jewel", ["Life"], "Pass cluster as one"), ("Nope", ["Life"], "Unknown item base"),
                                ("Vaal Regalia", [], "Provide 'mods'"), ("Quicksilver Flask", ["Life"], "can be magic at most")]:
        with pytest.raises(PobError, match=message):
            craft(engine, base, mods)
    operation = {"method": "items_craft_rare", "args": {"base": "Vaal Regalia", "mods": ["maximum Life"], "equip": True}}
    result = engine.call("calc_what_if", operations=[operation])
    assert any("Life" in change for change in result["statChanges"])
    with pytest.raises(PobError, match="Nothing equipped"):
        engine.call("items_get", slot="Body Armour")


def test_mods_are_ranked_by_their_gain_on_the_item(engine):
    engine.call("build_new", className="Marauder", level=90)
    text = "Rarity: Rare\nX\nVaal Regalia\nItem Level: 84\n+95 to maximum Life\n+60 to maximum Mana\n+50 to maximum Energy Shield\n+40% to Fire Resistance"
    engine.call("items_equip", text=text, slot="Body Armour")
    ranked = engine.call("items_rank_mods", slot="Body Armour", stat="Life", limit=100)
    top = ranked["results"][0]
    assert top["group"] == "LocalBaseEnergyShieldAndLife" and top["gain"] == 36 and top["fits"] is False
    assert (ranked["prefixes"], ranked["suffixes"], ranked["itemLevel"]) == (3, 1, 84)
    assert not {"IncreasedLife", "FireResistance"} & {entry["group"] for entry in ranked["results"]}
    assert all(entry["fits"] for entry in ranked["results"] if entry["affixType"] == "Suffix")
    gains = [entry["gain"] for entry in ranked["results"]]
    assert gains == sorted(gains, reverse=True)
    hybrid = craft(engine, "Vaal Regalia", [top["request"]])["picks"][0]
    assert hybrid["group"] == top["group"]
    ring = engine.call("items_rank_mods", slot="Ring 1", base="Two-Stone Ring", stat="TotalEHP", limit=5)
    assert ring["results"][0]["group"] == "AllResistances" and ring["prefixes"] == 0 and ring["base"] == "Two-Stone Ring"
    assert len(ring["results"]) == 5 and 0 < ring["results"][0]["gain"] < ring["baseValue"] / 5
    crafted = engine.call("items_rank_mods", slot="Body Armour", stat="Life", source="crafted", limit=3)
    assert all(entry["request"].startswith("crafted: ") for entry in crafted["results"])
    blank = engine.call("items_rank_mods", slot="Body Armour", base="Vaal Regalia", stat="Life", limit=1)
    assert blank["prefixes"] == 0 and blank["results"][0]["group"] == "IncreasedLife"
    engine.call("items_equip_unique", name="Kaom's Heart")
    for args, message in [({"slot": "Body Armour"}, "is unique; pass 'base'"), ({"slot": "Helmet"}, "Nothing equipped in 'Helmet'"),
                          ({"slot": "Helmet", "base": "Two-Stone Ring"}, "cannot be equipped"),
                          ({"slot": "Body Armour", "base": "Vaal Regalia", "source": "bench"}, "source must be")]:
        with pytest.raises(PobError, match=message):
            engine.call("items_rank_mods", **args)


def test_full_dps_ranking_uses_the_full_calculation(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Rare\nX\nVaal Axe\nItem Level: 84\n+20 to Strength", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Heavy Strike"], setMain=True, includeInFullDPS=True)
    ranked = engine.call("items_rank_mods", slot="Weapon 1", stat="FullDPS", limit=3)
    assert ranked["stat"] == "FullDPS" and ranked["baseValue"] > 0 and ranked["results"][0]["gain"] > 0


def test_magic_items_and_flasks(engine):
    engine.call("build_new", className="Witch", level=90)
    flask = craft(engine, "Quicksilver Flask", ["Movement Speed during Effect", "increased Duration", "Charges used"],
                  rarity="magic", equip=True, slot="Flask 1")
    assert flask["text"].startswith("Rarity: Magic\nQuicksilver Flask\nItem Level: 84\nQuality: 20\n")
    assert (flask["prefixes"], flask["suffixes"], flask["limit"]) == (1, 1, 1) and flask["craftCheck"]["legal"]
    assert "no free prefix left" in skipped(flask)["Charges used"] and flask["slot"] == "Flask 1"
    named = craft(engine, "Vaal Regalia", ["maximum Life", "crafted: Fire Resistance", "crafted: Cold Resistance"], rarity="magic",
                  name="Healthy Vaal Regalia")
    assert named["text"].startswith("Rarity: Magic\nHealthy Vaal Regalia\nVaal Regalia\n") and named["craftCheck"]["legal"]
    assert "a magic item takes one bench craft" in skipped(named)["crafted: Cold Resistance"]
    assert all(pick["mod"] != "Can have up to 3 Crafted Modifiers" for pick in named["picks"])
    ranked = engine.call("items_rank_mods", slot="Flask 2", base="Quicksilver Flask", stat="Speed", limit=3)
    assert ranked["base"] == "Quicksilver Flask" and ranked["results"] and ranked["limits"] == {"prefixes": 1, "suffixes": 1}
    for base, rarity, message in [("Quicksilver Flask", "rare", "can be magic at most"), ("Vaal Regalia", "unique", "rarity must be")]:
        with pytest.raises(PobError, match=message):
            craft(engine, base, ["Life"], rarity=rarity)


def test_enchants_count_as_implicit_lines(engine):
    engine.call("build_new", className="Witch", level=90)
    amulet = craft(engine, "Onyx Amulet", ["maximum Life"], enchants=["Allocates Constitution"], equip=True)
    assert "Implicits: 2\n{enchant}Allocates Constitution\n{range:0.5}+(10-16) to all Attributes\n" in amulet["text"]
    assert engine.call("items_get", slot="Amulet")["enchants"] == ["Allocates Constitution (enchant)"]
    assert amulet["craftCheck"]["legal"]
    assert not [w for w in engine.call("build_info")["warnings"] if "anoint" in w]
    tagged = craft(engine, "Onyx Amulet", ["maximum Life"], enchants=["{enchant}Allocates Constitution"])["text"]
    assert "Implicits: 2\n{enchant}Allocates Constitution\n" in tagged
