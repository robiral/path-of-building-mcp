"""Ailments the build inflicts that are reflected to it, or shocks it reflects, become PoB Configuration options."""

from __future__ import annotations

import math

import pytest
from test_engine_estimates import stats
from test_engine_events import estimates

pytestmark = pytest.mark.engine

BLEED_LINE = "Bleeding you inflict is Reflected to you"
POISON_LINE = "Poison you inflict is Reflected to you if you have fewer than 100 Poisons on you"


def test_golden_rule_reflects_the_bleeds_and_poisons_the_main_skill_inflicts(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Rare\nRule Test\nIron Ring\n{BLEED_LINE}\n{POISON_LINE}\n"
                "+1% to Chaos Resistance per Poison on you")
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    found = estimates(engine, "Reflected to you")
    assert stats(engine, "BleedChance")["BleedChance"] > 0 and "config" not in found[POISON_LINE]
    assert found[BLEED_LINE]["config"] == {"conditionBleeding": True}
    engine.call("config_custom_mods", text="100% chance to Poison on Hit\n100% increased Poison Duration\n"
                "100% increased Attack Speed")
    found = estimates(engine, "Reflected to you")
    stacks = stats(engine, "PoisonStacks")["PoisonStacks"]
    poison = found[POISON_LINE]
    assert stacks >= 2 and poison["values"]["poisonsOnEnemy"] == pytest.approx(stacks, abs=0.01)
    assert poison["config"] == {"conditionPoisoned": True, "multiplierPoisonOnSelf": math.floor(stacks)}
    before = stats(engine, "ChaosResist")["ChaosResist"]
    engine.call("config_set", values=poison["config"])
    assert stats(engine, "ChaosResist")["ChaosResist"] == before + math.floor(stacks)


def test_reflected_poisons_stop_at_the_line_cap(engine):
    line = "Poison you inflict is Reflected to you if you have fewer than 2 Poisons on you"
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Rare\nCap Test\nIron Ring\n{line}")
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    engine.call("config_custom_mods", text="100% chance to Poison on Hit\n300% increased Poison Duration")
    assert stats(engine, "PoisonStacks")["PoisonStacks"] > 2
    assert estimates(engine, "Reflected to you")[line]["config"]["multiplierPoisonOnSelf"] == 2


@pytest.mark.parametrize(("gem", "line", "config"), [
    ("Fireball", "Ignites you cause are reflected back to you", {"conditionIgnited": True}),
    ("Fireball", "Elemental Ailments you inflict are Reflected to you", {"conditionIgnited": True}),
    ("Arc", "Shocks you cause are reflected back to you", {"conditionShocked": True}),
    ("Fireball", "Shocks you cause are reflected back to you", None),
])
def test_elemental_ailments_the_main_skill_inflicts_are_suffered(engine, gem, line, config):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nAilment Test\nIron Ring\n{line}")
    engine.call("skills_add_group", gems=[gem], setMain=True)
    assert estimates(engine, "to you")[line].get("config") == config


TRAVEL_LINES = ("Poison you inflict with Travel Skills is Reflected to you if you", "have fewer than 5 Poisons on you")


def test_wrapped_travel_poison_line_is_estimated_from_its_whole_text(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text="Rarity: Rare\nStep Test\nIron Ring\n" + "\n".join(TRAVEL_LINES))
    engine.call("config_custom_mods", text="100% chance to Poison on Hit")
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    found = estimates(engine, "Poison")
    assert found[TRAVEL_LINES[0]]["values"] == {"poisonCap": 5} and found[TRAVEL_LINES[1]] == found[TRAVEL_LINES[0]]
    engine.call("skills_add_group", gems=["Whirling Blades"], setMain=True)
    stacks = stats(engine, "PoisonStacks")["PoisonStacks"]
    config = estimates(engine, "Poison")[TRAVEL_LINES[0]]["config"]
    assert stacks > 0 and config == {"conditionPoisoned": True, "multiplierPoisonOnSelf": math.floor(min(stacks, 5))}


def after_prevention(values, kind):
    return values[kind + "Reflect"]["reflectedPerHitAfterPrevention"]


