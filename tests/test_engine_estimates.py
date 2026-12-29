"""Lines PoB misses get worked out from the build's own numbers, and the custom mods they suggest move PoB as stated."""

from __future__ import annotations

import re

import pytest
from conftest import lua_exec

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


def test_non_exerted_attacks_dealing_nothing_leave_uptime_times_the_exerted_dps(engine):
    engine.call("build_new", className="Marauder", ascendancy="Berserker", level=90)
    engine.call("items_equip_unique", name="Varunastra")
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    engine.call("skills_add_group", gems=["Infernal Cry"])
    engine.call("items_equip_unique", name="Akoya's Gaze")
    engine.call("config_custom_mods", text="Exerted Attacks deal 100% increased Damage")
    before = stats(engine, "TotalDPS", "ExertedAttackUptimeRatio")
    assert 0 < before["ExertedAttackUptimeRatio"] < 100
    result = estimate(engine, "Non-Exerted Attacks")
    values = result["values"]
    engine.call("skills_set_main", group=1)
    assert stats(engine, "TotalDPS")["TotalDPS"] == pytest.approx(before["TotalDPS"])
    engine.call("config_custom_mods", text="Warcries Exert 1000 additional Attacks")
    exerted = stats(engine, "TotalDPS")["TotalDPS"]
    assert exerted > before["TotalDPS"]
    assert values["everyAttackExertedDPS"] == pytest.approx(exerted, rel=1e-3)
    only = before["ExertedAttackUptimeRatio"] / 100 * exerted
    assert values["dpsWithOnlyExertedAttacksDealingDamage"] == pytest.approx(only, rel=1e-3)
    engine.call("config_custom_mods", mode="remove", index=2)
    engine.call("config_custom_mods", text=result["customMod"])
    assert stats(engine, "TotalDPS")["TotalDPS"] == pytest.approx(only, rel=0.01)


