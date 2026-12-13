"""Lines that carry a skill's damage to more enemies, or set totem life effects, get numbers from PoB's own output."""

from __future__ import annotations

import re

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine


def findings(engine, query):
    result = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return {f["line"]: f["model"].get("estimate") for f in result if "line" in f and f.get("model")}


def stat(engine, name):
    return engine.call("calc_stats", stats=[name])["values"][name]


def test_each_target_up_to_the_limit_takes_the_hit(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Exsanguinate"])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "values" not in findings(engine, "tendrils")["Fires tendrils at up to 9 Targets"]
    engine.call("skills_set_main", group=1)
    values = findings(engine, "tendrils")["Fires tendrils at up to 9 Targets"]["values"]
    assert values["hitDPSPerTarget"] == pytest.approx(stat(engine, "TotalDPS"), abs=0.01)
    assert values["hitDPSOnAPackOfThatSize"] == pytest.approx(9 * values["hitDPSPerTarget"], abs=0.05)


def test_splash_damage_uses_the_supports_less_splash_modifier(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip_unique", name="Kaom's Primacy")
    engine.call("skills_add_group", gems=["Double Strike", "Melee Physical Damage", "Awakened Melee Splash"], setMain=True)
    lines = findings(engine, "Splash Damage to surrounding")
    total = stat(engine, "TotalDPS")
    for line in ("Supported Skills deal 37% less Splash Damage to surrounding targets",
                 "Supported Skills deal Splash Damage to surrounding targets"):
        values = lines[line]["values"]
        assert values["splashDamageMultiplier"] == 0.63
        assert values["splashHitDPSPerSurroundingEnemy"] == pytest.approx(total * 0.63, abs=0.05)
    engine.call("skills_add_group", gems=["Cleave", "Melee Splash"], setMain=True)
    result = engine.call("data_coverage", scope="build", query="Splash Damage to surrounding", limit=20)["findings"]
    unsupported = [f["model"]["estimate"] for f in result if f.get("model", {}).get("estimate")]
    assert len(unsupported) == 4
    assert all("values" not in e and "main skill" in e["how"] for e in unsupported)


def test_spread_ignites_deal_the_main_skill_ignite_on_each_other_enemy(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball", "Ignite Proliferation"], setMain=True)
    estimate = next(e for line, e in findings(engine, "Ignites caused").items() if line.startswith("Ignites caused"))
    ignite = stat(engine, "IgniteDPS")
    assert ignite > 0
    assert estimate["values"]["igniteDPSOnEachOtherEnemy"] == pytest.approx(ignite, abs=0.01)


TORCHOAK_LINE = "Totems Reflect 25% of their maximum Life as Fire Damage to Enemies within 1.8 metres when Hit"


def test_totem_reflect_comes_from_the_totem_life(engine):
    engine.call("build_new", className="Templar", level=90)
    engine.call("items_equip", text=f"Rarity: Unique\nTorchoak Step\nLeatherscale Boots\n{TORCHOAK_LINE}")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    without = findings(engine, "Totems Reflect")[TORCHOAK_LINE]
    assert "values" not in without and "totem skill" in without["how"]
    engine.call("skills_add_group", gems=["Searing Bond"], setMain=True)
    values = findings(engine, "Totems Reflect")[TORCHOAK_LINE]["values"]
    assert values["totemLife"] == pytest.approx(stat(engine, "TotemLife"), abs=0.01)
    assert values["fireDamagePerHitOnATotem"] == pytest.approx(values["totemLife"] * 0.25, abs=0.01)


PART_CASES = [
    ("Short Bow", "Tornado Shot", "secondary Projectiles", "Fires 3 secondary Projectiles", "Combined Average Projectiles"),
    ("Driftwood Wand", "Kinetic Blast", "additional explosions", "Kinetic Blast creates 5 additional explosions",
     "Explosions"),
]


@pytest.mark.parametrize("weapon, gem, query, line, part", PART_CASES)
def test_skill_part_lines_give_that_part_dps_and_leave_the_build_alone(engine, weapon, gem, query, line, part):
    engine.call("build_new", className="Shadow", level=90)
    engine.call("items_equip", text=f"Rarity: Normal\n{weapon}", slot="Weapon 1")
    engine.call("skills_add_group", gems=[gem], setMain=True)
    before = stat(engine, "TotalDPS")
    values = findings(engine, query)[line]["values"]
    assert values["skillPart"] == part and values["currentPartDPS"] == pytest.approx(before, abs=0.01)
    engine.call("skills_set_main", group=1)
    assert stat(engine, "TotalDPS") == pytest.approx(before, abs=0.01)
    engine.call("skills_set_main", group=1, part=values["partIndex"])
    assert values["partDPS"] == pytest.approx(stat(engine, "TotalDPS"), abs=0.01)
    assert values["partDPS"] != pytest.approx(before, abs=0.01)


def test_divine_retribution_waves_add_up_as_overlapping_instances(engine):
    engine.call("build_new", className="Templar", level=90)
    engine.call("skills_add_group", gems=["Divine Retribution"], setMain=True)
    values = findings(engine, "Waves")["Causes 4 Waves"]["values"]
    assert values["count"] == 4
    assert values["dpsIfAllHitOneTarget"] == pytest.approx(4 * stat(engine, "TotalDPS"), abs=0.05)


@pytest.mark.parametrize("gem, query, line, key, factor", [
    ("Static Strike", "maximum Beam", "6 maximum Beam Targets", "hitDPSOnAPackOfThatSize", 6),
    ("Detonate Dead", "detonate an additional", "15% chance to detonate an additional corpse", "dpsIfAllHitOneTarget", 1.15),
    ("Galvanic Field", "Maximum 1 Field", "Maximum 1 Field", "dpsIfAllHitOneTarget", 1),
    ("Foulgrasp", "additional Hands", "Creates 2 additional Hands", "dpsIfAllHitOneTarget", 3),
])
def test_instance_and_target_limits_scale_the_main_skill_dps(engine, gem, query, line, key, factor):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text="Rarity: Normal\nGlass Shank", slot="Weapon 1")
    engine.call("skills_add_group", gems=[gem], setMain=True)
    values = findings(engine, query)[line]["values"]
    assert values[key] == pytest.approx(factor * stat(engine, "TotalDPS"), abs=0.05)


def test_orb_of_storms_damage_per_orb_is_its_strikes_times_the_average_hit(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Orb of Storms"], setMain=True)
    values = findings(engine, "disappears after")["Orb disappears after 29 Strikes"]["values"]
    hit = engine.call("calc_stats", stats=["AverageHit", "Speed"])["values"]
    assert values["damagePerOrb"] == pytest.approx(29 * hit["AverageHit"], abs=0.5)
    assert values["orbSeconds"] == pytest.approx(29 / hit["Speed"], abs=0.01)


MAGE_LINE = "With at least 40 Intelligence in Radius, Summon Skeletons can Summon up to 5 Skeleton Mages"


def test_skeleton_mage_limit_uses_pob_skeleton_caster(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nMage Test\nIron Ring\n{MAGE_LINE}")
    engine.call("skills_add_group", gems=["Summon Skeletons"], setMain=True)
    assert "dpsOfAllMinions" not in findings(engine, "Skeleton Mages")[MAGE_LINE]["values"]
    engine.call("skills_set_main", group=1, minion="Summoned Skeleton Caster")
    values = findings(engine, "Skeleton Mages")[MAGE_LINE]["values"]
    each = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
    assert values["dpsOfAllMinions"] == pytest.approx(5 * each, abs=0.05)


PART_COUNT_CASES = [
    ("Rusted Sword", "Smite", "Lightning strikes", "Area Hit", "lightningTargets", "partDPSOnThatManyTargets"),
    ("Driftwood Club", "Sunder", "Shockwaves from", "Shockwaves", "shockwavesPerArea", "partDPSIfAllHitOneTarget"),
    ("Driftwood Club", "Holy Hammers", "cascade up to", "Other Hammers", "cascades", "partDPSIfEveryCascadeHits"),
]


@pytest.mark.parametrize("weapon, gem, query, part, count_key, total_key", PART_COUNT_CASES)
def test_part_count_lines_multiply_that_part_dps(engine, weapon, gem, query, part, count_key, total_key):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text=f"Rarity: Normal\n{weapon}", slot="Weapon 1")
    engine.call("skills_add_group", gems=[gem], setMain=True)
    (line, estimate), = findings(engine, query).items()
    values = estimate["values"]
    count = int(re.search(r"(\d+) (?:targets?|Enemies|times)", line).group(1))
    engine.call("skills_set_main", group=1, part=part)
    assert values["skillPart"] == part and values["partDPS"] == pytest.approx(stat(engine, "TotalDPS"), abs=0.01)
    assert values[count_key] == count and values[total_key] == pytest.approx(count * values["partDPS"], abs=0.05)


VAAL_SMITE_LINE = "Aura makes Smite strike +1 target with lightning"


def test_vaal_smite_aura_adds_a_smite_area_hit_target(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Vaal Smite"], setMain=True)
    assert findings(engine, "Aura makes Smite")[VAAL_SMITE_LINE]["values"] == {"extraLightningTargets": 1}
    engine.call("skills_add_group", gems=["Smite"], setMain=True)
    values = findings(engine, "Aura makes Smite")[VAAL_SMITE_LINE]["values"]
    engine.call("skills_set_main", group=2, part="Area Hit")
    area = engine.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    assert values["lightningTargets"] == 1 and values["partDPSOnThatManyTargets"] == pytest.approx(area, abs=0.01)


GLACIAL_LINE ="With 40 Intelligence in Radius, Glacial Cascade has an additional Burst"


def test_glacial_cascade_burst_needs_glacial_cascade_main(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nBurst Test\nIron Ring\n{GLACIAL_LINE}")
    engine.call("skills_add_group", gems=["Glacial Cascade"])
    engine.call("skills_add_group", gems=["Freezing Pulse"], setMain=True)
    assert "values" not in findings(engine, "Glacial Cascade")[GLACIAL_LINE]
    engine.call("skills_set_main", group=1)
    values = findings(engine, "Glacial Cascade")[GLACIAL_LINE]["values"]
    engine.call("skills_set_main", group=1, part="Initial Bursts")
    assert values["skillPart"] == "Initial Bursts" and values["partDPS"] == pytest.approx(stat(engine, "TotalDPS"), abs=0.01)


WARRIOR_LINE = "Summon Skeletons cannot Summon more than 1 Skeleton Warrior"


def test_skeleton_warrior_cap_uses_the_raised_skeleton_only(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nWarrior Test\nIron Ring\n{MAGE_LINE}\n{WARRIOR_LINE}")
    engine.call("skills_add_group", gems=["Summon Skeletons"], setMain=True)
    values = findings(engine, "Skeleton Warrior")[WARRIOR_LINE]["values"]
    each = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
    assert values["dpsOfAllMinions"] == pytest.approx(each, abs=0.05)
    engine.call("skills_set_main", group=1, minion="Summoned Skeleton Caster")
    assert "dpsOfAllMinions" not in findings(engine, "Skeleton Warrior")[WARRIOR_LINE]["values"]


def test_blink_arrow_clone_limit_counts_the_clones(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nShort Bow", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Blink Arrow of Bombarding Clones"], setMain=True)
    (line, estimate), = findings(engine, "Clones that fire").items()
    each = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
    assert each > 0 and estimate["values"]["dpsOfAllMinions"] == pytest.approx(3 * each, abs=0.05)


def test_blade_trap_rotations_give_two_hits_per_rotation(engine):
    engine.call("build_new", className="Shadow", level=90)
    engine.call("items_equip", text="Rarity: Normal\nGlass Shank", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Blade Trap"], setMain=True)
    (line, estimate), = [(text, model) for text, model in findings(engine, "Rotates").items() if "Dual" not in text]
    rotations = int(re.search(r"Rotates (\d+) times?$", line).group(1))
    pob = engine.call("calc_stats", stats=["AverageDamage", "TotalDPS"])["values"]
    values = estimate["values"]
    assert values["hitsPerTrap"] == 2 * rotations
    assert values["damagePerTrap"] == pytest.approx(2 * rotations * pob["AverageDamage"], abs=0.01)
    assert values["dpsAtThrowRate"] == pytest.approx(2 * rotations * pob["TotalDPS"], abs=0.01)
    dual = "Rotates +1 times if Dual Wielding"
    assert findings(engine, "Dual Wielding")[dual]["values"] == {"extraRotations": 0}
    engine.call("items_equip", text="Rarity: Normal\nGlass Shank", slot="Weapon 2")
    extra = findings(engine, "Dual Wielding")[dual]["values"]
    damage = engine.call("calc_stats", stats=["AverageDamage"])["values"]["AverageDamage"]
    assert extra["hitsPerTrap"] == 2 and extra["damagePerTrap"] == pytest.approx(2 * damage, abs=0.01)


def test_boneshatter_pulse_area_follows_pob_stun_duration(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nDriftwood Club", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Boneshatter"], setMain=True)
    (line, estimate), = findings(engine, "Pulse has").items()
    increase, step, cap = re.search(r"(\d+)% increased Area of Effect per ([\d.]+)s of Stun Duration, up to (\d+)%",
                                    line).groups()
    seconds = float(lua_exec(engine, "return POBMCP.util.output().MainHand.EnemyStunDuration"))
    values = estimate["values"]
    assert values["enemyStunSeconds"] == pytest.approx(seconds, abs=0.01)
    assert values["pulseAreaIncrease"] == min(int(cap), int(increase) * int(seconds / float(step) + 1e-9))
    engine.call("config_custom_mods", text="100% more Stun Duration on Enemies")
    doubled = findings(engine, "Pulse has")[line]["values"]
    assert doubled["enemyStunSeconds"] == pytest.approx(2 * seconds, abs=0.001)
    assert doubled["pulseAreaIncrease"] == min(int(cap), int(increase) * round(2 * seconds / float(step)))
    engine.call("config_custom_mods", text="1000% increased Stun Duration on Enemies")
    assert findings(engine, "Pulse has")[line]["values"]["pulseAreaIncrease"] == int(cap)


LIVING_LINE = re.compile(r"^Living Lightning Minions Attack (\d+) times before dissipating$")
MINION_LIST = "return tostring(POBMCP.util.env().player.mainSkill.activeEffect.grantedEffect.minionList)"


def test_living_lightning_minion_damage_comes_from_its_unused_minion_list(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc", "Living Lightning"], setMain=True)
    (line, estimate), = [(t, m) for t, m in findings(engine, "Living Lightning Minions").items() if LIVING_LINE.match(t)]
    attacks = int(LIVING_LINE.match(line).group(1))
    assert estimate["values"] == {"attacksPerMinion": attacks}
    engine.call("skills_set_main", group=1, skill="Summon Living Lightning")
    before = engine.call("calc_stats", stats=["Cooldown", "TotalDPS"])["values"]
    values = findings(engine, "Living Lightning Minions")[line]["values"]
    assert lua_exec(engine, MINION_LIST) == b"nil"
    assert engine.call("calc_stats", stats=["Cooldown", "TotalDPS"])["values"] == before
    per_attack = values["damagePerAttack"]
    assert per_attack > 0 and values["damagePerMinion"] == pytest.approx(attacks * per_attack, abs=0.05)
    assert values["minionsPerSummon"] == 1 and values["maxSummonsPerSecond"] == pytest.approx(1 / before["Cooldown"])
    assert values["dpsIfSummonedOnCooldown"] == pytest.approx(attacks * per_attack / before["Cooldown"], rel=0.001)


GRANTED_CASES = [
    ("Marauder", "Rusted Sword", ["Double Strike", "Windburst"], "Trigger Windburst", "Windburst"),
    ("Marauder", "Rusted Sword", ["Double Strike", "Windburst"], "Triggered by Supported Attack", "Windburst"),
    ("Witch", None, ["Arc", "Living Lightning"], "Trigger Summon Living Lightning", "Summon Living Lightning"),
    ("Witch", None, ["Arc", "Living Lightning"], "deals Lightning Damage with a Hit", "Summon Living Lightning"),
    ("Witch", "Driftwood Wand", ["Power Siphon", "Greater Kinetic Instability"], "Trigger Kinetic Flux", "Kinetic Flux"),
    ("Witch", None, ["Flesh Offering", "Hiveborn"], "Trigger Summon Hiveborn", "Summon Hiveborn"),
    ("Ranger", "Driftwood Wand", ["Kinetic Rain"], "Kinetic Rain explode", "Kinetic Anomaly"),
]


@pytest.mark.parametrize("class_name, weapon, gems, query, granted", GRANTED_CASES)
def test_trigger_lines_give_the_granted_skill_numbers(engine, class_name, weapon, gems, query, granted):
    engine.call("build_new", className=class_name, level=90)
    if weapon:
        engine.call("items_equip", text=f"Rarity: Normal\n{weapon}", slot="Weapon 1")
    engine.call("skills_add_group", gems=gems, setMain=True)
    main = engine.call("build_info")["mainSkill"]
    (estimate,) = [model for line, model in findings(engine, query).items() if query in line]
    values = estimate["values"]
    assert main == gems[0] and values["grantedSkill"] == granted
    engine.call("skills_set_main", group=1)
    assert engine.call("build_info")["mainSkill"] == main
    assert ("minionDPS" in values) == (granted == "Summon Hiveborn")
    engine.call("skills_set_main", group=1, skill=values["skillIndex"])
    assert engine.call("build_info")["mainSkill"] == granted
    pob = engine.call("calc_stats", stats=["TotalDPS", "Speed", "AverageDamage"])["values"]
    assert {"grantedSkillDPS", "averageDamage"} & set(values)
    for key, stat in [("grantedSkillDPS", "TotalDPS"), ("averageDamage", "AverageDamage")]:
        assert (key in values) == (stat in pob) and values.get(key) == pytest.approx(pob.get(stat), abs=0.01)
    assert values["usesPerSecond"] == pytest.approx(pob["Speed"], abs=0.01)
    if "minionDPS" in values:
        minion = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
        assert values["minionDPS"] == pytest.approx(minion, abs=0.01)


def test_trigger_line_outside_the_main_group_says_how(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Double Strike", "Windburst"])
    engine.call("skills_add_group", gems=["Cleave"], setMain=True)
    (estimate,) = [model for line, model in findings(engine, "Trigger Windburst").items() if "Trigger Windburst" in line]
    assert "values" not in estimate and "Windburst" in estimate["how"]
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nShort Bow", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Kinetic Rain"], setMain=True)
    (estimate,) = [model for line, model in findings(engine, "Kinetic Rain explode").items() if "explode" in line]
    assert estimate["values"] == {"grantedSkill": "Kinetic Anomaly", "skillIndex": 2}
    assert estimate["how"].startswith("PoB disables Kinetic Anomaly here: ")


VOLLEY_LINE = ("With at least 40 Dexterity in Radius, Barrage fires an additional 6 projectiles simultaneously on the "
               "first and final attacks")


@pytest.mark.parametrize("part", ["1 Projectile", "All Projectiles"])
def test_barrage_volley_fire_adds_projectiles_at_both_ends(engine, part):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nShort Bow", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Rare\nVolley Test\nIron Ring\n{VOLLEY_LINE}")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert findings(engine, "Barrage fires")[VOLLEY_LINE]["values"] == {"extraProjectilesPerSequence": 12}
    engine.call("skills_add_group", gems=["Barrage"], setMain=True)
    engine.call("skills_set_main", group=2, part=part)
    values = findings(engine, "Barrage fires")[VOLLEY_LINE]["values"]
    pob = engine.call("calc_stats", stats=["ProjectileCount", "TotalDPS"])["values"]
    each = pob["TotalDPS"] / (pob["ProjectileCount"] if part == "All Projectiles" else 1)
    assert values["projectilesPerSequence"] == pob["ProjectileCount"]
    assert values["dpsPerProjectile"] == pytest.approx(each, abs=0.01)
    assert values["dpsIfAllHitOneTarget"] == pytest.approx(each * (pob["ProjectileCount"] + 12), abs=0.05)


def test_barrage_of_volley_fire_gem_line_adds_its_projectiles(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nShort Bow", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Barrage of Volley Fire"], setMain=True)
    (line, estimate), = findings(engine, "first and final shots").items()
    extra = int(re.search(r"fire (\d+) additional", line).group(1))
    count = engine.call("calc_stats", stats=["ProjectileCount"])["values"]["ProjectileCount"]
    values = estimate["values"]
    assert values["extraProjectilesPerSequence"] == 2 * extra and values["projectilesPerSequence"] == count


SENTINEL_LINE = "25% Chance to Summon a Normal Sentinel of Dominance on Hitting"


def test_dominating_blow_sentinels_from_hit_rate_and_duration(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Dominating Blow"], setMain=True)
    engine.call("config_custom_mods", text="300% increased Attack Speed")
    values = findings(engine, "Sentinel of Dominance on Hitting")[SENTINEL_LINE]["values"]
    pob = engine.call("calc_stats", stats=["Speed", "HitChance", "DurationSecondary"])["values"]
    rate = pob["Speed"] * pob["HitChance"] / 100 * 0.25
    assert values["maximumNormalSentinels"] == 9 and values["sentinelsPerSecond"] == pytest.approx(rate, abs=0.01)
    assert rate * pob["DurationSecondary"] > 9 and values["averageSentinels"] == 9
    each = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
    assert each > 0 and values["dpsOfAllSentinels"] == pytest.approx(each * values["averageSentinels"], rel=0.01)
    engine.call("config_custom_mods", text="90% less Attack Speed")
    slow = findings(engine, "Sentinel of Dominance on Hitting")[SENTINEL_LINE]["values"]
    speed = engine.call("calc_stats", stats=["Speed"])["values"]["Speed"]
    slow_rate = speed * pob["HitChance"] / 100 * 0.25
    assert slow["averageSentinels"] == pytest.approx(slow_rate * pob["DurationSecondary"], abs=0.01)
    assert 0 < slow["averageSentinels"] < 9
    engine.call("skills_set_main", group=1, minion="AxisEliteSoldierDominatingBlowVaal")
    assert "dpsOfAllSentinels" not in findings(engine, "Sentinel of Dominance on Hitting")[SENTINEL_LINE]["values"]
