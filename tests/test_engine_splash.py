"""Splash and extra-target lines PoB leaves out get each other enemy's hit DPS from the struck target's numbers."""

from __future__ import annotations

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine


def estimates(engine, query):
    result = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return {f["line"]: f["model"]["estimate"] for f in result if (f.get("model") or {}).get("estimate")}


def output(engine, path):
    return float(lua_exec(engine, f"local o = POBMCP.util.env().player.output; return {path}"))


def test_chains_of_command_minion_splash_and_its_less_splash(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip_unique", name="Chains of Command")
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True)
    full_line = "Animated and Manifested Minions' Melee Strikes deal Splash"
    less_line = "Animated and Manifested Minions' Melee Strikes deal 50% less Splash Damage"
    assert "values" not in estimates(engine, "Chains of Command")[full_line]
    engine.call("skills_add_group", gems=["Animate Weapon"], setMain=True)
    found = estimates(engine, "Chains of Command")
    each = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
    assert each > 0 and found[full_line]["values"]["splashHitDPSPerSurroundingEnemy"] == pytest.approx(each, abs=0.01)
    assert found["Damage to surrounding targets"] == found[full_line]
    assert found[less_line]["values"]["splashHitDPSPerSurroundingEnemy"] == pytest.approx(each / 2, abs=0.01)


def test_winter_burial_glacial_hammer_splashes_only_its_cold_part(engine):
    first = "With at least 40 Strength in Radius, Glacial Hammer deals"
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nDriftwood Club", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Rare\nBurial Test\nIron Ring\n{first}\n"
                "Cold-only Splash Damage to surrounding targets")
    engine.call("config_custom_mods", text="Adds 10 to 20 Fire Damage to Attacks")
    engine.call("skills_add_group", gems=["Ground Slam"], setMain=True)
    assert "values" not in estimates(engine, "Glacial Hammer deals")[first]
    engine.call("skills_add_group", gems=["Glacial Hammer"], setMain=True)
    values = estimates(engine, "Glacial Hammer deals")[first]["values"]
    cold = output(engine, "o.MainHand.ColdHitAverage")
    share = cold / (cold + output(engine, "o.MainHand.FireHitAverage") + output(engine, "o.MainHand.PhysicalHitAverage"))
    assert 0 < share < 1 and values["coldShareOfHit"] == pytest.approx(share, abs=0.01)
    total = engine.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    assert values["splashHitDPSPerSurroundingEnemy"] == pytest.approx(total * share, rel=0.01)


def test_raging_spirits_splash_their_fire_damage(engine):
    line = "Summoned Raging Spirits' Melee Strikes deal Fire-only Splash"
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name="Mark of the Red Covenant")
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True)
    assert "values" not in estimates(engine, "Fire-only Splash")[line]
    engine.call("skills_add_group", gems=["Summon Raging Spirit"], setMain=True)
    values = estimates(engine, "Fire-only Splash")[line]["values"]
    each = engine.call("calc_stats", stats=["TotalDPS"], actor="minion")["values"]["TotalDPS"]
    assert values["fireShareOfHit"] == 1 and values["splashHitDPSPerSurroundingEnemy"] == pytest.approx(each, abs=0.01)


MACE_LINE = "With at least 40 Dexterity in Radius, Dual Strike deals Splash Damage"
OFF_HAND_LINE = "With at least 40 Dexterity in Radius, Dual Strike deals Off Hand Splash Damage"


@pytest.mark.parametrize("off_hand", ["Driftwood Club", "Rusted Sword"])
def test_might_and_influence_dual_strike_splash(engine, off_hand):
    engine.call("build_new", className="Duelist", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text=f"Rarity: Normal\n{off_hand}", slot="Weapon 2")
    engine.call("items_equip", text=f"Rarity: Rare\nMight Test\nIron Ring\n{MACE_LINE}\n"
                f"to surrounding targets while wielding a Mace\n{OFF_HAND_LINE}\nto surrounding targets")
    engine.call("skills_add_group", gems=["Dual Strike"], setMain=True)
    found = estimates(engine, "Dual Strike deals")
    off = found[OFF_HAND_LINE]["values"]["splashHitDPSPerSurroundingEnemy"]
    assert off == pytest.approx(output(engine, "o.OffHand.TotalDPS"), abs=0.01)
    mace = found[MACE_LINE].get("values")
    if off_hand == "Driftwood Club":
        total = engine.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
        assert mace["splashHitDPSPerSurroundingEnemy"] == pytest.approx(total, abs=0.01) and total > off
    else:
        assert mace is None


def test_ancestral_cry_extra_targets_take_the_exerted_share(engine):
    line = "Exerted Strikes target 2 additional Enemies"
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Ancestral Cry"])
    engine.call("skills_add_group", gems=["Ground Slam"], setMain=True)
    assert estimates(engine, "Exerted Strikes")[line]["values"] == {"extraTargets": 2}
    engine.call("skills_add_group", gems=["Heavy Strike"], setMain=True)
    values = estimates(engine, "Exerted Strikes")[line]["values"]
    pob = engine.call("calc_stats", stats=["AncestralUpTimeRatio", "TotalDPS"])["values"]
    share = pob["AncestralUpTimeRatio"] / 100
    assert 0 < share < 1 and values["exertedShareOfAttacks"] == pytest.approx(share, abs=0.01)
    assert values["hitDPSPerExtraTarget"] == pytest.approx(pob["TotalDPS"] * share, abs=0.01)
    assert values["hitDPSOnAPackOfThatSize"] == pytest.approx(pob["TotalDPS"] * (1 + 2 * share), abs=0.02)
