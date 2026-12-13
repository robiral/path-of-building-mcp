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
