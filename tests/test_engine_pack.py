"""Lines that carry a skill's damage to more enemies, or set totem life effects, get numbers from PoB's own output."""

from __future__ import annotations

import pytest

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
