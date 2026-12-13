"""Lines that decide a Configuration condition on you become config values (or numbers) for set_config."""

from __future__ import annotations

import math

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine

SHACKLES = ("Rarity: Unique\nShackles of the Wretched\nChain Gloves\nSockets: B-B-B-B\n"
            "Hexes applied by Socketed Curse Skills are Reflected back to you\n50% increased Stun and Block Recovery")
HEX_LINE = "Hexes applied by Socketed Curse Skills are Reflected back to you"


def estimates(engine, query):
    result = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return {f["line"]: f["model"]["estimate"] for f in result if (f.get("model") or {}).get("estimate")}


def stats(engine, *names):
    return engine.call("calc_stats", stats=list(names))["values"]


def ring(engine, *lines):
    engine.call("items_equip", text="Rarity: Rare\nState Test\nIron Ring\n" + "\n".join(lines), slot="Ring 1")


def test_socketed_hexes_reflected_to_you_become_curses_on_you(engine):
    engine.call("build_new", className="Templar", level=90)
    engine.call("items_equip", text=SHACKLES, slot="Gloves")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "no hex skill" in estimates(engine, "Hexes applied")[HEX_LINE]["how"]
    engine.call("skills_add_group", gems=["Despair", "Vulnerability", "Assassin's Mark"], slot="Gloves")
    engine.call("skills_add_group", gems=["Bane"], slot="Gloves")
    engine.call("items_equip", text="Rarity: Rare\nPlain Test\nPlate Vest\nSockets: B-B\n+10 to maximum Life",
                slot="Body Armour")
    engine.call("skills_add_group", gems=["Enfeeble"], slot="Body Armour")
    found = estimates(engine, "Hexes applied")[HEX_LINE]
    assert found["config"] == {"playerCursedWithDespair": 20, "playerCursedWithVulnerability": 20}
    assert found["values"]["noOption"] == ["Bane"]
    before = stats(engine, "ChaosResist")["ChaosResist"]
    engine.call("config_set", values=found["config"])
    assert stats(engine, "ChaosResist")["ChaosResist"] < before


def test_hex_reflection_clears_the_hexes_on_you_but_not_marks(engine):
    engine.call("build_new", className="Templar", level=90)
    engine.call("items_equip_unique", name="Atziri's Mirror")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert estimates(engine, "Hex Reflection")["Hex Reflection"]["values"]["hexesCleared"] == []
    before = stats(engine, "ChaosResist")["ChaosResist"]
    engine.call("config_set", values={"playerCursedWithDespair": 10, "playerCursedWithAssassinsMark": 5})
    found = estimates(engine, "Hex Reflection")["Hex Reflection"]
    assert found["config"] == {"playerCursedWithDespair": 0} and found["values"]["hexesCleared"] == ["Despair"]
    engine.call("config_set", values=found["config"])
    assert stats(engine, "ChaosResist")["ChaosResist"] == before


def test_blind_you_inflict_blinds_you(engine):
    line = "Blind you inflict is Reflected to you"
    engine.call("build_new", className="Ranger", level=90)
    ring(engine, line)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "config" not in estimates(engine, "Blind")[line]
    engine.call("config_set", values={"conditionEnemyBlinded": True})
    assert estimates(engine, "Blind")[line]["config"] == {"conditionBlinded": True}
    engine.call("config_set", values={"conditionEnemyBlinded": False})
    engine.call("config_custom_mods", text="10% global chance to Blind Enemies on hit")
    assert estimates(engine, "Blind")[line]["config"] == {"conditionBlinded": True}


def test_ailments_removed_on_flask_use_or_warcry_are_cleared(engine):
    flask, warcry = "Removes Ailments when you use a Flask", "Remove all Damaging Ailments when you Warcry"
    engine.call("build_new", className="Ranger", level=90)
    ring(engine, flask, warcry)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "config" not in estimates(engine, "Ailments")[flask]
    engine.call("config_set", values={"conditionShocked": True, "conditionBleeding": True})
    found = estimates(engine, "Ailments")
    assert found[flask]["config"] == {"conditionShocked": False, "conditionBleeding": False}
    assert found[warcry]["config"] == {"conditionBleeding": False}


def test_lingering_ground_and_banner_effects_count_as_on_you(engine):
    holy = "Effects of Consecrated Ground you create Linger for 4 seconds"
    zeal = "Effects of Consecrated Ground you create while affected by Zealotry Linger for 2 seconds"
    profane = "Effects of Profane Ground you create Linger for 4 seconds"
    banner = "Your Banner Buffs Linger on you for 3 seconds after you leave the Area"
    engine.call("build_new", className="Templar", level=90)
    ring(engine, holy, zeal, profane, banner)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    found = estimates(engine, "Linger")
    assert found[holy]["config"] == {"conditionOnConsecratedGround": True} and found[holy]["values"]["lingerSeconds"] == 4
    assert found[profane]["config"] == {"conditionOnProfaneGround": True}
    assert "config" not in found[zeal] and "Zealotry" in found[zeal]["how"]
    assert "config" not in found[banner] and "banner skill" in found[banner]["how"]
    engine.call("skills_add_group", gems=["Zealotry"])
    engine.call("skills_add_group", gems=["War Banner"])
    found = estimates(engine, "Linger")
    assert found[zeal]["config"] == {"conditionOnConsecratedGround": True} and found[zeal]["values"]["lingerSeconds"] == 2
    assert found[banner]["config"] == {"bannerPlanted": True}


