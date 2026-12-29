"""Uptime of buffs granted on hit for a base duration, from PoB's hit rates."""

from __future__ import annotations

import math

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine

CRUELTY = "Cruelty has a Base Duration of 4 seconds"
FRENZY = "Feeding Frenzy base Duration is 5.9 seconds"


def estimate(engine, line):
    found = engine.call("data_coverage", scope="build", query=line, limit=5)["findings"]
    return next(f["model"]["estimate"] for f in found if f["line"] == line)


def test_cruelty_is_averaged_when_the_skill_hits_too_slowly_to_keep_it(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball", "Cruelty"], setMain=True)
    full = estimate(engine, CRUELTY)
    assert full["values"]["uptime"] == 1 and "config" not in full
    engine.call("config_custom_mods", text="93% reduced Cast Speed\n50% increased Skill Effect Duration")
    hits = lua_exec(engine, "return POBMCP.util.hitsPerSecond(POBMCP.util.output())")
    found = estimate(engine, CRUELTY)
    uptime = hits * 6
    assert found["values"]["durationSeconds"] == 6 and found["values"]["uptime"] == pytest.approx(uptime, abs=1e-3)
    assert found["config"] == {"overrideCruelty": math.floor(40 * uptime)} and 40 * uptime % 1 > 0.01
    engine.call("config_set", values={"overrideCruelty": 30})
    assert estimate(engine, CRUELTY)["config"] == {"overrideCruelty": math.floor(30 * uptime)}


def test_cruelty_needs_a_hit_rate(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball", "Cruelty"], setMain=True)
    engine.call("config_custom_mods", text="100% less Cast Speed")
    assert "no hit rate" in estimate(engine, CRUELTY)["how"]


def test_feeding_frenzy_uptime_from_every_minion_hit(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Raise Zombie", "Feeding Frenzy"], setMain=True)
    assert estimate(engine, FRENZY)["config"] == {"feedingFrenzyFeedingFrenzyActive": True}
    engine.call("config_custom_mods", text="Minions have 95% reduced Attack Speed")
    rate = lua_exec(engine, "local o = POBMCP.util.output(); "
                            "return o.Minion.Speed * o.Minion.HitChance / 100 * o.ActiveMinionLimit")
    found = estimate(engine, FRENZY)
    uptime = 1 - (1 - 0.44) ** (rate * 5.9)
    assert found["values"]["chancePerHit"] == 44 and found["values"]["minionHitsPerSecond"] == pytest.approx(rate, abs=0.01)
    assert found["values"]["uptime"] == pytest.approx(uptime, abs=1e-3) and uptime < 0.9 and "config" not in found


def test_feeding_frenzy_needs_its_minion_selected(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Raise Spectre", "Feeding Frenzy"], setMain=True)
    assert "select the minion" in estimate(engine, FRENZY)["how"]


def test_corrupting_fever_is_kept_up_by_the_life_the_main_skill_spends(engine):
    line = "Buff Duration is refreshed after you spend a total of 205 Life"
    engine.call("build_new", className="Marauder", level=90)
    missing = lua_exec(engine, f'return POBMCP.util.gapEstimate("{line}", "Corrupting Fever", true).how')
    assert b"add Corrupting Fever" in missing
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Corrupting Fever"])
    engine.call("skills_add_group", gems=["Heavy Strike"], setMain=True)
    found = estimate(engine, line)["values"]
    assert found["lifeSpentPerSecond"] == 0 and found["keptUpByMainSkill"] is False and "secondsToRefresh" not in found
    engine.call("skills_add_group", gems=["Heavy Strike", "Lifetap"], setMain=True)
    spent = engine.call("calc_stats", stats=["LifePerSecondCost"])["values"]["LifePerSecondCost"]
    found = estimate(engine, line)["values"]
    assert found["buffSeconds"] == pytest.approx(7.2) and found["lifeSpentPerSecond"] == pytest.approx(spent, abs=0.01)
    assert found["secondsToRefresh"] == pytest.approx(205 / spent, abs=0.01) and found["keptUpByMainSkill"] is True
    engine.call("config_custom_mods", text="80% reduced Skill Effect Duration")
    assert estimate(engine, line)["values"]["keptUpByMainSkill"] is False


def test_tincture_effects_linger_for_the_configured_mana_burn(engine):
    line = ("Tincture Effects Linger on you for 0.5 seconds per Mana Burn on you when the Tincture was deactivated, up to "
            "a maximum of 6 seconds")
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nBurn Test\nIron Ring\n{line}", slot="Ring 1")
    assert estimate(engine, line)["values"] == {"manaBurnStacks": 0, "lingerSeconds": 0}
    engine.call("config_set", values={"multiplierManaBurnStacks": 5})
    assert estimate(engine, line)["values"]["lingerSeconds"] == 2.5
    engine.call("config_set", values={"multiplierManaBurnStacks": 20})
    assert estimate(engine, line)["values"]["lingerSeconds"] == 6


PHANTASM = "20% chance to Summon a Phantasm when Supported Skills, or Non-Phantasm Minions"


def capped_poisson_mean(mean, cap):
    p = [math.exp(-mean) * mean ** k / math.factorial(k) for k in range(cap)]
    return sum(k * pk for k, pk in enumerate(p)) + cap * (1 - sum(p))


def test_phantasms_alive_from_minion_hits_on_a_rare_or_unique_enemy(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Raise Zombie", "Summon Phantasm"], setMain=True)
    found = estimate(engine, PHANTASM)
    assert found["values"]["maximumPhantasms"] == 10 and found["values"]["averagePhantasms"] > 9.9
    assert "customMod" not in found
    others = engine.call("data_coverage", scope="build", query="Summon a Phantasm", limit=20)["findings"]
    assert all("estimate" not in f["model"] for f in others if f["line"] != PHANTASM)
    engine.call("config_custom_mods", text="Minions have 95% reduced Attack Speed")
    rate = lua_exec(engine, "local o = POBMCP.util.output(); "
                            "return o.Minion.Speed * o.Minion.HitChance / 100 * o.ActiveMinionLimit")
    found = estimate(engine, PHANTASM)
    average = capped_poisson_mean(rate * 0.2 * 15, 10)
    assert found["values"]["summonedPerDuration"] == pytest.approx(rate * 3, abs=0.01)
    assert found["values"]["averagePhantasms"] == pytest.approx(average, abs=0.01) and 0.5 < average % 1
    assert found["customMod"] == f"Maximum number of Summoned Phantasms is {math.floor(average + 0.5)}"
    engine.call("config_set", values={"enemyBlockChance": 50})
    blocked = lua_exec(engine, "local o = POBMCP.util.output(); return o.Minion.HitChance")
    assert blocked < 100
    found = estimate(engine, PHANTASM)
    assert found["values"]["summonedPerDuration"] == pytest.approx(rate * blocked / 100 * 3, abs=0.01)
    engine.call("skills_set_main", group=1, minion="SummonedPhantasm")
    assert "select the supported skill's own minion" in estimate(engine, PHANTASM)["how"]


def test_phantasms_from_a_spell_set_pobs_phantasm_count(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball", "Summon Phantasm"], setMain=True)
    hits = lua_exec(engine, "return POBMCP.util.hitsPerSecond(POBMCP.util.output())")
    found = estimate(engine, PHANTASM)
    count = math.floor(capped_poisson_mean(hits * 3, 10) + 0.5)
    assert found["values"]["hitsPerSecond"] == pytest.approx(hits, abs=0.01) and 0 < count < 10
    assert found["customMod"] == f"Maximum number of Summoned Phantasms is {count}"
    engine.call("config_custom_mods", text=found["customMod"])
    assert engine.call("calc_stats", stats=["ActivePhantasmLimit"])["values"]["ActivePhantasmLimit"] == count
    engine.call("config_custom_mods", mode="clear")
    engine.call("config_custom_mods", text="100% less Cast Speed")
    assert "no hit rate" in estimate(engine, PHANTASM)["how"]


FORTIFY = "Recover 100 Life for each Fortification lost"


def test_life_recovered_as_held_fortification_expires(engine):
    engine.call("build_new", className="Duelist", level=90)
    node = engine.call("tree_search", query=FORTIFY, limit=1)["nodes"][0]["id"]
    engine.call("tree_allocate", nodes=[node])
    engine.call("tree_set_mastery", node=node, effect=FORTIFY)
    assert "without Fortification" in estimate(engine, FORTIFY)["how"]
    engine.call("config_set", values={"buffFortification": True, "overrideFortification": 12})
    found = estimate(engine, FORTIFY)
    assert found["values"]["fortificationHeld"] == 12 and found["values"]["fortificationSeconds"] == 6
    assert found["values"]["lifePerSecond"] == pytest.approx(200) and found["customMod"] == (
        "Regenerate 200.0 Life per second")
    engine.call("config_custom_mods", text="You have 5 Fortification\n100% increased Fortification Duration")
    assert lua_exec(engine, "return POBMCP.util.output().MinimumFortification") == 5
    found = estimate(engine, FORTIFY)
    assert found["values"]["fortificationHeld"] == 7 and found["values"]["fortificationSeconds"] == 12
    assert found["values"]["lifePerSecond"] == pytest.approx(7 / 12 * 100, abs=0.01)


DREADMAIDENS = "Charges when you are Hit by an Enemy"
BARK = "Lose 1 Bark when Hit by Enemy Spell Damage"
LESSON_OF_THE_SEASONS = 11597


def estimate_with(engine, text):
    found = engine.call("data_coverage", scope="build", query=text, limit=5)["findings"]
    return next((f["line"], f["model"]["estimate"]) for f in found if text in f["line"])


def test_flask_uptime_from_charges_gained_when_hit(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip_unique", name="Dreadmaidens' Sacrament", slot="Flask 1")
    line, found = estimate_with(engine, DREADMAIDENS)
    charges, values = int(line.split()[1]), found["values"]
    assert values["hitsPerSecond"] == pytest.approx(1 / 0.7, abs=0.01) and values["chargesPerHit"] == charges
    assert values["chargesPerUse"] == 40 and values["effectSeconds"] == 8 and values["uptime"] == 1
    engine.call("config_set", values={"enemySpeed": 4000})
    mods = ("+40% Chance to Block Attack Damage\n+40% Chance to Block Spell Damage\n"
            "50% increased Flask Charges gained\n25% reduced Flask Charges used\n50% increased Flask Effect Duration")
    engine.call("config_custom_mods", text=mods)
    values, gained = estimate_with(engine, DREADMAIDENS)[1]["values"], charges * 1.5
    assert values["chargesPerHit"] == gained and values["chargesPerUse"] == 30 and values["effectSeconds"] == 12
    assert values["hitsPerSecond"] == 0.25 and values["unblockedHitsPerSecond"] == pytest.approx(0.15, abs=0.01)
    assert values["uptime"] == pytest.approx(0.25 * gained * 12 / 30, abs=1e-3)
    assert values["uptimeIfBlockedHitsDoNotCount"] == pytest.approx(0.15 * gained * 12 / 30, abs=1e-3)
    engine.call("config_set", values={"enemyDamageType": "Melee"})
    engine.call("config_custom_mods", text="30% chance to Avoid All Damage from Hits")
    values = estimate_with(engine, DREADMAIDENS)[1]["values"]
    assert values["hitsPerSecond"] == pytest.approx(0.175, abs=0.01)
    assert values["unblockedHitsPerSecond"] == pytest.approx(0.105, abs=0.01)
    engine.call("config_set", values={"enemyDamageType": "DamageOverTime"})
    values = estimate_with(engine, DREADMAIDENS)[1]["values"]
    assert values["hitsPerSecond"] == values["uptime"] == 0
    engine.call("config_set", values={"enemyIsBoss": "Uber", "presetBossSkills": "Shaper Slam"})
    values = estimate_with(engine, DREADMAIDENS)[1]["values"]
    assert values["unblockedHitsPerSecond"] == values["hitsPerSecond"] == pytest.approx(0.175, abs=0.01)


def test_bark_held_against_spell_hits(engine):
    engine.call("build_new", className="Ranger", ascendancy="Warden", level=90)
    engine.call("tree_allocate", nodes=[LESSON_OF_THE_SEASONS])
    found = estimate_with(engine, BARK)[1]
    assert found["values"]["attackHitsPerSecond"] == found["values"]["spellHitsPerSecond"] == pytest.approx(0.71)
    engine.call("config_custom_mods", text="+20000 to Evasion Rating")
    found = estimate_with(engine, BARK)[1]
    assert found["values"]["spellHitsPerSecond"] == pytest.approx(0.71) and found["values"]["attackHitsPerSecond"] < 0.6
    assert "also attacks" in found["how"] and "barkHeldAtLeast" not in found["values"] and "config" not in found
    engine.call("config_set", values={"enemyDamageType": "Spell"})
    values = estimate_with(engine, BARK)[1]["values"]
    assert values["attackHitsPerSecond"] == 0 and values["maximumBark"] == 10
    assert values["barkHeldAtLeast"] == pytest.approx(10 - 1 / 0.7, abs=0.01) and values["barkHeldAtMost"] == 10
    engine.call("config_set", values={"enemySpeed": 500})
    balanced = estimate_with(engine, BARK)[1]
    assert "config" not in balanced and "starting full" in balanced["how"]
    assert balanced["values"]["barkHeldAtLeast"] == 8 and balanced["values"]["barkHeldAtMost"] == 10
    engine.call("config_set", values={"enemySpeed": 400})
    assert estimate_with(engine, BARK)[1]["config"] == {"barkskinStacks": 0}
    engine.call("config_set", values={"enemySpeed": 500})
    engine.call("config_custom_mods", text="+50% Chance to Block Spell Damage")
    found = estimate_with(engine, BARK)[1]
    assert found["values"]["unblockedSpellHitsPerSecond"] == 1 and found["values"]["barkHeldAtLeast"] == 8
    assert "config" not in found
    engine.call("config_set", values={"enemySpeed": 400})
    found = estimate_with(engine, BARK)[1]
    assert "acts more often" in found["how"] and "barkHeldAtLeast" not in found["values"] and "config" not in found
    groups = engine.call("skills_list")["groups"]
    barkskin = next(g["index"] for g in groups if any(s["name"] == "Barkskin" for s in g["activeSkills"]))
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("skills_update_group", index=barkskin, enabled=False)
    assert "allocate the Warden node" in estimate_with(engine, BARK)[1]["how"]


FROM_DUST_EXTRA = "Summon 4 additional Skeletons with Summon Skeletons"
FROM_DUST_COOLDOWN = "+1 second to Summon Skeleton Cooldown"


def test_skeletons_alive_with_from_dust(engine):
    engine.call("build_new", className="Witch", level=90)
    socket = engine.call("tree_search", query="Basic Jewel Socket", limit=1)["nodes"][0]["id"]
    engine.call("tree_allocate", nodes=[socket])
    engine.call("items_equip_unique", name="From Dust", slot=f"Jewel {socket}")
    assert "Summon Skeletons the main skill" in estimate(engine, FROM_DUST_COOLDOWN)["how"]
    engine.call("skills_add_group", gems=["Summon Skeletons"], setMain=True)
    assert lua_exec(engine, "return POBMCP.util.output().SummonedMinionsPerCast") == 3
    each = lua_exec(engine, "return POBMCP.util.output().Minion.TotalDPS")
    values = estimate(engine, FROM_DUST_COOLDOWN)["values"]
    assert values == estimate(engine, FROM_DUST_EXTRA)["values"]
    assert values["skeletonsPerCast"] == 7 and values["secondsBetweenCasts"] == 1 and values["maximumSkeletons"] == 8
    assert values["skeletonsWhileCasting"] == 8 and values["castsToReachMaximum"] == 2
    assert values["dpsWhileCasting"] == pytest.approx(each * 8, rel=1e-3)
    engine.call("config_custom_mods", text="95% reduced Skill Effect Duration")
    seconds = lua_exec(engine, "return POBMCP.util.output().Duration")
    values = estimate(engine, FROM_DUST_COOLDOWN)["values"]
    assert seconds < 1.1 and values["skeletonsWhileCasting"] == pytest.approx(7 * seconds, abs=0.01)
    engine.call("config_custom_mods", text="75% reduced Cast Speed")
    values = estimate(engine, FROM_DUST_COOLDOWN)["values"]
    assert values["secondsBetweenCasts"] == 2
    assert values["skeletonsWhileCasting"] == pytest.approx(3.5 * seconds, abs=0.01)