def test_reflect_immunity_lines_prevent_all_of_it(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text="Rarity: Rare\nTerror Test\nIron Ring\n"
                "Immune to Reflected Damage if you've cast Punishment in the past 10 seconds")
    engine.call("config_custom_mods", text="Adds 10 to 20 Fire Damage to Attacks")
    engine.call("skills_add_group", gems=["Double Strike", "Awakened Elemental Damage with Attacks"], setMain=True)
    found = estimates(engine, "Reflected")
    immune = found["Immune to Reflected Damage if you've cast Punishment in the past 10 seconds"]["values"]
    elemental = found["Elemental Damage from Supported Skills cannot be Reflected"]["values"]
    assert immune["prevented"] == 100 and elemental["prevented"] == 100 and "physicalReflect" not in elemental
    assert immune["physicalReflect"]["reflectedPerHit"] > 0 and elemental["elementalReflect"]["reflectedPerHit"] > 0
    assert after_prevention(immune, "physical") == after_prevention(elemental, "elemental") == 0


def test_herald_of_ice_explosion_cannot_be_reflected_when_it_is_main(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Herald of Ice"])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "values" not in (estimates(engine, "cannot be Reflected").get("Damage cannot be Reflected") or {})
    engine.call("skills_set_main", group=1)
    values = estimates(engine, "cannot be Reflected")["Damage cannot be Reflected"]["values"]
    assert values["elementalReflect"]["reflectedPerHit"] > 0 and after_prevention(values, "elemental") == 0


def test_shocks_reflected_from_you_shock_the_enemy(engine):
    line = "Reflect Shocks applied to you to all Enemies within 3.0 metres"
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nVisage Test\nIron Ring\n{line}")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert estimates(engine, "Reflect Shocks")[line]["values"] == {"youAreShocked": False}
    engine.call("config_set", values={"conditionShocked": True, "conditionPlayerShockEffect": 30})
    found = estimates(engine, "Reflect Shocks")[line]
    assert found["config"] == {"conditionEnemyShocked": True, "conditionShockEffect": 30}


def test_life_leeched_from_damage_reflected_to_melee_attackers(engine):
    leech = "100% of Damage you Reflect to Enemies when Hit is leeched as Life"
    engine.call("build_new", className="Duelist", level=90)
    engine.call("items_equip_unique", name="Crown of the Pale King")
    engine.call("items_equip", text="Rarity: Rare\nThorn Test\nIron Ring\nVariant: Kept\nVariant: Dropped\n"
                "Selected Variant: 1\nImplicits: 1\nReflects 5 Physical Damage to Melee Attackers\n"
                "Reflects 10 Physical Damage to Melee Attackers\n"
                "{variant:2}Reflects 1000 Physical Damage to Melee Attackers", slot="Ring 1")
    engine.call("items_equip", text="Rarity: Rare\nSocket Test\nViridian Jewel\n"
                "Reflects 1000 Physical Damage to Melee Attackers", slot="Jewel 36634")
    values = estimates(engine, "leeched as Life")[leech]["values"]
    assert values["reflectedPerMeleeHitTaken"] == 140 and values["lifePerMeleeHitTaken"] == 140
    assert values["maxLifeLeechRate"] == pytest.approx(stats(engine, "MaxLifeLeechRate")["MaxLifeLeechRate"], abs=0.01)
    engine.call("items_equip", text="Rarity: Rare\nSwap\nRusted Sword\nReflects 50 Physical Damage to Melee Attackers",
                slot="Weapon 1 Swap")
    assert estimates(engine, "leeched as Life")[leech]["values"] == values
    engine.call("items_weapon_swap", set=2)
    assert estimates(engine, "leeched as Life")[leech]["values"]["lifePerMeleeHitTaken"] == 190
    engine.call("items_weapon_swap", set=1)
    engine.call("items_equip_unique", name="Crown of the Pale King", variant="Pre 3.19.0")
    values = estimates(engine, "leeched as Life")["30% of Damage you Reflect to Enemies when Hit is leeched as Life"]["values"]
    assert values["lifePerMeleeHitTaken"] == pytest.approx(140 * 0.3, abs=0.01)