def test_shared_suffering_passes_the_ailments_you_suffer_to_the_enemy(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("items_equip_unique", name="Leper's Alms")
    assert "config" not in estimate(engine, "Shared Suffering")
    engine.call("config_set", values={"conditionShocked": True, "conditionPlayerShockEffect": 20, "conditionChilled": True})
    result = estimate(engine, "Shared Suffering")
    assert result["config"] == {"conditionEnemyChilled": True, "conditionEnemyShocked": True, "conditionShockEffect": 20}
    assert result["values"]["sufferingFrom"] == ["Chilled", "Shocked"]
    before = stats(engine, "TotalDPS")["TotalDPS"]
    engine.call("config_set", values=result["config"])
    assert stats(engine, "TotalDPS")["TotalDPS"] > before


def test_petrified_lasts_the_flask_effect(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip_unique", name="Replica Rumi's Concoction", slot="Flask 1")
    values = estimate(engine, "Petrified")["values"]
    assert values["effectSeconds"] == pytest.approx(0.6)
    assert values["actionSpeedDuringEffect"] == 0
    assert values["chargesPerUse"] == 30


def test_pact_boons_are_parseable_and_averaged_over_the_build_pact_rate(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name="Unholy Accomplice")
    assert "add_skill_group" in estimate(engine, "Boons instead")["how"]
    engine.call("skills_add_group", gems=["Pact of Ghorr"], setMain=True)
    findings = engine.call("data_coverage", scope="uniques", query="Boons instead", limit=5)["findings"]
    static = findings[0]["model"]["estimate"]
    parsed = engine.call("calc_parse_mod", text=static["values"]["boons"])["results"]
    assert len(parsed) == 11 and all(entry["supported"] for entry in parsed)
    assert "customMod" not in static and "scope 'build'" in static["how"]
    cooldown = stats(engine, "Cooldown")["Cooldown"]
    result = estimate(engine, "Boons instead")
    values = result["values"]
    assert values["pactSkills"] == ["Pact of Ghorr"]
    assert values["pactUsesPer10Seconds"] == pytest.approx(10 / cooldown, abs=0.01)
    active = min(5, 10 / cooldown)
    assert values["averageActiveBoons"] == pytest.approx(active, abs=0.01)
    assert result["config"]["enemyCritChance"] == pytest.approx(5 * (1 - active / 12), abs=0.01)
    lines = result["customMod"].split("\n")
    assert lines[3] == f"{round(50 * active / 12)}% increased Damage"
    parsed = engine.call("calc_parse_mod", text=lines)["results"]
    assert [entry["line"] for entry in parsed] == lines
    assert all(entry["supported"] for entry in parsed)
    before = stats(engine, "FireResist")["FireResist"]
    engine.call("config_custom_mods", text=result["customMod"])
    assert stats(engine, "FireResist")["FireResist"] == before + round(20 * active / 12)


def test_mana_lost_on_every_skill_use_becomes_a_flat_cost(engine):
    engine.call("build_new", className="Witch", level=90)
    findings = engine.call("data_coverage", scope="uniques", query="Voidbringer", limit=20)["findings"]
    static = next(f["model"]["estimate"] for f in findings if f["line"].startswith("Lose"))
    assert static["customMod"] == "Skills Cost +80 Mana"
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("items_equip_unique", name="Voidbringer")
    result = estimate(engine, "when you use a Skill")
    before = stats(engine, "ManaCost", "Speed")
    lost = result["values"]["perUse"]
    assert result["values"]["perSecond"] == pytest.approx(lost * before["Speed"], abs=0.01)
    engine.call("config_custom_mods", text=result["customMod"])
    assert stats(engine, "ManaCost")["ManaCost"] == before["ManaCost"] + lost


def test_life_sacrificed_per_spell_becomes_a_life_cost(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("items_equip_unique", name="Rathpith Globe")
    result = estimate(engine, "Sacrifice")
    life = stats(engine, "Life")["Life"]
    assert result["values"]["perUse"] == pytest.approx(0.1 * life, abs=0.01)
    engine.call("config_custom_mods", text=result["customMod"])
    assert stats(engine, "LifeCost")["LifeCost"] == round(0.1 * life)


def test_mana_lost_per_attack_becomes_degeneration_at_the_attack_rate(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip_unique", name="Varunastra")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("items_equip_unique", name="Mind of the Council")
    spell = estimate(engine, "when you use an Attack Skill")
    assert "customMod" not in spell and "set_main_skill" in spell["how"]
    engine.call("skills_add_group", gems=["Double Strike"], setMain=True)
    result = estimate(engine, "when you use an Attack Skill")
    before = stats(engine, "Mana", "Speed", "ManaDegen")
    assert result["values"]["perSecond"] == pytest.approx(0.03 * before["Mana"] * before["Speed"], abs=0.01)
    engine.call("config_custom_mods", text=result["customMod"])
    after = stats(engine, "ManaDegen")["ManaDegen"]
    assert after - before["ManaDegen"] == pytest.approx(result["values"]["perSecond"], abs=0.06)


def test_life_recovered_per_warcry_uses_the_warcry_cooldown(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("tree_allocate", nodes=[8460])
    engine.call("tree_set_mastery", node=8460, effect="Recover 15% of Life when you use a Warcry")
    assert "add_skill_group" in estimate(engine, "when you use a Warcry")["how"]
    engine.call("skills_add_group", gems=["Infernal Cry"], setMain=True)
    cooldown = stats(engine, "Cooldown")["Cooldown"]
    life = stats(engine, "Life")["Life"]
    result = estimate(engine, "when you use a Warcry")
    assert result["values"]["skills"] == ["Infernal Cry"]
    assert result["values"]["perSecond"] == pytest.approx(0.15 * life / cooldown, abs=0.01)
    before = stats(engine, "LifeRegenRecovery")["LifeRegenRecovery"]
    engine.call("config_custom_mods", text=result["customMod"])
    after = stats(engine, "LifeRegenRecovery")["LifeRegenRecovery"]
    assert after - before == pytest.approx(result["values"]["perSecond"], abs=0.06)


def test_flask_use_lines_give_amounts_from_the_build_pools(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name="Doedre's Elixir", slot="Flask 1")
    findings = engine.call("data_coverage", scope="build", query="Doedre's Elixir", limit=20)["findings"]
    pools = stats(engine, "Life", "EnergyShield")
    checked = 0
    for finding in findings:
        match = re.match(r"(?:You take|Removes) (\d+)% of your maximum (Life|Energy Shield)", finding["line"])
        if match:
            pool = pools["Life" if match[2] == "Life" else "EnergyShield"]
            assert finding["model"]["estimate"]["values"]["perEvent"] == pytest.approx(int(match[1]) / 100 * pool, abs=0.01)
            checked += 1
    assert checked == 2


def test_minion_count_lines_multiply_the_minion_pob_calculates(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Vaal Summon Skeletons"], setMain=True)
    findings = engine.call("data_coverage", scope="build", query="Skeleton", limit=20)["findings"]
    by_line = {f["line"]: f["model"]["estimate"] for f in findings if "estimate" in (f.get("model") or {})}
    soldiers = by_line["Summons 21 Skeleton Soldiers"]["values"]
    each = stats(engine, "TotalDPS", actor="minion")["TotalDPS"]
    assert soldiers["dpsOfAllMinions"] == pytest.approx(21 * each, abs=0.05)
    assert "dpsPerMinion" not in by_line["Summons 1 Skeleton General"]["values"]
    engine.call("skills_update_group", index=1, gems=[{"name": "Vaal Summon Skeletons", "count": 21}], includeInFullDPS=True)
    assert engine.call("skills_full_dps")["fullDPS"] == pytest.approx(soldiers["dpsOfAllMinions"], rel=1e-3)


def test_overlapping_instances_give_the_one_target_upper_bound(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("skills_add_group", gems=["Vaal Firestorm"])
    assert "set_main_skill" in estimate(engine, "Firestorms at a time")["how"]
    engine.call("skills_set_main", group=2)
    values = estimate(engine, "Firestorms at a time")["values"]
    assert values["dpsIfAllHitOneTarget"] == pytest.approx(3 * stats(engine, "TotalDPS")["TotalDPS"], abs=0.05)


def test_reflected_damage_per_hit_taken(engine):
    engine.call("build_new", className="Marauder", level=90)
    findings = engine.call("data_coverage", scope="uniques", query="Reflects", limit=100)["findings"]
    by_line = {f["line"]: f["model"]["estimate"]["values"] for f in findings if "estimate" in (f.get("model") or {})}
    assert by_line["Reflects 1 to 250 Lightning Damage to Melee Attackers"]["perEvent"] == 125.5
    assert by_line["Reflects 100 Fire Damage to Melee Attackers"]["perEvent"] == 100
    engine.call("items_equip_unique", name="Bramblejack")
    result = estimate(engine, "reflected to Attacker")
    taken = stats(engine, "PhysicalTakenHit")["PhysicalTakenHit"]
    assert taken > 0
    percent = int(re.match(r"(\d+)%", next(
        f["line"] for f in engine.call("data_coverage", scope="build", query="reflected to Attacker")["findings"]))[1])
    assert result["values"]["perHit"] == pytest.approx(percent / 100 * taken, abs=0.01)


EVERY_LINE_ESTIMATE = """
local errors, checked = {}, 0
for _, scope in ipairs({ "all", "gems" }) do
	for _, finding in ipairs(POBMCP.handlers.data_coverage({ scope = scope, limit = 100000 }).findings) do
		for _, live in ipairs({ true, false }) do
			local ok, err = pcall(POBMCP.util.gapEstimate, finding.line, finding.name, live)
			checked = checked + 1
			if not ok then
				table.insert(errors, finding.line .. " | " .. tostring(err))
			end
		end
		local estimate = finding.model and finding.model.estimate
		if estimate and estimate.error then
			table.insert(errors, finding.line .. " | " .. estimate.error)
		end
	end
end
return checked .. "\\n" .. table.concat(errors, "\\n")
"""


def test_no_estimate_fails_on_any_line_in_the_game_data(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True)
    checked, *errors = lua_exec(engine, EVERY_LINE_ESTIMATE).decode().split("\n")
    assert int(checked) > 4000
    assert [error for error in errors if error] == []


def test_recovery_every_few_seconds_from_regeneration_averages_into_regeneration(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("config_custom_mods", text="Regenerate 40 Life per second")
    node = engine.call("tree_search", query="Recover 1 Life for every 0.1 Life Recovery", limit=1)["nodes"][0]["id"]
    engine.call("tree_allocate", nodes=[node])
    engine.call("tree_set_mastery", node=node, effect="Every 4 seconds, Recover 1 Life for every 0.1 Life Recovery per second from Regeneration")
    result = estimate(engine, "Every 4 seconds, Recover")
    regen = stats(engine, "LifeRegen")["LifeRegen"]
    assert result["values"]["perSecond"] == pytest.approx(regen / 0.1 / 4, abs=0.01)
    engine.call("config_custom_mods", text=result["customMod"])
    assert stats(engine, "LifeRegen")["LifeRegen"] - regen == pytest.approx(result["values"]["perSecond"], abs=0.06)


def unique_estimate(engine, query, name):
    findings = engine.call("data_coverage", scope="uniques", query=query, limit=20)["findings"]
    return next(f["model"]["estimate"] for f in findings if f["name"] == name)


def test_lucky_and_unlucky_enemy_damage_scale_the_configured_enemy_hit(engine):
    engine.call("build_new", className="Witch", level=90)
    unlucky = unique_estimate(engine, "Hitting you is Unlucky", "Lori's Lantern")
    lucky = unique_estimate(engine, "against you is Lucky", "Bound Fate")
    spread = unlucky["values"]["monsterDamageSpread"]
    assert spread == 0.2 and "config" not in unlucky
    assert unlucky["values"]["monstersWithThatSpread"] > 1000
    assert unlucky["values"]["enemyHitDamageMultiplier"] == pytest.approx(1 - spread / 3, abs=1e-4)
    assert lucky["values"]["enemyHitDamageMultiplier"] == pytest.approx(1 + spread / 3, abs=1e-4)
    engine.call("items_equip_unique", name="Foxshade")
    engine.call("config_set", values={"enemyFireDamage": 1000})
    result = estimate(engine, "Hitting you is Unlucky")
    assert set(result["config"]) == {f"enemy{t}Damage" for t in ("Physical", "Lightning", "Cold", "Fire", "Chaos")}
    assert result["config"]["enemyFireDamage"] == pytest.approx(1000 * (1 - spread / 3), abs=0.01)
    before = stats(engine, "PhysicalTakenHit", "Armour")
    assert before["Armour"] == 0
    engine.call("config_set", values=result["config"])
    after = stats(engine, "PhysicalTakenHit")["PhysicalTakenHit"]
    assert after / before["PhysicalTakenHit"] == pytest.approx(1 - spread / 3, abs=0.002)
