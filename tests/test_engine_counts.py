"""Lines that set how many bolts or minions a skill makes get numbers from PoB's own output for one of them."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine


def findings(engine, query):
    result = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return {f["line"]: f["model"].get("estimate") for f in result if "line" in f and f.get("model")}


def test_vaal_firestorm_bolts_multiply_one_bolt_average_damage(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Vaal Firestorm"])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "values" not in (findings(engine, "Bolts").get("16 Bolts") or {})
    engine.call("skills_set_main", group=1)
    values = findings(engine, "Bolts")["16 Bolts"]["values"]
    hit = engine.call("calc_stats", stats=["AverageDamage"])["values"]["AverageDamage"]
    assert hit > 0 and values["boltsPerUse"] == 16 and values["damagePerBolt"] == pytest.approx(hit, abs=0.01)
    assert values["damagePerUseIfAllBoltsHit"] == pytest.approx(16 * hit, abs=0.05)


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
