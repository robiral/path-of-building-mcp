"""Offline and PoB-verified checks for the gear guide and the items, tree and economy guide repairs."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from conftest import requires_pob
from pob_mcp import knowledge, paths
from pob_mcp.paths import KNOWLEDGE_DIR

UNIQUES = (
    "Progenesis", "Taste of Hate", "Bottled Faith", "Dying Sun", "Oriath's End", "Rumi's Concoction",
    "Wine of the Prophet", "Cinderswallow Urn", "Atziri's Promise", "Sin's Rebirth", "Kiara's Determination",
    "The Tides of Time", "Mageblood", "The Battle Within", "Grasping Nightshade", "Mightblood Ire",
    "Sap of the Seasons", "Wildfire Phloem", "Watcher's Eye", "Forbidden Flame", "Forbidden Flesh",
    "Impossible Escape", "Thread of Hope", "The Light of Meaning", "That Which Was Taken", "Stormshroud",
    "Firesong", "Ancestral Vision", "Bloodnotch", "Immutable Force", "Rational Doctrine", "The Balance of Terror",
    "Megalomaniac", "Intuitive Leap", "Unnatural Instinct", "Emperor's Might", "Emperor's Wit", "Emperor's Cunning",
    "Emperor's Mastery", "Putrid Seed", "Lethal Pride", "Brutal Restraint", "Glorious Vanity", "Elegant Hubris",
    "Militant Faith", "Heroic Tragedy", "Festering Vengeance", "Extinguishing Grasp", "Baleful Dominion",
    "Destructive Aspiration", "Reclaimed Malevolence",
)
UNIQUE_FILES = ("jewel.lua", "flask.lua", "belt.lua", "tincture.lua", "Special/Generated.lua")
CLUSTER_ENCHANTS = (
    "Attack Damage", "Axe and Sword Damage", "Bow Damage", "Physical Damage", "Fire Damage", "Cold Damage",
    "Lightning Damage", "Chaos Damage", "Spell Damage", "Elemental Damage", "Minion Damage", "Damage over Time",
    "Fire Damage over Time", "Critical Chance", "Damage while you have a Herald", "Life",
    "Chance to Suppress Spell Damage", "Armour", "Energy Shield", "Chaos Resistance", "Chance to Block Attack Damage",
    "Reservation Efficiency", "Curse Effect",
)
CLUSTER_NOTABLES = (
    "Feed the Fury", "Fuel the Fight", "Drive the Destruction", "Martial Prowess", "Heavy Hitter", "Iron Breaker",
    "Master the Fundamentals", "Force Multiplier", "Prismatic Heart", "Widespread Destruction", "Burning Bright",
    "Smoking Remains", "Deep Chill", "Storm Drinker", "Thunderstruck", "Dark Ideation", "Overwhelming Malice",
    "Unholy Grace", "Practiced Caster", "Arcane Heroism", "Thaumophage", "Renewal", "Vicious Bite",
    "Wasting Affliction", "Haemorrhage", "Cooked Alive", "Pressure Points", "Quick Getaway", "Endbringer",
    "Agent of Destruction", "Fettle", "Untouchable", "Aerialist", "Prismatic Carapace", "Will Shaper",
    "Born of Chaos", "Rote Reinforcement", "Introspection", "Evil Eye",
)
ANOINTS = (
    "Cloth and Chain", "Instinct", "Quickstep", "Arsonist", "Executioner", "Martial Experience", "Elemental Focus",
    "Robust", "Vampirism", "Freedom of Movement", "Practical Application", "Divine Fury", "Annihilation",
    "Corruption", "Holy Dominion", "Melding", "Tireless", "Whispers of Doom", "Constitution", "Heart of the Warrior",
    "Discipline and Training", "Thick Skin", "Cruel Preparation", "Sovereignty", "Influence", "Charisma",
    "Malicious Intent", "Measured Fury", "Fervour",
)
PRISMATIC_ANOINTS = (
    "Tranquility", "Tenacity", "Crusader", "Heart of Darkness", "Force of Darkness", "Cleansed Thoughts",
    "Aspect of Stone", "Legacy of the Wilds",
)
RECIPE_BASES = {"Granite Flask", "Divine Life Flask", "Large Cluster Jewel", "Small Cluster Jewel"}
RECIPE = re.compile(r"^craft_rare\((.*)\)$", re.M)
ENGINE_ARGS = {"item_level": "itemLevel"}


def _guide(topic: str) -> str:
    return (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")


def _pob_src() -> Path:
    root = paths.find_pob_root()
    assert root is not None
    return root / "src"


def _recipes() -> list[dict]:
    out = []
    for args in RECIPE.findall(_guide("gear")):
        call = ast.parse(f"f({args})", mode="eval").body
        out.append({kw.arg: ast.literal_eval(kw.value) for kw in call.keywords})
    return out


def _anoint_recipes(tree: str) -> dict[str, list[str]]:
    recipes = {}
    starts = [(m.start(), m.group(1)) for m in re.finditer(r'\["name"\] = "([^"]+)"', tree)] + [(len(tree), "")]
    for (start, name), (end, _) in zip(starts, starts[1:]):
        found = re.search(r'\["recipe"\] = \{\s*"(\w+)",\s*"(\w+)",\s*"(\w+)"', tree[start:end])
        if found:
            recipes[name] = list(found.groups())
    return recipes


def test_gear_guide_registered_and_non_empty():
    assert "gear" in {entry["topic"] for entry in knowledge.topics()}
    text = knowledge.read("gear")
    assert text is not None and text.startswith("# ")


def test_repaired_tree_items_economy_facts():
    tree = _guide("tree")
    assert "share the 8 normal ascendancy points" in tree
    assert "use their own points" not in tree
    for fact in ("Heroic Tragedy", "Festering Vengeance", "Reclaimed Malevolence", "Prismatic Oil", "Keystones cannot"):
        assert fact in tree

    items = _guide("items")
    assert '"Widespread Destruction"])' in items
    assert '"Fire Resistance"])' not in items
    assert "melee weapon attacks only" in items
    assert "{exarch}" in items and "{eater}" in items
    assert "Heroic Tragedy" in items and "rolls the middle seed" in items

    economy = _guide("economy")
    cheap = [line for line in economy.splitlines() if line.startswith("| Cheap enablers")]
    assert len(cheap) == 1 and "Progenesis" not in cheap[0]
    assert "Progenesis from Uber Maven" in economy
    assert "White sockets give no +10% bonus" in economy
    assert "`add_skill_group(slot=...)`" in economy

    gear = _guide("gear")
    for name in ("The Balance of Terror", "The Light of Meaning", "The Tides of Time", "Heroic Tragedy"):
        assert name in gear
    assert "Weight-0 legacy suffixes cannot roll" in gear and "`of Staunching`" in gear
    assert "## Tinctures (melee weapon attacks only)" in gear
    assert "no implicits parameter" in gear


@requires_pob
def test_gear_uniques_exist_in_pob():
    gear = _guide("gear")
    assert [name for name in UNIQUES if name not in gear] == []
    folder = _pob_src() / "Data" / "Uniques"
    texts = {name: (folder / name).read_text(encoding="utf-8") for name in UNIQUE_FILES}
    lines = {line.strip().rstrip(",").strip('"') for text in texts.values() for line in text.splitlines()}
    if 'table.insert(forbidden[name], "Forbidden " .. name)' in texts["Special/Generated.lua"]:
        lines |= {"Forbidden Flame", "Forbidden Flesh"}
    assert [name for name in UNIQUES if name not in lines] == []


@requires_pob
def test_gear_cluster_enchants_and_notables_exist_in_pob():
    gear = _guide("gear")
    assert [name for name in CLUSTER_ENCHANTS + CLUSTER_NOTABLES if f"`{name}`" not in gear] == []
    data = _pob_src() / "Data"
    jewels = (data / "ClusterJewels.lua").read_text(encoding="utf-8")
    mods = (data / "ModJewelCluster.lua").read_text(encoding="utf-8")
    assert [name for name in CLUSTER_ENCHANTS if f'name = "{name}",' not in jewels] == []
    assert [name for name in CLUSTER_NOTABLES if f'"1 Added Passive Skill is {name}"' not in mods] == []
    order = re.search(r"notableSortOrder = \{(.*?)\n\t\}", jewels, re.S).group(1)
    rank = {name: int(value) for name, value in re.findall(r'\["([^"]+)"\] = (\d+)', order)}
    assert rank["Martial Prowess"] < rank["Fuel the Fight"] < rank["Feed the Fury"]
    assert rank["Widespread Destruction"] < rank["Smoking Remains"] < rank["Burning Bright"]


@requires_pob
def test_gear_anoints_have_330_recipes():
    gear = _guide("gear")
    assert [name for name in ANOINTS + PRISMATIC_ANOINTS if f"`{name}`" not in gear] == []
    tree = (_pob_src() / "TreeData" / "3_30" / "tree.lua").read_text(encoding="utf-8")
    recipes = _anoint_recipes(tree)
    assert [name for name in ANOINTS if name not in recipes] == []
    assert [name for name in PRISMATIC_ANOINTS if "PrismaticOil" not in recipes.get(name, [])] == []
    assert tree.count('"PrismaticOil"') == 33 and "33 recipes" in gear


@pytest.mark.engine
@requires_pob
def test_gear_craft_rare_recipes_are_legal(engine):
    recipes = _recipes()
    assert RECIPE_BASES <= {recipe["base"] for recipe in recipes}
    engine.call("build_new", className="Marauder", level=90)
    for recipe in recipes:
        args = {ENGINE_ARGS.get(key, key): value for key, value in recipe.items()}
        result = engine.call("items_craft_rare", **args)
        label = f"{recipe['base']} {recipe['mods']}"
        assert not result.get("skipped"), label
        assert sorted(pick["request"] for pick in result["picks"]) == sorted(recipe["mods"]), label
        assert not (result.get("craftCheck") or {}).get("issues"), label
