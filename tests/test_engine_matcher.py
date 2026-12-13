"""Config options suggested for an ignored line name its whole mechanic; other lines get a model or a reason."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine

COLD_SNAP = ("With at least 40 Intelligence in Radius, Cold Snap's Cooldown can be bypassed by Power Charges "
             "instead of Frenzy Charges")
SPECTRAL = "Skills used by Spectral Totems deal (40-50)% less Damage"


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
    parsed = engine.call("calc_parse_mod", text=[retaliation, deal["customMod"], take["customMod"]])["results"]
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