def test_energy_shield_recharge_that_damage_does_not_stop(engine):
    ward = "Energy Shield Recharge is not interrupted by Damage if Recharge began Recently"
    well = "Energy Shield Recharge is not delayed by Damage during Effect"
    engine.call("build_new", className="Witch", level=90)
    ring(engine, ward, well)
    engine.call("config_custom_mods", text="+300 to maximum Energy Shield")
    found = estimates(engine, "Energy Shield Recharge")
    out = stats(engine, "EnergyShieldRecharge", "EnergyShieldRechargeDelay", "EnergyShield")
    rate = out["EnergyShieldRecharge"]
    assert rate > 0 and found[well]["values"]["rechargePerSecond"] == pytest.approx(rate, abs=0.01)
    assert found[ward]["values"]["rechargeDelaySeconds"] == pytest.approx(out["EnergyShieldRechargeDelay"], abs=0.01)
    assert found[ward]["values"]["perRechargeStart"] == pytest.approx(min(4 * rate, out["EnergyShield"]), abs=0.01)
    engine.call("config_custom_mods", text="10000% increased Energy Shield Recharge Rate")
    found = estimates(engine, "Energy Shield Recharge")
    assert found[ward]["values"]["perRechargeStart"] == pytest.approx(stats(engine, "EnergyShield")["EnergyShield"],
                                                                      abs=0.01)


def test_vaal_molten_shell_reflects_up_to_its_absorb_limit(engine):
    engine.call("build_new", className="Marauder", level=90)
    no_shell = lua_exec(engine, 'local e = POBMCP.util.gapEstimate("Reflects 9000% of Damage taken from Buff as Fire '
                                'Damage each second,", "Vaal Molten Shell", true); return e.how')
    assert b"add Vaal Molten Shell" in no_shell
    engine.call("skills_add_group", gems=["Vaal Molten Shell"])
    engine.call("skills_add_group", gems=["Heavy Strike"], setMain=True)
    found = next(iter(estimates(engine, "Damage taken from Buff").values()))
    absorb = lua_exec(engine, "return POBMCP.util.output().sharedGuardAbsorb")
    assert absorb > 0 and found["config"] == {"VaalMoltenShellDamageMitigated": math.floor(absorb)}
    assert found["values"]["reflectedPerSecondAtMost"] == pytest.approx(absorb * 90, abs=0.05)
    engine.call("skills_set_main", group=1)
    assert stats(engine, "AverageHit").get("AverageHit", 0) == 0
    engine.call("config_set", values=found["config"])
    assert stats(engine, "AverageHit")["AverageHit"] > 0


def test_lingering_blades_count_once_animate_weapon_can_animate_them(engine):
    bladefall = "Leaves a Lingering Blade in the ground for every Volley"
    trarthus = "5 Blades fall per Volley, which will then Linger in the ground"
    bows = "Animated Lingering Blades become Bows"
    engine.call("build_new", className="Shadow", level=90)
    engine.call("skills_add_group", gems=["Bladefall"], setMain=True)
    engine.call("skills_add_group", gems=["Bladefall of Trarthus"])
    found = estimates(engine, "Blade")
    assert "config" not in found[bladefall] and "add Animate Weapon" in found[trarthus]["how"]
    engine.call("skills_add_group", gems=["Animate Weapon of Ranged Arms"])
    found = estimates(engine, "Blade")
    expected = {"animateWeaponLingeringBlade": True}
    assert found[bladefall]["config"] == found[trarthus]["config"] == found[bows]["config"] == expected
    engine.call("build_new", className="Shadow", level=90)
    engine.call("skills_add_group", gems=["Animate Weapon of Ranged Arms"], setMain=True)
    engine.call("skills_add_group", gems=["Ethereal Knives"])
    assert "config" not in estimates(engine, "Blade")[bows]
    engine.call("skills_add_group", gems=["Ethereal Knives of Lingering Blades"])
    found = estimates(engine, "Blade")
    assert found[bows]["config"] == expected
    assert found["Each Projectile fired remains in the ground as a Lingering Blade"]["config"] == expected


def test_socketed_curse_auras_also_curse_you(engine):
    aura_line = "Curse Auras from Socketed Skills also affect you"
    rotblood = "Rarity: Unique\nRotblood Promise\nUnset Ring\nSockets: B\n"
    engine.call("build_new", className="Templar", level=90)
    engine.call("items_equip", text=rotblood + aura_line, slot="Ring 1")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("skills_add_group", gems=["Despair"], slot="Ring 1")
    found = estimates(engine, "Curse Auras")[aura_line]
    assert "config" not in found and "no curse aura" in found["how"]
    engine.call("items_equip", slot="Ring 1",
                text=rotblood + "Socketed Gems are Supported by Level 20 Blasphemy Support\n" + aura_line)
    found = estimates(engine, "Curse Auras")[aura_line]
    assert found["config"] == {"playerCursedWithDespair": 20} and found["values"]["hexesOnYou"] == ["Despair"]
