"""Offline and PoB-verified checks for the Wave 2D guide fixes and the crafting, bossing and stacking guides."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import requires_pob
from pob_mcp import knowledge, paths
from pob_mcp.paths import KNOWLEDGE_DIR

NEW_TOPICS = ("crafting", "bossing", "stacking")

STACKING_LINES = (
    "Adds 4 to 7 Fire Damage to Attacks with this Weapon per 10 Strength",
    "Adds 1 to 80 Chaos Damage to Attacks per 80 Strength",
    "1% increased Fire Damage per 20 Strength",
    "+2 maximum Energy Shield per 5 Strength",
    "+2 to Maximum Life per 10 Dexterity",
    "1% increased Damage per 15 Dexterity",
    "Adds 1 to 12 Lightning Damage to Attacks with this Weapon per 10 Intelligence",
    "Adds 1 to 12 Lightning Damage to Attacks with this Weapon per 10 Dexterity",
    "5% increased Critical Strike Chance per 25 Intelligence",
    "+1 to Maximum Life per 2 Intelligence",
    "(20-25)% increased Spell Damage for each 200 total Mana you have Spent Recently, up to 2000%",
    "(5-10) to (20-25) Added Attack Chaos Damage per 100 Maximum Mana",
    "Gain (10-15)% of Maximum Mana as Extra Maximum Energy Shield",
    "20% increased Evasion Rating per 500 Maximum Mana",
    "1% increased Attack Damage per 450 Evasion Rating",
    "1% increased Attack Damage per 450 Armour",
    "1% increased Movement Speed per 600 Evasion Rating, up to 75%",
    "Gain Ward instead of 50% of Armour and Evasion Rating from Equipped Body Armour",
    "Gain Added Chaos Damage equal to 10% of Ward",
    "Your Maximum Frenzy Charges is equal to your Maximum Power Charges",
    "Count as having maximum number of Power Charges",
)


def _guide(topic: str) -> str:
    return (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _pob_src() -> Path:
    root = paths.find_pob_root()
    assert root is not None
    return root / "src"


def _read(rel: str) -> str:
    return (_pob_src() / rel).read_text(encoding="utf-8")


@pytest.mark.parametrize("topic", NEW_TOPICS)
def test_new_guides_registered_and_titled(topic):
    assert topic in {entry["topic"] for entry in knowledge.topics()}
    text = knowledge.read(topic)
    assert text is not None and text.startswith("# ")
    assert topic in _flat(_guide("workflow"))


def test_crit_multiplier_does_not_scale_ailments():
    ailments = _flat(_guide("ailments"))
    assert "Crit multiplier does **not** scale ailments" in ailments
    assert "flat +50% damage over time multiplier" in ailments
    assert "+98% DoT multiplier" in ailments
    archetypes = _flat(_guide("archetypes"))
    assert "multiplier does not scale ailments" in archetypes
    assert "crit and penetration do nothing for DoT (except Perfect Agony" not in archetypes
    assert "Crit multiplier does not scale ailments" in _flat(_guide("damage"))


def test_ailments_cover_bleed_keystones_and_aggravation():
    ailments = _flat(_guide("ailments"))
    for needle in ("Crimson Dance", "Voracious Flame", "200% more", "conditionEnemyMoving", "Jagged Technique",
                   "Aggravated", "multiplierWitheredStackCount", "1.5 metres are Poisoned"):
        assert needle in ailments, needle


def test_layering_shock_and_conversion_sources():
    layering = _flat(_guide("layering"))
    assert "regular jewels 20–25%)" not in layering
    assert "| Veiled craft |" not in layering
    assert "Deafening Essence of Torment 56–60%" in layering
    assert "Regular jewels cannot roll shock avoidance" in layering
    assert "Elreon" in layering and "Varhesh" in layering


def test_covens_toxicist_parse_status():
    covens = _flat(_guide("covens"))
    assert "Master Surgeon and Master Toxicist flask lines" not in covens
    assert "**is** parsed" in covens
    assert "1.5 metres are Poisoned" in covens


def test_endgame_thorns_and_yugul():
    endgame = _flat(_guide("endgame"))
    assert "reflect a fixed amount (red maps: 800 physical, 1500 elemental)" not in endgame
    assert "patch-note values, not PoB data" in endgame
    assert "`Yugul` (30% reduced curse effect, reflect)" not in endgame
    assert "Varhesh upgrade adds 30% reduced effect of curses" in endgame
    assert "guide('bossing')" in endgame
    workflow = _flat(_guide("workflow"))
    assert "patch-note figures PoB does not model" in workflow


def test_buffs_fixed_values():
    buffs = _flat(_guide("buffs"))
    assert "25% chance to Wither on hit" not in buffs
    assert "15% chance to avoid all damage from hits, 30% increased movement speed" in buffs
    assert "`buffFanaticism` | 75% more cast speed" in buffs
    assert "caps the slow at 75%" in buffs
    assert "29% reduced action speed" in buffs and "18% on rare and unique" in buffs


def test_skills_damage_defences_progression_depth():
    skills = _flat(_guide("skills"))
    assert "−(10–9)" in skills and "(20–25)% Mana Cost Efficiency" in skills
    assert "1 totem, 15 traps, 15 mines, 3 active brands, 1 curse, 30 maximum Rage" in skills
    damage = _flat(_guide("damage"))
    assert "## Charges and delivery limits" in damage
    defences = _flat(_guide("defences"))
    assert "Maximum Damage Reduction for any Damage Type is 50%" in defences
    for keystone in ("Divine Flesh", "Corrupted Soul", "Transcendence", "Inner Conviction", "Power of Purpose"):
        assert keystone in defences, keystone
    progression = _flat(_guide("progression"))
    assert "| After Act 10 | 67 | 23 |" in progression
    assert "Kraityn +8% increased movement speed" in progression
    assert "Normal 33, Cruel 55, Merciless 68, Eternal (Uber) 75" in progression
    assert "Wildwrap 57" not in progression and "Kaom's Way" not in progression


def test_stacking_and_crafting_mark_legacy_items():
    stacking = _flat(_guide("stacking"))
    for legacy in ("Iron Heart (body, no longer obtainable)", "Wildwrap (body, no longer obtainable)",
                   "Kaom's Way (ring, no longer obtainable)"):
        assert legacy in stacking, legacy
    assert "Faithguard (helmet) | (25-35)% increased Ward" in stacking
    crafting = _flat(_guide("crafting"))
    assert "there is no Essence of Desolation" in crafting
    assert "+1 to maximum number of Spectres" in crafting


@requires_pob
def test_character_constants_back_the_guides():
    misc = _read("Data/Misc.lua")
    assert '["critical_ailment_dot_multiplier_+"] = 50,' in misc
    assert '["critical_ailment_dot_multiplier_+"] = 30,' in misc
    assert '["base_critical_strike_multiplier"] = 150,' in misc
    data = _read("Modules/Data.lua")
    for needle in ("TemporalChainsEffectCap = 75", "MaxResistCap = 90", "EvadeChanceCap = 95", "AvoidChanceCap = 75",
                   "pinnacleBossPen = 15 / 5", "uberBossPen = 40 / 5"):
        assert needle in data, needle
    calc_setup = _read("Modules/CalcSetup.lua")
    assert '"Damage", "MORE", 200, "Base", 0, KeywordFlag.Bleed' in calc_setup


@requires_pob
def test_config_buffs_and_boss_presets():
    config = _read("Modules/ConfigOptions.lua")
    assert "15% Chance to Avoid all Damage from Hits\\n\\t30% increased Movement Speed" in config
    assert 'var = "buffFanaticism"' in config and 'var = "conditionEnemyMoving"' in config
    unholy = config.split('{ var = "buffUnholyMight"', 1)[1].split("end },", 1)[0]
    assert unholy.count("NewMod(") == 2 and "CanWither" in unholy
    assert '"AilmentThreshold", "MORE", 488' in config and '"AilmentThreshold", "MORE", 404' in config
    assert '"DamageTaken", "MORE", -70, "Boss"' in config
    for less, inc in ((16, 6), (32, 12), (48, 18), (64, 24), (80, 30)):
        assert f'"DamageTaken", "MORE", -{less}, "{less * 5 // 4}% Delirious"' in config
        assert f'"Damage", "INC", {inc}, "{less * 5 // 4}% Delirious"' in config
    perform = _read("Modules/CalcPerform.lua")
    assert "m_floor(75 * (1 + modDB:Sum(\"INC\", nil, \"BuffEffectOnSelf\") / 100))" in perform


@requires_pob
def test_pantheon_yugul_and_varhesh_lines():
    pantheons = _read("Data/Pantheons.lua")
    yugul = pantheons.split('name = "Soul of Yugul"', 1)[1].split('name = "Varhesh', 1)[0]
    assert "You and your Minions prevent +50% of Reflected Damage" in yugul
    assert "50% chance to Reflect Hexes" in yugul
    assert "Curses" not in yugul
    varhesh = pantheons.split('name = "Varhesh, Shimmering Aberration"', 1)[1][:300]
    assert "30% reduced Effect of Curses on you" in varhesh


@requires_pob
def test_modcache_parse_status():
    cache = _read("Data/ModCache.lua")
    parsed = 'c["Poisons you inflict during any Flask Effect have 20% chance to deal 100% more Damage"]={{'
    unparsed = 'c["When you kill a Poisoned Enemy during any Flask Effect, Enemies within 1.5 metres are Poisoned"]={nil,'
    assert parsed in cache and unparsed in cache
    assert 'c["Bleeding you inflict is Aggravated"]={nil,' in cache


@requires_pob
def test_map_reflect_is_legacy_percentage():
    map_mods = _read("Data/ModMap.lua")
    for name in ("Punishing", "Mirrored"):
        block = map_mods.split(f'["{name}"] = {{', 1)[1][:400]
        assert "values = { 13, 15, 18 }" in block
    assert "Thorns" not in map_mods


@requires_pob
def test_stacking_unique_lines_exist():
    lines: set[str] = set()
    for file in (_pob_src() / "Data" / "Uniques").glob("*.lua"):
        for line in file.read_text(encoding="utf-8").splitlines():
            lines.add(re.sub(r"^(\{[^}]*\})+", "", line.strip()))
    missing = [line for line in STACKING_LINES if line not in lines]
    assert not missing, missing


@requires_pob
def test_crafting_sources_exist():
    essence = _read("Data/Essence.lua")
    names = set(re.findall(r'name = "(?:[A-Za-z]+ )?Essence of ([A-Za-z]+)"', essence))
    assert len(names) == 25 and "Desolation" not in names
    deafening = set(re.findall(r'name = "Deafening Essence of ([A-Za-z]+)"', essence))
    assert names - deafening == {"Delirium", "Horror", "Hysteria", "Insanity", "Trickery"}
    claim = re.search(r"Desolation\)\. ([^.]+) have no Deafening tier", _flat(_guide("crafting")))
    assert claim is not None
    assert set(re.findall(r"[A-Z][a-z]+", claim.group(1))) == names - deafening
    corrupted = _read("Data/ModCorrupted.lua")
    assert '"(20-25)% increased Mana Cost Efficiency", statOrder' in corrupted
    delve = _read("Data/ModDelve.lua")
    for line in ("+1 to maximum number of Spectres", "Chaos Resistance is Zero", "10% chance to deal Double Damage"):
        assert f'"{line}"' in delve, line
    explicit = _read("Data/ModExplicit.lua")
    assert '"+(74-78) to maximum Mana", "Non-Channelling Skills have -(8-6) to Total Mana Cost"' in explicit
