"""local_scope must classify every Path of Building base: armour, weapon or global (jewellery, jewels, grafts, viscera)."""

from __future__ import annotations

import re
from collections import Counter

import pytest
from conftest import requires_pob

from pob_mcp import paths
from pob_mcp.prices_items import local_base, local_scope, parse_item_text

ARMOUR_TYPES = {"Body Armour", "Boots", "Gloves", "Helmet", "Shield"}
WEAPON_TYPES = {
    "One Handed Axe", "Two Handed Axe", "Bow", "Claw", "Dagger", "Fishing Rod", "One Handed Mace", "Two Handed Mace",
    "Sceptre", "Staff", "One Handed Sword", "Two Handed Sword", "Wand",
}
GLOBAL_TYPES = {"Amulet", "Belt", "Flask", "Graft", "Jewel", "Quiver", "Ring", "Tincture", "Viscera"}
_BASE = re.compile(r'^itemBases\["((?:[^"\\]|\\.)*)"\]\s*=\s*\{(.*?)^\}', re.M | re.S)
_TYPE = re.compile(r'^\s*type = "([^"]+)"', re.M)

MISSED_ARMOUR = [
    "Full Wyvernscale", "Golden Mantle", "Basemetal Treads", "Darksteel Treads", "Brimstone Treads", "Runic Sollerets",
    "Runic Sabatons", "Golden Caligae", "Runic Gages", "Golden Bracers", "Rusted Coif", "Runic Crest", "Golden Wreath",
    "Golden Flame",
]
MISSED_GLOBAL = ["Golden Hoop", "Golden Obi", "Mycelium Core", "Ursine Charm", "Lupine Charm", "Corvine Charm"]
MISSED_OTHER_GLOBAL = [
    "Battering Uulgraft", "Molten Xophgraft", "Storming Eshgraft", "Aegis Tulgraft", "Graft",
    "Lunar Bow", "Solar Shield", "Desert Sword", "Justicar's Helm", "Mariner's Tricorne", "Crustacean's Claw", "Viscera",
]
WEAPONS = [
    "Siege Axe", "Jewelled Foil", "Spine Bow", "Void Sceptre", "Imperial Claw", "Ambusher", "Fishing Rod", "Coronal Maul",
    "Eclipse Staff", "Vaal Greatsword", "Convoking Wand", "Kinetic Wand", "Karui Chopper", "Runic Hatchet",
    "Rusted Hatchet", "Tornado Wand",
]


def expected(base_type: str) -> str | None:
    if base_type in ARMOUR_TYPES:
        return "armour"
    if base_type in WEAPON_TYPES:
        return "weapon"
    assert base_type in GLOBAL_TYPES, f"unclassified PoB base type {base_type!r}"
    return None


@pytest.mark.parametrize("base", MISSED_ARMOUR)
def test_formerly_missed_armour_bases_are_armour(base):
    assert local_scope(base) == "armour"


@pytest.mark.parametrize("base", MISSED_GLOBAL + MISSED_OTHER_GLOBAL)
def test_formerly_missed_global_bases_are_not_local(base):
    assert local_scope(base) is None
    assert local_base(base) is False


@pytest.mark.parametrize("base", WEAPONS)
def test_weapon_bases_stay_weapon(base):
    assert local_scope(base) == "weapon"


def test_parse_item_text_treats_viscera_and_grafts_as_global():
    for base in ("Lunar Bow", "Aegis Tulgraft", "Golden Hoop"):
        parsed = parse_item_text(f"Rarity: Normal\n{base}")
        assert parsed["local"] is False and parsed["localScope"] is None
    parsed = parse_item_text("Rarity: Rare\nDread Stride\nRunic Sabatons")
    assert parsed["local"] is True and parsed["localScope"] == "armour"


@requires_pob
def test_every_pob_base_matches_its_category():
    root = paths.find_pob_root() / "src" / "Data" / "Bases"
    seen, mismatches = Counter(), []
    for path in sorted(root.glob("*.lua")):
        for match in _BASE.finditer(path.read_text(encoding="utf-8")):
            name, body = match.group(1), match.group(2)
            base_type = _TYPE.search(body).group(1)
            seen[base_type] += 1
            want = expected(base_type)
            if local_scope(name) != want:
                mismatches.append((path.name, base_type, name, local_scope(name), want))
    assert mismatches == []
    assert set(seen) >= ARMOUR_TYPES | WEAPON_TYPES
    assert sum(seen.values()) > 1000
