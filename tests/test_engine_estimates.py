"""Lines PoB misses get worked out from the build's own numbers, and the custom mods they suggest move PoB as stated."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine


def estimate(engine, query):
    findings = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return next(f["model"]["estimate"] for f in findings if "estimate" in (f.get("model") or {}))


def stats(engine, *names, actor=None):
    args = {"stats": list(names)}
    if actor:
        args["actor"] = actor
    return engine.call("calc_stats", **args)["values"]


def test_essence_drain_life_regeneration_comes_from_the_debuff_damage(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Essence Drain"], setMain=True)
    result = estimate(engine, "Debuff Damage as Life")
    before = stats(engine, "LifeRegen", "TotalDot")
    assert result["values"]["lifePerSecond"] == pytest.approx(before["TotalDot"] / 100, abs=0.01)
    engine.call("config_custom_mods", text=result["customMod"])
    after = stats(engine, "LifeRegen")["LifeRegen"]
    assert after - before["LifeRegen"] == pytest.approx(result["values"]["lifePerSecond"], abs=0.06)


def test_firestorm_impact_rate_and_the_main_skill_requirement(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("skills_add_group", gems=["Firestorm"])
    assert "set_main_skill" in estimate(engine, "One impact every")["how"]
    engine.call("skills_set_main", group=2)
    values = estimate(engine, "One impact every")["values"]
    hit = stats(engine, "AverageDamage")["AverageDamage"]
    assert values["hitsPerSecond"] == pytest.approx(1 / 0.15, abs=0.01)
    assert values["dpsIfEveryImpactHits"] == pytest.approx(hit / 0.15, rel=1e-3)


def test_plague_bearer_uses_the_gem_stats_and_poison_damage(engine):
    engine.call("build_new", className="Shadow", level=90)
    engine.call("items_equip_unique", name="Bloodseeker")
    engine.call("skills_add_group", gems=["Cobra Lash", "Critical Strike Affliction"], setMain=True)
    engine.call("skills_add_group", gems=["Plague Bearer"])
    values = estimate(engine, "While Infecting")["values"]
    assert values["maximumPlagueValue"] == 1000000
    assert values["infectingChaosDPS"] == pytest.approx(values["maximumPlagueValue"] * 0.16)
    poison = stats(engine, "PoisonDPS")["PoisonDPS"]
    assert values["plagueGainedPerSecond"] == pytest.approx(0.4 * poison, rel=1e-3)


def test_lucky_minion_hits_become_the_matching_more_multiplier(engine):
    engine.call("build_new", className="Witch", ascendancy="Necromancer", level=90)
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True)
    engine.call("items_equip_unique", name="Perquil's Toe")
    result = estimate(engine, "Allies within 5 metres is Lucky")
    low, high = result["values"]["minionMinHit"], result["values"]["minionMaxHit"]
    expected = (low + (high - low) * 2 / 3) / ((low + high) / 2)
    assert result["values"]["luckyMorePercent"] == pytest.approx((expected - 1) * 100, abs=0.01)
    before = stats(engine, "MainHand.AverageHit", actor="minion")["MainHand.AverageHit"]
    engine.call("config_custom_mods", text=result["customMod"])
    after = stats(engine, "MainHand.AverageHit", actor="minion")["MainHand.AverageHit"]
    assert after / before == pytest.approx(1 + round((expected - 1) * 100) / 100, rel=1e-3)


def test_fleshcrafter_conversion_follows_minion_chaos_resistance(engine):
    engine.call("build_new", className="Witch", ascendancy="Necromancer", level=90)
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True)
    engine.call("items_equip_unique", name="Fleshcrafter")
    result = estimate(engine, "Maximum Life to Maximum Energy Shield")
    resist = stats(engine, "ChaosResist", actor="minion")["ChaosResist"]
    assert result["values"]["convertedPercent"] == min(100, 2 * resist)
    before = stats(engine, "EnergyShield", actor="minion")["EnergyShield"]
    engine.call("config_custom_mods", text=result["customMod"])
    assert stats(engine, "EnergyShield", actor="minion")["EnergyShield"] > before


def test_build_scope_lists_the_build_gems_and_clean_item_lines(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip_unique", name="Lioneye's Glare")
    engine.call("skills_add_group", gems=["Lightning Arrow of Electrocution"], setMain=True)
    result = estimate(engine, "final target")
    dps = stats(engine, "TotalDPS")["TotalDPS"]
    assert result["customMod"] == "500% more Damage"
    assert result["values"]["dpsIfEveryHitLands"] == pytest.approx(dps * 6, rel=1e-3)
    engine.call("items_equip_unique", name="Perquil's Toe")
    lines = [f["line"] for f in engine.call("data_coverage", scope="build", limit=50)["findings"]]
    assert "Damage with Hits of Allies within 5 metres is Lucky" in lines
    assert not any("Not supported" in line for line in lines)
