"""Lines carrying the main skill to more enemies (splash, extra targets, spreads, extra projectiles) get PoB numbers."""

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


FREEZE_LINE = "Freezes you inflict spread to other Enemies within 1.2 metres"


def test_spreading_freezes_take_the_main_skill_freeze(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nFreeze Test\nIron Ring\n{FREEZE_LINE}")
    engine.call("config_custom_mods", text="50% chance to Freeze\n30% increased Freeze Duration on Enemies")
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    fireball = estimates(engine, "Freezes you inflict")[FREEZE_LINE]
    assert not fireball["values"] and "chance to freeze" in fireball["how"]
    engine.call("skills_add_group", gems=["Ice Nova"], setMain=True)
    values = estimates(engine, "Freezes you inflict")[FREEZE_LINE]["values"]
    pob = engine.call("calc_stats", stats=["FreezeChance", "FreezeDurationMod"])["values"]
    assert values["freezeChanceOnHit"] == pytest.approx(pob["FreezeChance"], abs=0.01) and pob["FreezeChance"] > 50
    assert values["freezeDurationMultiplier"] == pytest.approx(pob["FreezeDurationMod"], abs=0.01) == 1.3


@pytest.mark.parametrize(("gem", "trigger"), [("Contagion", "dies"), ("Contagion of Transference", "is Hit")])
def test_contagion_spreads_its_damage_over_time(engine, gem, trigger):
    line = f"Spreads when affected Enemy {trigger}"
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=[gem])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "values" not in estimates(engine, "Spreads when")[line]
    engine.call("skills_set_main", group=1)
    estimate = estimates(engine, "Spreads when")[line]
    assert f"when the affected enemy {trigger} it spreads" in estimate["how"]
    dot = engine.call("calc_stats", stats=["TotalDot"])["values"]["TotalDot"]
    assert dot > 0 and estimate["values"]["dotDPSOnEachSpreadEnemy"] == pytest.approx(dot, abs=0.01)


FORK_LINE = "Projectiles have 40% chance for an additional Projectile when Forking"
NOTABLE_FORK_LINE = "Projectiles have 50% chance for an additional Projectile when Forking"


def test_extra_fork_projectiles_multiply_over_every_fork(engine):
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip", text="Rarity: Normal\nCrude Bow", slot="Weapon 1")
    engine.call("config_custom_mods", text="Skills fire 2 additional Projectiles")
    engine.call("skills_add_group", gems=["Siege Ballista of Splintering"])
    engine.call("skills_add_group", gems=["Barrage"], setMain=True)
    assert "values" not in estimates(engine, "when Forking")[FORK_LINE]
    engine.call("skills_set_main", group=1)
    values = estimates(engine, "when Forking")[FORK_LINE]["values"]
    pob = engine.call("calc_stats", stats=["ForkCountMax", "ProjectileCount"])["values"]
    forks, fired = pob["ForkCountMax"], pob["ProjectileCount"]
    assert forks == 2 and fired == 3 and values["projectilesPerFork"] == 2.4 and values["forksPerProjectile"] == forks
    assert values["projectilesAfterEveryFork"] == pytest.approx(fired * 2.4 ** forks, abs=0.01)
    assert values["withoutThisLine"] == fired * 2 ** forks
    engine.call("tree_allocate", nodes=["Split Shot"])
    notable = estimates(engine, "when Forking")[NOTABLE_FORK_LINE]["values"]
    assert notable["projectilesAfterEveryFork"] == pytest.approx(fired * 2.5 ** forks, abs=0.01)
    engine.call("skills_set_main", group=2)
    notable = estimates(engine, "when Forking")[NOTABLE_FORK_LINE]["values"]
    barrage = engine.call("calc_stats", stats=["ProjectileCount"])["values"]["ProjectileCount"]
    assert notable == {"projectilesPerFork": 2.5, "forksPerProjectile": 0, "projectilesAfterEveryFork": barrage,
                       "withoutThisLine": barrage}


@pytest.mark.parametrize(("gem", "every"), [("Icicle Mine", 2), ("Pyroclast Mine", 3)])
def test_mines_fire_more_projectiles_later_in_the_detonation_sequence(engine, gem, every):
    line = f"Fires an additional Projectile for every {every} prior Mines in Detonation Sequence"
    engine.call("build_new", className="Shadow", level=90)
    engine.call("skills_add_group", gems=[gem])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    assert "values" not in estimates(engine, "prior Mines")[line]
    engine.call("skills_set_main", group=1)
    pob = engine.call("calc_stats", stats=["ActiveMineLimit", "ProjectileCount"])["values"]
    fired = pob["ProjectileCount"]
    for mines, setting in ((pob["ActiveMineLimit"], "mine limit"), (5, "active mines")):
        if setting == "active mines":
            engine.call("skills_set_main", group=1, mines=mines)
        estimate = estimates(engine, "prior Mines")[line]
        extra = [prior // every for prior in range(int(mines))]
        assert setting in estimate["how"] and estimate["values"] == pytest.approx({
            "minesInSequence": mines, "projectilesFromFirstMine": fired, "projectilesFromLastMine": fired + extra[-1],
            "averageProjectilesPerMine": fired + sum(extra) / mines}, abs=0.01)


CHANCE_LINE = "Projectiles have 50% chance to Return to you"
SUPPORT_LINE = "Projectiles from Supported Skills Return to you"


def return_values(dps, chance, factor):
    return pytest.approx({"returnChance": chance, "returnHitDamageMultiplier": factor,
                          "returnHitDPSOnOneTarget": dps * factor * chance,
                          "hitDPSIfTheReturnHits": dps * (1 + factor * chance)}, abs=0.02)


def test_returning_projectiles_hit_the_target_again(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nReturn Test\nIron Ring\n{CHANCE_LINE}")
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    assert "values" not in estimates(engine, "Return to you")[CHANCE_LINE]
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    dps = engine.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    assert estimates(engine, "Return to you")[CHANCE_LINE]["values"] == return_values(dps, 0.5, 1)
    engine.call("skills_add_group", gems=[{"name": "Fireball"}, {"name": "Returning Projectiles", "level": 1}],
                setMain=True)
    found = estimates(engine, "Return to you")
    assert dps == engine.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    assert found[SUPPORT_LINE]["values"] == return_values(dps, 1, 0.3)
    assert found[CHANCE_LINE]["values"] == return_values(dps, 0.5, 0.3)


def test_item_returns_apply_to_any_projectile_skill_and_gem_returns_to_their_own(engine):
    relic, gyre = "Projectiles Return to you from final target", "Projectiles Return to you"
    engine.call("build_new", className="Ranger", level=90)
    engine.call("items_equip_unique", name="Relic of the Cycle")
    engine.call("skills_add_group", gems=["Vaal Venom Gyre"])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    found = estimates(engine, "Return to you")
    dps = engine.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    assert found[relic]["values"] == return_values(dps, 1, 1) and "values" not in found[gyre]
    engine.call("items_equip", text="Rarity: Normal\nNailed Fist", slot="Weapon 1")
    engine.call("skills_set_main", group=1)
    dps = engine.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    assert dps > 0 and estimates(engine, "Return to you")[gyre]["values"] == return_values(dps, 1, 1)
