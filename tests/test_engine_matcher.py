"""Config options suggested for an ignored line name its whole mechanic; other lines get a model or a reason."""

from __future__ import annotations

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine

COLD_SNAP = ("With at least 40 Intelligence in Radius, Cold Snap's Cooldown can be bypassed by Power Charges "
             "instead of Frenzy Charges")
SPECTRAL = "Skills used by Spectral Totems deal (40-50)% less Damage"
SPARK = "With at least 40 Intelligence in Radius, {} Projectiles"
COBALT = "Rarity: Unique\nHazardous Research\nCobalt Jewel\nLimited to: 1\nRadius: Medium\n"


def coverage(engine):
    engine.call("build_new", className="Witch", level=90)
    findings = engine.call("data_coverage", scope="all", limit=100000)["findings"]
    models, options = {}, {}
    for finding in findings:
        model = finding.get("model") or {}
        models.setdefault(finding["line"], model)
        options.setdefault(finding["line"], set()).update(c["var"] for c in model.get("config", []))
    return models, options


def test_config_options_name_the_whole_mechanic(engine):
    models, options = coverage(engine)
    assert "conditionKilledLast3Seconds" not in options["Phantasms last 15 seconds"]
    assert options["Burning Ground lasts 6 seconds"] == {"conditionOnBurningGround"}
    assert options["(20-30)% chance to gain a Frenzy Charge on Kill"] == {"conditionGainedFrenzyChargeRecently",
                                                                          "useFrenzyCharges"}
    assert "conditionEnergyShieldRechargeRecently" in options[
        "(10-20)% chance for Energy Shield Recharge to start when you Kill an Enemy"]
    assert options["Bleeding on you expires 75% slower while Moving"] == {"conditionBleeding"}
    assert "ColdSnapBypassCD" in options[COLD_SNAP]
    assert not options["20% increased Effect of Impales you inflict on non-Impaled Enemies"] & {
        "multiplierShockedNonShockedEnemyRecently"}
    assert not options["Extra Targets for Supported Skills can be found 15% further away"]
    assert not options[SPECTRAL]
    assert "channellingCycloneCheck" in options["Gains 1 Stage every 0.4 seconds while Channelling"]
    assert options["Maximum 3 Snares per Enemy"] == {"multiplierEnsnaredStackCount"}
    assert "playerCursedWithPoachersMark" not in options[
        "Cursed Enemies have a 5% chance to grant a Frenzy Charge when Hit"]
    assert "conditionEnemyCursed" in options["Cursed Enemies cannot inflict Elemental Ailments on You"]
    assert options["Does not inflict Mana Burn over time"] == {"multiplierManaBurnStacks"}
    assert not options["Inflicts Mana Burn on you when you Hit an Enemy with a Melee Weapon"] & {
        "conditionBurning", "conditionEnemyBurning"}


def test_lines_without_a_matching_option_get_a_reason_or_a_model(engine):
    models, _ = coverage(engine)
    categories = {
        "Phantasms last 15 seconds": "not simulated",
        "Mine lasts 5 seconds": "not simulated",
        "100% increased Duration of Curses on you": "not simulated",
        "Retaliation Skills become Usable for 20% longer": "not simulated",
        "Skills Supported by Spell Totem are Crab Totems": "not simulated",
        "Extra Targets for Supported Skills can be found 15% further away": "not simulated",
        "Lightning Damage of Enemies Hitting you is Lucky": "not simulated",
        "An additional Curse can be applied to you": "limit",
        "Consumes one Cooldown Use per Statue Summoned": "limit",
        "Maximum (3-5) Spectral Totems": "not simulated",
        "Creates a Smoke Cloud on Rampage": "event",
        "Damaging Retaliation Skills become Usable every 4 seconds": "event",
        SPECTRAL: "not simulated",
        "Totems which would be killed by Enemies become Spectral Totems for 8 seconds instead": "not simulated",
        "Supported Skills can only be used with Bows": "restriction",
    }
    for line, category in categories.items():
        assert models[line]["outsideCalc"]["category"] == category, line
    for line in ("Hex Reflection", "Curse Auras from Socketed Skills also affect you"):
        assert "hexes are on you" in models[line]["outsideCalc"]["reason"], line
    retaliation = models["Adds 250 to 300 Cold Damage to Retaliation Skills"]["customMod"]
    assert retaliation == "Retaliation Skills deal 250 to 300 Added Cold Damage"
    deal = models["Damageable Minions deal 30% increased Damage for each second they have been alive,"]
    take = models["up to a maximum of 50%"]
    assert deal["customMod"] == "Minions deal 150% increased Damage" and "after 5 seconds" in deal["derivation"]
    assert take["customMod"] == "Minions take 50% increased Damage" and "after 10 seconds" in take["derivation"]
    lines = [retaliation, deal["customMod"], take["customMod"]]
    parsed = engine.call("calc_parse_mod", text=lines)["results"]
    assert [entry["line"] for entry in parsed] == lines
    assert all(entry["supported"] for entry in parsed)


