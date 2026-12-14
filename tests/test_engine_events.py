"""Event lines whose rate the build sets (hits, casts, flask effects, enemy level) get numbers from PoB's output."""

from __future__ import annotations

import math

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine


def estimates(engine, query, scope="build"):
    result = engine.call("data_coverage", scope=scope, query=query, limit=20)["findings"]
    return {f["line"]: f["model"]["estimate"] for f in result if (f.get("model") or {}).get("estimate")}


def stats(engine, *names):
    return engine.call("calc_stats", stats=list(names))["values"]


def test_divine_charges_give_divinity_uptime_from_the_hit_rate(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    engine.call("items_equip_unique", name="Garb of the Ephemeral")
    fast = estimates(engine, "Divine Charge on Hit")["Gain a Divine Charge on Hit"]
    assert fast["config"] == {"buffDivinity": True} and fast["values"]["divinityUptime"] == 1
    assert estimates(engine, "maximum Divine Charges")["+10 to maximum Divine Charges"] == fast
    assert fast["values"]["secondsToMaximumCharges"] == pytest.approx(10 / fast["values"]["hitsPerSecond"], abs=0.05)
    engine.call("config_custom_mods", text="78% reduced Cast Speed")
    slow = estimates(engine, "Divine Charge on Hit")["Gain a Divine Charge on Hit"]
    uptime = slow["values"]["hitsPerSecond"]
    assert uptime < 1 and slow["values"]["divinityUptime"] == pytest.approx(uptime, abs=0.01)
    more = round(75 * uptime)
    assert slow["customMod"].startswith(f"{more}% more Elemental Damage")
    before = stats(engine, "TotalDPS")["TotalDPS"]
    engine.call("config_custom_mods", text=slow["customMod"])
    assert stats(engine, "TotalDPS")["TotalDPS"] / before == pytest.approx(1 + more / 100, rel=0.001)


def test_last_breath_and_upfront_cost_lines_use_the_main_skill_cost(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    engine.call("items_equip_unique", name="Zerphi's Last Breath")
    engine.call("items_equip_unique", name="Tawhanuku's Timing")
    values = stats(engine, "ManaCost", "Speed", "LifeRegen")
    line, breath = next(iter(estimates(engine, "Last Breath").items()))
    percent = int(line.split("for ")[1].split("%")[0])
    assert breath["values"]["lifePerSecond"] == pytest.approx(percent / 100 * values["ManaCost"], abs=0.01)
    engine.call("config_custom_mods", text=breath["customMod"])
    assert stats(engine, "LifeRegen")["LifeRegen"] - values["LifeRegen"] == pytest.approx(
        breath["values"]["lifePerSecond"], abs=0.1)
    timing = estimates(engine, "Upfront")["Spells cause you to gain Energy Shield equal to their Upfront"]
    assert timing["values"]["perUse"] == pytest.approx(values["ManaCost"] / 3, abs=0.01)
    assert timing["values"]["perSecond"] == pytest.approx(values["ManaCost"] / 3 * values["Speed"], abs=0.05)
    assert estimates(engine, "third time")["Cost every third time you Pay it"]["customMod"] == timing["customMod"]
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    attack = estimates(engine, "Upfront")["Spells cause you to gain Energy Shield equal to their Upfront"]
    assert "customMod" not in attack and "spell" in attack["how"]


def test_ward_restores_follow_the_hit_rate_including_misses_and_extra_hits(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text="Rarity: Rare\nWard Test\nIron Ring\n5% chance to Restore your Ward on Hit")
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    values = estimates(engine, "Restore your Ward")["5% chance to Restore your Ward on Hit"]["values"]
    hit = stats(engine, "Speed", "HitChance")
    assert hit["HitChance"] < 50
    assert values["restoresPerSecond"] == pytest.approx(hit["Speed"] * 2 * hit["HitChance"] / 100 * 0.05, abs=0.005)


def test_coruscating_elixir_and_malachai_mark(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name="Coruscating Elixir")
    life = stats(engine, "Life")["Life"]
    lines = estimates(engine, "Coruscating")
    assert lines["Removes all but one Life on use"]["values"]["lifeRemovedPerUse"] == life - 1
    shield = lines["Removed life is Regenerated as Energy Shield over 2 seconds"]
    assert shield["values"]["energyShieldPerSecond"] == pytest.approx((life - 1) / 2, abs=0.01)
    malachai = estimates(engine, "in sequence", scope="uniques")[
        "Grants Malachai's Endurance, Frenzy and Power for 6 seconds each, in sequence"]
    assert malachai["values"] == {"uptimeEach": 0.33, "cycleSeconds": 18}


def test_infernal_cry_explosion_uses_the_monster_life_at_the_enemy_level(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("skills_add_group", gems=["Infernal Cry"], setMain=True)
    line = "Explosion deals Base Fire Damage equal to 8% of the Monster's maximum Life"
    for level in (84, 70):
        engine.call("config_set", values={"enemyLevel": level})
        values = estimates(engine, "Monster's maximum Life")[line]["values"]
        life = float(lua_exec(engine, f"return data.monsterLifeTable[{level}] * data.mapLevelLifeMult[{level}]"))
        assert values["enemyLevel"] == level
        assert values["explosionBaseFireDamage"] == pytest.approx(0.08 * life, abs=0.01)


REFLECT_RING = "Rarity: Rare\nReflect Test\nIron Ring\nPrevent +60% of Reflected Physical Damage\nPrevent +50% of Reflected Damage"


def test_reflect_map_mods_return_a_share_of_the_main_hit_and_prevention_cuts_it(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip_unique", name="Hiltless")
    engine.call("items_equip", text=REFLECT_RING)
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    hit = float(lua_exec(engine, "return POBMCP.util.output().MainHand.AverageHit"))
    rate = stats(engine, "Speed", "HitChance")
    hits = rate["Speed"] * rate["HitChance"] / 100 * 2
    lines = estimates(engine, "Reflect")
    physical = lines["Prevent +60% of Reflected Physical Damage"]["values"]["physicalReflect"]
    assert physical["mapReflectPercent"] == 18
    assert physical["reflectedPerHit"] == pytest.approx(0.18 * hit, abs=0.01)
    assert physical["reflectedPerHitAfterPrevention"] == pytest.approx(0.18 * hit * 0.4, abs=0.01)
    assert physical["reflectedPerSecondAfterPrevention"] == pytest.approx(0.18 * hit * 0.4 * hits, abs=0.05)
    both = lines["Prevent +50% of Reflected Damage"]["values"]
    assert both["elementalReflect"]["reflectedPerHit"] == 0
    assert both["physicalReflect"]["reflectedPerHitAfterPrevention"] == pytest.approx(0.18 * hit * 0.5, abs=0.01)
    hiltless = lines["Enemies you Attack Reflect 100 Physical Damage to you"]["values"]
    assert hiltless["perSecond"] == pytest.approx(100 * hits, abs=0.5)
    engine.call("config_set", values={"multiplierMapModTier": "LOW", "multiplierMapModEffect": 50})
    low = estimates(engine, "Reflected Physical")["Prevent +60% of Reflected Physical Damage"]["values"]
    assert low["physicalReflect"]["mapReflectPercent"] == 19.5
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    spell = estimates(engine, "Enemies you Attack")["Enemies you Attack Reflect 100 Physical Damage to you"]
    assert "perSecond" not in spell["values"] and "attack" in spell["how"]


def test_kalisa_area_uptime_and_void_shots_follow_the_main_skill(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    engine.call("items_equip_unique", name="Replica Kalisa's Grace")
    line = "Gain 40% increased Area of Effect for 2 seconds after Spending a total of 800 Mana"
    kalisa = estimates(engine, "after Spending")[line]
    use = stats(engine, "ManaCost", "Speed")
    uptime = min(1, 2 * use["ManaCost"] * use["Speed"] / 800)
    assert kalisa["values"]["uptime"] == pytest.approx(uptime, abs=0.005)
    assert kalisa["customMod"] == f"{round(40 * uptime)}% increased Area of Effect"
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nShort Bow", slot="Weapon 1")
    engine.call("items_equip_unique", name="Voidfletcher")
    engine.call("skills_add_group", gems=["Lightning Arrow"], setMain=True)
    void = estimates(engine, "Void Charge every")["Gain a Void Charge every second"]["values"]
    assert void["voidChargesPerSecond"] == 1
    assert void["voidShotsPerSecond"] == min(1, stats(engine, "Speed")["Speed"])
    bound = estimates(engine, "one of the following", scope="uniques")
    assert bound["Every 5 seconds, gain one of the following for 5 seconds:"]["values"]["uptimeEach"] == 0.17


VALOUR_RING = ("Rarity: Rare\nValour Test\nIron Ring\nGain 5 Valour when you Warcry, if able\n"
               "When a Minion within 4 metres dies, gain Rotten Bulwark equal to 9% of its maximum Life")


def test_valour_per_warcry_and_rotten_bulwark_per_minion_death(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=VALOUR_RING)
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True)
    lines = estimates(engine, "Valour when you Warcry")
    assert "valourPerSecond" not in lines["Gain 5 Valour when you Warcry, if able"]["values"]
    engine.call("skills_add_group", gems=["Infernal Cry"])
    valour = estimates(engine, "Valour when you Warcry")["Gain 5 Valour when you Warcry, if able"]["values"]
    cooldown = float(lua_exec(engine, "for _, s in ipairs(POBMCP.util.env().player.activeSkillList) do "
                                      "if s.skillTypes[SkillType.Warcry] then local c = calcSkillCooldown(s.skillModList, "
                                      "s.skillCfg, s.skillData) return c end end"))
    assert valour["valourPerSecond"] == pytest.approx(5 / cooldown, abs=0.01)
    bulwark = estimates(engine, "Rotten Bulwark")[
        "When a Minion within 4 metres dies, gain Rotten Bulwark equal to 9% of its maximum Life"]["values"]
    minion_life = engine.call("calc_stats", stats=["Life"], actor="minion")["values"]["Life"]
    assert bulwark["perEvent"] == pytest.approx(0.09 * minion_life, abs=0.01)



@pytest.mark.parametrize("line, souls", [("Gain 1 Vaal Soul per second", 1), ("Gain 2 Vaal Souls per second", 2)])
def test_vaal_soul_rate_gives_uses_after_soul_gain_prevention(engine, line, souls):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nSoul Test\nIron Ring\n{line}")
    engine.call("skills_add_group", gems=["Vaal Righteous Fire"])
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    assert estimates(engine, "Vaal Soul")[line]["values"] == {"soulsPerSecond": souls}
    engine.call("skills_set_main", group=1)
    values = estimates(engine, "Vaal Soul")[line]["values"]
    pob = stats(engine, "SoulCost", "SoulGainPreventionDuration", "Duration")
    cycle = pob["SoulGainPreventionDuration"] + pob["SoulCost"] / souls
    assert values["soulCost"] == pob["SoulCost"] and values["secondsPerUse"] == pytest.approx(cycle, abs=0.01)
    assert values["usesPerMinute"] == pytest.approx(60 / cycle, abs=0.01)
    assert values["uptime"] == pytest.approx(pob["Duration"] / cycle, abs=0.01)


MOMENTUM_LINE = "Gain 1 Momentum when you Use a Supported Skill"


def test_momentum_reports_pob_average_and_swiftness_rate(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Double Strike", "Momentum"], setMain=True)
    values = estimates(engine, "Momentum when you Use")[MOMENTUM_LINE]["values"]
    speed = stats(engine, "Speed")["Speed"]
    assert values["maximumMomentum"] >= 3 and 0 < values["pobAverageMomentum"] <= values["maximumMomentum"]
    assert values["swiftnessPerSecond"] == pytest.approx(speed / values["maximumMomentum"], abs=0.01)
    engine.call("config_set", values={"MomentumStacks": 1})
    assert estimates(engine, "Momentum when you Use")[MOMENTUM_LINE]["values"]["pobAverageMomentum"] == 1


def test_bitterblood_fills_from_life_spent_and_baryatic_tension_from_life(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    engine.call("items_equip_unique", name="Veil of Flesh")
    engine.call("items_equip", text="Rarity: Rare\nTension Test\nIron Ring\n"
                "Maximum Baryatic Tension is equal to 30% of maximum Life")
    values = estimates(engine, "Bitterblood")["Maximum Bitterblood is equal to your Maximum Life"]["values"]
    pob = stats(engine, "Life", "LifeCost", "Speed")
    rate = pob["LifeCost"] * pob["Speed"]
    assert rate > 0 and values["maximumBitterblood"] == pytest.approx(pob["Life"], abs=0.01)
    assert values["bitterbloodPerSecond"] == pytest.approx(rate, abs=0.01)
    assert values["secondsToMaximum"] == pytest.approx(pob["Life"] / rate, abs=0.01)
    tension = estimates(engine, "Baryatic")["Maximum Baryatic Tension is equal to 30% of maximum Life"]["values"]
    assert tension["maximumBaryaticTension"] == pytest.approx(0.3 * pob["Life"], abs=0.01)


def test_ward_restore_on_use_is_the_build_maximum_ward(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name="Elixir of the Unbroken Circle")
    engine.call("config_custom_mods", text="+500 to Ward\n20% increased Ward")
    values = estimates(engine, "Restores Ward")["Restores Ward on use"]["values"]
    pob = stats(engine, "Ward", "WardRechargeDelay")
    assert pob["Ward"] > 500 and values["wardRestoredPerUse"] == pytest.approx(pob["Ward"], abs=0.01)
    assert values["wardRechargeDelaySeconds"] == pytest.approx(pob["WardRechargeDelay"], abs=0.01)


CHANT_LINE ="25% chance to Trigger a Socketed Spell when you Attack with a Bow, with a 0.3 second Cooldown"


@pytest.mark.parametrize("speed_mod", [None, "300% increased Attack Speed"])
def test_bow_attack_trigger_chance_waits_out_the_tick_rounded_cooldown(engine, speed_mod):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nDriftwood Wand", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Rare\nChant Test\nIron Hat\n{CHANT_LINE}")
    engine.call("skills_add_group", gems=["Power Siphon"], setMain=True)
    assert estimates(engine, "Socketed Spell when you Attack")[CHANT_LINE]["values"] == {
        "triggerChance": 25, "cooldownSeconds": 0.33}
    engine.call("items_equip", text="Rarity: Normal\nShort Bow", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Split Arrow"], setMain=True)
    if speed_mod:
        engine.call("config_custom_mods", text=speed_mod)
    values = estimates(engine, "Socketed Spell when you Attack")[CHANT_LINE]["values"]
    speed = stats(engine, "Speed")["Speed"]
    tick = 1 / 0.033
    cooldown = math.ceil(0.3 * tick) / tick
    attacks = math.ceil(cooldown * speed) - 1 + 4
    assert values["attacksPerSecond"] == pytest.approx(speed, abs=0.01) and values["cooldownSeconds"] == 0.33
    assert values["triggersPerSecond"] == pytest.approx(speed / attacks, abs=0.01)
    assert (values["triggersPerSecond"] < speed / 4 - 0.01) == bool(speed_mod)


DELAYED = "Four seconds after each Hit you take, lose Life equal to 40% of the Damage taken from that Hit"


def test_delayed_life_loss_after_hits_scales_sustained_damage_taken(engine):
    engine.call("build_new", className="Scion", level=90)
    found = estimates(engine, "Four seconds after each Hit", scope="all")[DELAYED]
    assert found["values"] == {"lifeLostPerDamageTaken": 1.4} and "40% of it again" in found["how"]
