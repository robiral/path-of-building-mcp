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


LIGHTNING_BAN = "With 40 total Dexterity and Strength in Radius, Prismatic Skills cannot choose Lightning"
FIRE_BAN = "With 40 total Intelligence and Dexterity in Radius, Prismatic Skills cannot choose Fire"
COLD_BAN = "With 40 total Strength and Intelligence in Radius, Prismatic Skills cannot choose Cold"
UNDER_40 = "under 40 of the two attributes on passives in this jewel's radius: the line does nothing here"
ALL_BANNED = ("every element is banned, which only the config ignoreJewelLimits allows (the game limits Combat "
              "Focus to 2): the skill cannot choose one")


def part_dps(engine, group, *parts):
    found = {}
    for part in parts:
        engine.call("skills_set_main", group=group, part=part)
        found[part] = lua_exec(engine, "return POBMCP.util.output().TotalDPS or 0")
    return found


def part_numbers(found):
    return {name: part["part"] for name, part in found["values"]["parts"].items()}


def combat_focus(engine, colour, socket):
    engine.call("items_equip_unique", name=f"Combat Focus, {colour} Jewel", slot=f"Jewel {socket}")


def test_combat_focus_averages_prismatic_skills_over_the_elements_left(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("tree_allocate", nodes=[34483, 36634, 33989, 61834])
    combat_focus(engine, "Viridian", 36634)
    assert estimates(engine, "Prismatic")[LIGHTNING_BAN] == {"values": {"attributesInRadius": 10}, "how": UNDER_40}
    combat_focus(engine, "Viridian", 34483)
    assert "make Elemental Hit, Wild Strike or Tornado" in estimates(engine, "Prismatic")[LIGHTNING_BAN]["how"]
    engine.call("items_equip_unique", name="Quill Rain")
    engine.call("skills_add_group", gems=["Blink Arrow of Prismatic Clones"], setMain=True)
    assert "make Elemental Hit, Wild Strike or Tornado" in estimates(engine, "Prismatic")[LIGHTNING_BAN]["how"]
    engine.call("items_remove", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Elemental Hit"], setMain=True)
    dps = part_dps(engine, 3, 6, 5, 4, 3, 2, 1)
    found = estimates(engine, "Prismatic")[LIGHTNING_BAN]
    assert found["values"]["attributesInRadius"] == 60 and found["values"]["pobDPS"] == pytest.approx(dps[1], abs=0.01)
    assert part_numbers(found) == {"Fire Attack": 1, "Cold Attack": 3}
    assert found["values"]["parts"]["Cold Attack"]["dps"] == pytest.approx(dps[3], abs=0.01) and dps[1] != dps[3]
    assert found["values"]["dpsAveragedOverElements"] == pytest.approx((dps[1] + dps[3]) / 2, abs=0.01)
    assert found["how"].startswith("the skill picks Fire or Cold with equal chance; hit DPS only")
    assert "no longer" not in found["how"]
    assert lua_exec(engine, "return POBMCP.util.env().player.mainSkill.activeEffect.srcInstance.skillPart") == 1
    engine.call("skills_set_main", group=3, part=6)
    found = estimates(engine, "Prismatic")[LIGHTNING_BAN]
    assert part_numbers(found) == {"Fire AoE": 2, "Cold AoE": 4}
    assert found["values"]["dpsAveragedOverElements"] == pytest.approx((dps[2] + dps[4]) / 2, abs=0.01)
    assert found["how"].endswith("the selected part is one the skill can no longer choose: pick another with "
                                   "set_main_skill part")
    engine.call("items_remove", slot="Jewel 36634")
    combat_focus(engine, "Cobalt", 33989)
    cold = part_dps(engine, 3, 3)[3]
    found = estimates(engine, "Prismatic")
    for line, attributes in ((LIGHTNING_BAN, 60), (FIRE_BAN, 90)):
        assert found[line]["values"]["attributesInRadius"] == attributes
        assert found[line]["values"]["parts"] == {"Cold Attack": {"part": 3, "dps": pytest.approx(cold, abs=0.01)}}
        assert found[line]["values"]["dpsAveragedOverElements"] == pytest.approx(cold, abs=0.01)
        assert found[line]["how"].startswith("the skill always chooses Cold; hit DPS only")


def test_combat_focus_limit_and_wild_strike_parts(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("tree_allocate", nodes=[26196, 33989, 61834])
    combat_focus(engine, "Viridian", 26196)
    combat_focus(engine, "Cobalt", 33989)
    engine.call("skills_add_group", gems=["Wild Strike"], setMain=True)
    found = estimates(engine, "Prismatic")
    assert found[LIGHTNING_BAN]["values"]["attributesInRadius"] == 40
    assert found[FIRE_BAN]["values"]["parts"] == {"Cold hit": {"part": 5, "dps": 0}}
    assert found[FIRE_BAN]["values"]["dpsAveragedOverElements"] == 0
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    wave = part_dps(engine, 1, 6)[6]
    found = estimates(engine, "Prismatic")[FIRE_BAN]
    assert found["values"]["parts"] == {"Icy wave": {"part": 6, "dps": pytest.approx(wave, abs=0.01)}} and wave > 0
    combat_focus(engine, "Crimson", 61834)
    left_out = estimates(engine, "Prismatic")[COLD_BAN]
    assert left_out == {"how": "PoB leaves this jewel out: Combat Focus is Limited to 2, so the line does nothing here"}
    engine.call("config_set", values={"ignoreJewelLimits": True})
    found = estimates(engine, "Prismatic")
    assert found[COLD_BAN] == {"values": {"attributesInRadius": 60}, "how": ALL_BANNED}
    engine.call("skills_update_group", index=1, gems=["Wild Strike", "Prismatic Burst"])
    engine.call("skills_set_main", group=1, skill="Prismatic Burst")
    burst = estimates(engine, "Prismatic")[FIRE_BAN]["how"]
    assert burst.startswith("Prismatic Burst favours the element of your highest")


TRAP_REPEAT = "10% Chance for Traps to Trigger an additional time"
BLASTING_REPEAT = "50% Chance for Trap to Trigger an additional time"
MINE_REPEAT = "Mines have a 15% chance to be Detonated an Additional Time"
ROD_REPEAT = "Mines can be Detonated an additional time"


def repeat_models(engine):
    found = engine.call("data_coverage", scope="build", query="additional time", limit=20)["findings"]
    return {f["line"]: f["model"] for f in found}


def assert_repeats(model, uses, engine):
    dps = lua_exec(engine, "return POBMCP.util.output().TotalDPS")
    assert model["estimate"]["values"] == {"usesPer": uses, "pobDPS": pytest.approx(dps, abs=0.01),
                                           "dpsWithRepeats": pytest.approx(dps * uses, abs=0.01)}
    assert model["outsideCalc"]["category"] == "not simulated" and "config" not in model


def test_traps_and_mines_used_an_additional_time(engine):
    engine.call("build_new", className="Shadow", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("tree_allocate", nodes=["Clever Construction", "Efficient Explosives"])
    models = repeat_models(engine)
    for line, noun in ((TRAP_REPEAT, "trap"), (MINE_REPEAT, "mine")):
        how = f"make a {noun} skill the main skill (set_main_skill) for its numbers"
        assert models[line]["estimate"] == {"how": how}
    engine.call("skills_add_group", gems=["Fire Trap"], setMain=True)
    engine.call("skills_add_group", gems=["Fire Trap of Blasting"])
    models = repeat_models(engine)
    assert_repeats(models[TRAP_REPEAT], 1.1, engine)
    assert models[BLASTING_REPEAT]["estimate"]["how"].startswith("make Fire Trap of Blasting")
    assert models[MINE_REPEAT]["estimate"]["how"].startswith("make a mine skill")
    engine.call("skills_set_main", group=3)
    assert_repeats(repeat_models(engine)[BLASTING_REPEAT], 1.5, engine)
    engine.call("skills_add_group", gems=["Stormblast Mine"], setMain=True)
    assert_repeats(repeat_models(engine)[MINE_REPEAT], 1.15, engine)
    engine.call("items_equip_unique", name="Tremor Rod")
    assert_repeats(repeat_models(engine)[ROD_REPEAT], 2, engine)