def test_lucky_enemy_lightning_scales_only_the_configured_lightning_hit(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name="Perquil's Toe")
    found = engine.call("data_coverage", scope="build", query="Lightning Damage of Enemies", limit=20)["findings"]
    estimate = next(f["model"]["estimate"] for f in found
                    if f["line"] == "Lightning Damage of Enemies Hitting you is Lucky")
    factor = estimate["values"]["enemyHitDamageMultiplier"]
    assert factor > 1 and set(estimate["config"]) == {"enemyLightningDamage"}
    engine.call("config_set", values={"enemyLightningDamage": 1000})
    found = engine.call("data_coverage", scope="build", query="Lightning Damage of Enemies", limit=20)["findings"]
    estimate = next(f["model"]["estimate"] for f in found
                    if f["line"] == "Lightning Damage of Enemies Hitting you is Lucky")
    assert estimate["config"]["enemyLightningDamage"] == pytest.approx(1000 * factor, abs=0.05)


def test_stuns_kills_and_enemy_effects_pob_never_simulates_get_no_config_hint(engine):
    models, _ = coverage(engine)
    reasons = {
        "Cannot be Stunned by Hits that deal only Physical Damage": "one stun avoidance chance",
        "Totems cannot be Stunned": "stuns or slows applied to them",
        "Regenerate 5% of Life over 1 second when Stunned": "when you are stunned",
        "25% chance to deal a Stunning Hit to Enemy Monsters within 6 metres when you're Stunned": "when you are stunned",
        "10% of Damage taken from Stunning Hits is Recovered as Life": "when you are stunned",
        "Enemies Killed by your Hits are destroyed": "shatter or destroy",
        "Bleeding Enemies you Kill with Hits Shatter": "shatter or destroy",
        "Cursed Enemies you Kill are destroyed": "shatter or destroy",
        "Enemies Cannot Leech Life From you": "leeching from you",
        "Monsters cannot Suppress your Spells": "suppressing your spells",
        "25% chance to create Desecrated Ground when you Block": "Desecrated Ground",
        "Burning Hoofprints": "burning hoofprints",
        "25% chance to open Chests within 6 metres when you Cast a Spell": "not combat stats",
        "steal a Modifier for this item (1 Modifier remaining)": "not combat stats",
        "10% increased Scorching Ray beam length": "or shape",
        "Nova Spells Cast at the targeted location instead of around you": "or shape",
        "During initial Duration, can be hit by your Projectiles up to 20 times": "or shape",
        "You cannot be Chilled for 3 seconds after being Chilled": "immunity after an ailment",
        "Modifiers to Trap Throwing Speed also apply to strike Frequency": "by trap throwing speed",
        "Modifiers to Trap Throwing Speed also apply to wave release Frequency": "by trap throwing speed",
    }
    for line, words in reasons.items():
        model = models[line]
        assert "config" not in model and "customMod" not in model, line
        assert words in model["outsideCalc"]["reason"], line
    covetous = models["Blinding a non-Blinded Pinnacle Atlas Boss with this Weapon will"]
    assert covetous["outsideCalc"]["category"] == "non-combat" and "config" not in covetous
    explode = models["Enemies Killed near your Banner have 20% chance to Explode, dealing a tenth of their Life as "
                     "Physical Damage"]
    assert "outsideCalc" not in explode


def test_legacy_spark_jewel_line_points_to_the_wording_pob_counts(engine):
    models, _ = coverage(engine)
    legacy, known = SPARK.format("2 additional Spark"), SPARK.format("Spark fires 2 additional")
    reason = models[legacy]["outsideCalc"]
    assert reason["category"] == "PoB gap" and f"'{known}'" in reason["reason"]
    engine.call("skills_add_group", gems=["Spark"], setMain=True)
    engine.call("tree_allocate", nodes=[61834])
    counts = []
    for line in (legacy, known):
        engine.call("items_equip", text=COBALT + line, slot="Jewel 61834")
        counts.append(lua_exec(engine, "return POBMCP.util.output().ProjectileCount"))
    assert counts[1] == counts[0] + 2
