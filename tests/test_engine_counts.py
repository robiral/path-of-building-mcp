"""Lines that set how many bolts or minions a skill makes get numbers from PoB's own output for one of them."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine


def findings(engine, query):
    result = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return {f["line"]: f["model"].get("estimate") for f in result if "line" in f and f.get("model")}


PER_USE_CASES = [
    ("Vaal Firestorm", "Bolts", "16 Bolts", "boltsPerUse", 16),
    ("Vaal Fireball", "in a spiral", "Fires 32 Projectiles in a spiral", "projectilesPerUse", 32),
    ("Vaal Spectral Throw", "mirrored spirals", "Fires 8 Projectiles in each of two mirrored spirals",
     "projectilesPerUse", 16),
    ("Eye of Winter of Transience", "Shard Projectiles", "Fires 12 Shard Projectiles in a Spiral while flying, then ends",
     "shardsPerUse", 12),
]


@pytest.mark.parametrize(("gem", "query", "line", "key", "count"), PER_USE_CASES)
def test_bolts_and_spirals_multiply_one_hit_average_damage(engine, gem, query, line, key, count):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=[gem])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "values" not in (findings(engine, query).get(line) or {})
    engine.call("skills_set_main", group=1)
    values = findings(engine, query)[line]["values"]
    hit = engine.call("calc_stats", stats=["AverageDamage"])["values"]["AverageDamage"]
    assert hit > 0 and values[key] == count and values["damagePerHit"] == pytest.approx(hit, abs=0.01)
    assert values["damagePerUseIfAllHitOneTarget"] == pytest.approx(count * hit, rel=0.001)


SPIRIT_LINE = "With at least 40 Dexterity in Radius, Animate Weapon can Animate up to 12 Ranged Weapons"


def test_spirit_guards_ranged_weapons_count_animated_weapons(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Rare\nGuard Test\nIron Ring\n{SPIRIT_LINE}")
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True)
    assert findings(engine, "Ranged Weapons")[SPIRIT_LINE]["values"] == {"count": 12}
    engine.call("skills_add_group", gems=["Animate Weapon"], setMain=True)
    values = findings(engine, "Ranged Weapons")[SPIRIT_LINE]["values"]
    each = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
    assert each > 0 and values["dpsPerMinion"] == pytest.approx(each, abs=0.01)
    assert values["dpsOfAllMinions"] == pytest.approx(12 * each, rel=0.001)


FROSTBOLT_CASES = [
    ("Ice Nova of Frostbolts", "Can expand from up to 2 Frostbolt Projectiles", "iceNovaCastOnFrostbolt", 2),
    ("Vortex of Projection", "Can explode from up to 5 Frostbolt Projectiles", "vortexCastOnFrostbolt", 5),
]


@pytest.mark.parametrize(("gem", "line", "var", "most"), FROSTBOLT_CASES)
def test_skills_cast_on_frostbolt_set_pobs_option_once_frostbolt_is_in_the_build(engine, gem, line, var, most):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=[gem], setMain=True)
    assert "add Frostbolt" in findings(engine, "Frostbolt Projectiles")[line]["how"]
    engine.call("skills_add_group", gems=["Frostbolt"])
    found = findings(engine, "Frostbolt Projectiles")[line]
    assert found["config"] == {var: True} and found["values"] == {"frostboltsPerCast": most}
    names = ["AverageDamage", "TotalDot"]
    before = engine.call("calc_stats", stats=names)["values"]
    engine.call("config_set", values=found["config"])
    assert engine.call("calc_stats", stats=names)["values"] != before
