"""Offline and PoB-verified checks for the covens guide and the 3.27-3.30 facts repaired in other guides."""

from __future__ import annotations

from pathlib import Path

from conftest import requires_pob
from pob_mcp import knowledge, paths
from pob_mcp.paths import KNOWLEDGE_DIR

BLOODLINES = {
    "Abyssal Bloodline": "Abyssal",
    "Aul Bloodline": "Aul",
    "Breachlord Bloodline": "Breachlord",
    "Velka Bloodline": "Brinerot",
    "Catarina Bloodline": "Catarina",
    "Delirious Bloodline": "Delirious",
    "Farrul Bloodline": "Farrul",
    "Nameless Bloodline": "KingInTheMists",
    "Lycia Bloodline": "Lycia",
    "Saresh Bloodline": "Necromantic",
    "Olroth Bloodline": "Olroth",
    "Oshabi Bloodline": "Oshabi",
    "Chaos Bloodline": "Trialmaster",
}

VISCERA = (
    "Warden's Arm",
    "Bonestalker's Ribcage",
    "Minotaur's Head",
    "General's Head",
    "Totemic Visage",
    "Crustacean's Claw",
    "Cutthroat's Head",
    "Scout's Bow",
    "Gelid Fangs",
    "Severed Stinger",
    "Adherent's Crown",
    "Voltaic Skull",
    "Lunar Bow",
    "Flesh-fused Lantern",
    "Heretical Tome",
    "Diseased Wing",
    "Sea Witch's Tentacle",
    "Carved Haunches",
    "Ancestor's Club",
    "Corrupted Carapace",
    "Eater of Worlds' Head",
    "Bandit Witch's Head",
    "Scholar's Leg",
    "Smouldering Leg",
    "Pocked Arm",
    "Pocked Leg",
)

TREE_NODES = (
    "Bitter Frost",
    "Roiling Tempest",
    "Voracious Flame",
    "Unhallowed Rite",
    "Deathmarked",
    "Infused Toxins",
    "Mystical Infusion",
    "Shadowed Blood",
    "Mistwalker",
    "Assassination Style",
    "Knife in the Back",
    "For the Jugular",
    "Instruments of Justice",
    "Ritual of Awakening",
    "Marshal of Divinity",
    "Noble Blood",
    "Bestowed Knighthood",
    "Oath of Fealty",
    "Loyal Bodyguard",
    "Legendary Arms",
    "Golden Glory",
    "Armour Display",
    "Jewellery Display",
    "Martial Weapon Display",
    "Caster Weapon Display",
    "Conjoined Spire",
    "Tide Caller",
    "The Unseen Hand",
    "Unlight Silhouette",
    "Corruption's Embrace",
)

TIMELESS_KEYSTONES = (
    "Reconstructed Essence",
    "Overwhelming Hate",
    "Weighted Exchange",
    "The Loyal Few",
    "Black Scythe Training",
    "Celestial Mathematics",
    "The Unbreaking Circle",
)

UNIQUES = ("Immutable Force", "Bloodnotch", "Putrid Seed", "Waxen Soul", "Heroic Tragedy", "Baleful Dominion")


def _guide(topic: str) -> str:
    return (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")


def _pob_src() -> Path:
    root = paths.find_pob_root()
    assert root is not None
    return root / "src"


def test_covens_guide_registered_and_cites_every_name():
    assert "covens" in {entry["topic"] for entry in knowledge.topics()}
    text = knowledge.read("covens")
    assert text is not None and text.startswith("# ")
    expected = [*BLOODLINES, *BLOODLINES.values(), *VISCERA, *TREE_NODES, *TIMELESS_KEYSTONES[:4]]
    missing = [name for name in expected if name not in text]
    assert not missing, f"covens.md does not cite: {missing}"
    for legacy in ("Warden of the Maji", "Warlock of the Mists", "Wildwood Primalist"):
        assert legacy in text
    assert "White sockets give no bonus" in text
    assert "silently ignored" in text


def test_repaired_guide_facts():
    endgame = _guide("endgame")
    assert "Baleful Dominion" in endgame and "Reconstructed Essence" in endgame
    assert "Waxen Soul" in endgame
    assert "Witch keystones" not in endgame
    assert "Sentinel of Radiance became permanent" not in endgame
    assert "guide('covens')" in endgame

    archetypes = _guide("archetypes")
    assert "changes every league" not in archetypes
    for display in ("Armour", "Jewellery", "Martial Weapon", "Caster Weapon"):
        assert display in archetypes
    assert "Shadowed Blood" in archetypes and "Knife in the Back" in archetypes
    assert "guide('covens')" in archetypes

    progression = _guide("progression")
    assert "Boneshatter requires level 28" in progression
    assert "White sockets give no bonus" in progression
    assert "Pact" in progression

    layering = _guide("layering")
    assert "Immutable Force" in layering
    assert "no longer exists" not in layering
    assert "nerfed from 40–60% in 3.28" in layering


@requires_pob
def test_bloodlines_and_nodes_exist_in_330_tree():
    tree = (_pob_src() / "TreeData" / "3_30" / "tree.lua").read_text(encoding="utf-8")
    for name, asc_id in BLOODLINES.items():
        assert f'["id"] = "{asc_id}",\n\t\t\t["name"] = "{name}"' in tree, (name, asc_id)
    missing = [name for name in TREE_NODES if f'["name"] = "{name}"' not in tree]
    assert not missing, f"Nodes missing from PoB 3.30 tree: {missing}"


@requires_pob
def test_viscera_and_timeless_keystones_exist_in_pob():
    viscera_lines = set((_pob_src() / "Data" / "Viscera.lua").read_text(encoding="utf-8").splitlines())
    missing = [name for name in VISCERA if name not in viscera_lines]
    assert not missing, f"Viscera missing from PoB: {missing}"
    legion = (_pob_src() / "Data" / "TimelessJewelData" / "LegionPassives.lua").read_text(encoding="utf-8")
    missing = [name for name in TIMELESS_KEYSTONES if f'["dn"] = "{name}"' not in legion]
    assert not missing, f"Timeless keystones missing from PoB: {missing}"


@requires_pob
def test_cited_uniques_exist_in_pob():
    lines: set[str] = set()
    for file in (_pob_src() / "Data" / "Uniques").glob("*.lua"):
        lines.update(line.strip() for line in file.read_text(encoding="utf-8").splitlines())
    missing = [name for name in UNIQUES if name not in lines]
    assert not missing, f"Uniques missing from PoB: {missing}"
