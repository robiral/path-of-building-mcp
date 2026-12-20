"""Offline and PoB-verified checks for the layering, triggers, minions and scaling guides."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import requires_pob
from pob_mcp import knowledge, paths
from pob_mcp.paths import KNOWLEDGE_DIR

NEW_TOPICS = ("layering", "triggers", "minions", "scaling")

KEY_TREE_NODES = (
    "Imbalanced Guard",
    "Inveterate",
    "Entrench",
    "Instinct",
    "Quickstep",
    "Reflexes",
    "Aerialist",
    "Elegant Form",
    "Untouchable",
    "Intuition",
    "Resourcefulness",
    "Magebane",
    "Acrobatics",
    "Glancing Blows",
    "Versatile Combatant",
    "Chaos Inoculation",
    "Divine Shield",
    "Ghost Dance",
    "Wicked Ward",
    "Eternal Youth",
    "Zealot's Oath",
    "Ghost Reaver",
    "Mind Over Matter",
    "Eldritch Battery",
    "The Agnostic",
    "Vaal Pact",
    "Veteran's Awareness",
    "Unwavering Stance",
    "Sanctum of Thought",
    "Asylum",
    "Charisma",
    "Sovereignty",
    "Leader of the Pack",
    "Champion of the Cause",
    "Contemplative Meditation",
    "Influence",
    "Insulated",
    "Adamant",
    "Bastion of Hope",
    "Unstoppable",
    "Unwavering Faith",
    "Divine Guidance",
    "Spellbreaker",
    "Unrelenting",
    "Avatar of Fire",
    "Elemental Overload",
    "Resolute Technique",
    "Precise Technique",
)


def _guide(topic: str) -> str:
    return (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")


def _pob_src() -> Path:
    root = paths.find_pob_root()
    assert root is not None
    return root / "src"


def test_new_guides_registered_and_non_empty():
    topics = {entry["topic"] for entry in knowledge.topics()}
    assert set(NEW_TOPICS) <= topics
    for topic in NEW_TOPICS:
        text = knowledge.read(topic)
        assert text is not None and text.startswith("# ")


def test_repaired_guide_facts():
    defences = _guide("defences")
    assert "elemental damage reduction" in defences
    assert "+4% elemental resist" not in defences

    endgame = _guide("endgame")
    assert "Purity of Ice" not in endgame
    assert "5+ stacks" in endgame
    assert "60% less ignite duration" in endgame
    assert "60% reduced shock effect" in endgame

    damage = _guide("damage")
    assert "(base crit + flat BASE crit)" in damage
    assert "HitChance²" in damage
    assert "30.3 × Repeats" in damage

    skills = _guide("skills")
    assert "floor(baseReservation × supportMult)" in skills
    assert "Automation" in skills

    progression = _guide("progression")
    assert "deletes an item from every loadout" not in progression

    layering = _guide("layering")
    for warned in ("Taste of Hate", "Purity of Ice", "Immutable Force", "Influence"):
        assert warned in layering


@requires_pob
def test_minions_spectre_ids_exist_in_pob():
    spectres = (_pob_src() / "Data" / "Spectres.lua").read_text(encoding="utf-8")
    ids = re.findall(r"`(Metadata/Monsters/[^`]+)`", _guide("minions"))
    assert len(ids) >= 20
    missing = [sid for sid in ids if f'["{sid}"]' not in spectres]
    assert not missing, f"Unknown Spectre IDs in minions.md: {missing}"


@requires_pob
def test_guide_tree_nodes_exist_in_330_tree():
    tree = (_pob_src() / "TreeData" / "3_30" / "tree.lua").read_text(encoding="utf-8")
    combined = _guide("layering") + "\n" + _guide("scaling")
    missing_from_guides = [name for name in KEY_TREE_NODES if name not in combined]
    assert not missing_from_guides, f"Expected nodes missing from guides: {missing_from_guides}"
    missing_from_tree = [name for name in KEY_TREE_NODES if f'["name"] = "{name}"' not in tree]
    assert not missing_from_tree, f"Nodes missing from PoB 3.30 tree: {missing_from_tree}"


@requires_pob
def test_config_guide_vars_exist_in_pob():
    options = (_pob_src() / "Modules" / "ConfigOptions.lua").read_text(encoding="utf-8")
    table_lines = [line for line in _guide("config").splitlines() if line.startswith("| `")]
    vars_found: list[str] = []
    for line in table_lines:
        first_cell = line.split("|")[1]
        vars_found.extend(re.findall(r"`([A-Za-z][A-Za-z0-9]+)`", first_cell))
    assert len(vars_found) >= 40
    missing = [var for var in vars_found if f'"{var}"' not in options]
    assert not missing, f"Unknown config vars in config.md: {missing}"
