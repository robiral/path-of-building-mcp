"""Estimates for lines about extra areas, impale payouts and damage that grows per hit."""

from __future__ import annotations

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine

CALL_OF_STEEL = "Call of Steel causes 50% increased Reflected Damage"
REMOVAL = "Impales removed this way multiply their Reflected Damage for this Hit by the number of Hits they have left"
STEEL_SPIRIT = ("With at least 40 Dexterity in Radius, each Spectral Throw Projectile gains {}% increased Damage each "
                "time it Hits")
CASCADE = "Supported Area of Effect Skills also affect areas in front of and behind the targeted area"
AWAKENED = "Supported Area of Effect Skills also affect areas in front of, behind,"


def estimates(engine, query):
    result = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return {f["line"]: f["model"]["estimate"] for f in result if (f.get("model") or {}).get("estimate")}


def stats(engine, *names):
    return engine.call("calc_stats", stats=list(names))["values"]


def impale_build(engine):
    engine.call("build_new", className="Duelist", level=90)
    engine.call("items_equip", text="Rarity: Normal\nVaal Axe", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Rare\nSteel Test\nIron Ring\n{CALL_OF_STEEL}\n{REMOVAL}\n{STEEL_SPIRIT.format(5)}")


def test_impale_lines_pay_each_impale_once_per_hit_it_has_left(engine):
    impale_build(engine)
    assert "impales the main skill" in estimates(engine, "Call of Steel")[CALL_OF_STEEL]["how"]
    engine.call("skills_add_group", gems=["Cyclone", "Impale"], setMain=True)
    found = estimates(engine, "Call of Steel") | estimates(engine, "Impales removed")
    out = stats(engine, "ImpaleStacks")
    lua = "local o = POBMCP.util.output(); return o.MainHand.impaleStoredHitAvg * (o.MainHand.ImpaleModifier - 1)"
    per_impale = lua_exec(engine, lua) / out["ImpaleStacks"]
    call = found[CALL_OF_STEEL]["values"]
    assert call["impales"] == out["ImpaleStacks"] == 5
    assert call["impaleDamagePerHitEach"] == pytest.approx(per_impale, abs=0.01)
    assert call["reflectedPerUseOnOneEnemy"] == pytest.approx(per_impale * 15, abs=0.05)
    assert call["addedByThisLine"] == pytest.approx(per_impale * 15 * 0.5, abs=0.05)
    removal = found[REMOVAL]["values"]
    assert removal["burstPerRemoval"] == pytest.approx(per_impale * 15, abs=0.05) and removal["sustainedChange"] == 0


def test_steel_spirit_averages_the_out_and_back_hits_of_spectral_throw(engine):
    impale_build(engine)
    engine.call("skills_add_group", gems=["Cyclone"], setMain=True)
    assert "Spectral Throw the main skill" in estimates(engine, "Spectral Throw")[STEEL_SPIRIT.format(5)]["how"]
    engine.call("skills_add_group", gems=["Spectral Throw of Materialising"], setMain=True)
    found = estimates(engine, "Spectral Throw")[STEEL_SPIRIT.format(5)]
    assert found["customMod"] == "2% increased Damage" and found["values"]["averageIncreased"] == 2.5
    assert found["values"]["hitsOnOneTarget"] == 2 and "rounds the average down" in found["how"]
    before = stats(engine, "TotalDPS")["TotalDPS"]
    engine.call("config_custom_mods", text="100% increased Damage")
    doubled = stats(engine, "TotalDPS")["TotalDPS"]
    engine.call("config_custom_mods", text=found["customMod"])
    gain = (stats(engine, "TotalDPS")["TotalDPS"] - doubled) / (doubled - before)
    assert gain == pytest.approx(0.02, rel=0.02)


def test_spell_cascade_counts_every_area_on_one_large_target(engine):
    engine.call("build_new", className="Templar", level=90)
    engine.call("skills_add_group", gems=["Firestorm", "Spell Cascade"])
    engine.call("skills_add_group", gems=["Firestorm", "Awakened Spell Cascade"], setMain=True)
    found = estimates(engine, "areas in front")
    assert "main skill" in found[CASCADE]["how"] and "customMod" not in found[CASCADE]
    awakened = found[AWAKENED]
    dps = stats(engine, "TotalDPS")["TotalDPS"]
    assert awakened["customMod"] == "400% more Damage" and awakened["values"]["hitsPerCastOnOneTarget"] == 5
    assert awakened["values"]["dpsIfEveryAreaHits"] == pytest.approx(dps * 5, rel=1e-3)
    engine.call("config_custom_mods", text=awakened["customMod"])
    assert stats(engine, "TotalDPS")["TotalDPS"] == pytest.approx(dps * 5, rel=1e-3)
    engine.call("config_custom_mods", mode="clear")
    engine.call("skills_set_main", group=1)
    assert found[CASCADE] != estimates(engine, "areas in front")[CASCADE]
    assert estimates(engine, "areas in front")[CASCADE]["values"]["hitsPerCastOnOneTarget"] == 3


def test_steel_spirit_needs_no_rounding_for_an_even_percent(engine):
    engine.call("build_new", className="Duelist", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nEven Test\nIron Ring\n{STEEL_SPIRIT.format(4)}")
    engine.call("skills_add_group", gems=["Spectral Throw"], setMain=True)
    found = estimates(engine, "Spectral Throw")[STEEL_SPIRIT.format(4)]
    assert found["customMod"] == "2% increased Damage" and "rounds" not in found["how"]


CRUEL_RETORT = "Every fourth Retaliation Skill you use always Critically Strikes"
CRUEL_RETORT_NODE = 15226


def test_every_fourth_retaliation_skill_crits(engine):
    engine.call("build_new", className="Templar", level=90)
    engine.call("tree_allocate", nodes=[CRUEL_RETORT_NODE])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "Retaliation skill the main skill" in estimates(engine, CRUEL_RETORT)[CRUEL_RETORT]["how"]
    engine.call("skills_add_group", gems=["Divine Retribution"], setMain=True)
    engine.call("config_custom_mods", text="+40% to Critical Strike Multiplier\n200% increased Critical Strike Chance")
    chance = lua_exec(engine, "return POBMCP.util.output().CritChance") / 100
    crit = lua_exec(engine, "return POBMCP.util.output().CritMultiplier")
    dps = lua_exec(engine, "return POBMCP.util.output().TotalDPS")
    assert 0 < chance < 1 and crit > 1.5
    values = estimates(engine, CRUEL_RETORT)[CRUEL_RETORT]["values"]
    effect = 1 - chance + chance * crit
    multiplier = (crit / 4 + effect * 3 / 4) / effect
    assert values["averageCritChance"] == pytest.approx(25 + 75 * chance, abs=0.01)
    assert values["hitDamageMultiplier"] == pytest.approx(multiplier, abs=1e-3)
    assert values["dpsWithGuaranteedCrits"] == pytest.approx(dps * multiplier, rel=1e-3)
