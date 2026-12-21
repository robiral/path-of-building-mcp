"""PoB 2.69.1 / 3.30 engine guards and tools: hidden slots, quest choice labels, gem slots, ascendancy name lookups,
rank_mods calculation modes, imbued supports, minion item sets, weapon swap, viscera, tattoos and party buffs."""

from __future__ import annotations

import pytest

from conftest import lua_exec
from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine

RING = "Rarity: Rare\nX\nTwo-Stone Ring\n+10 to maximum Life"
STRENGTH_NODE = "31875"


def ring_slot(engine) -> str:
    return engine.call("items_equip", text=RING)["slot"]


def test_hidden_slots_are_refused_and_unlisted(engine):
    engine.call("build_new", className="Witch", level=90)
    slots = engine.call("items_slots")["slots"]
    assert "Ring 3" not in slots and "Graft 1" not in slots and {"Head", "Body", "Arm", "Leg"} <= set(slots)
    with pytest.raises(PobError, match="Ring 3 needs a modifier"):
        engine.call("items_equip", text=RING, slot="Ring 3")
    with pytest.raises(PobError, match="Graft slots exist only on the 3.27 passive tree"):
        engine.call("items_equip", text=RING, slot="Graft 1")
    with pytest.raises(PobError, match="fewer Abyssal sockets"):
        engine.call("items_equip", text="Rarity: Rare\nX\nSearching Eye Jewel\n+10 to maximum Life", slot="Belt Abyssal Socket 1")
    assert [ring_slot(engine) for _ in range(3)] == ["Ring 1", "Ring 2", "Ring 1"]
    swap = engine.call("items_equip", text="Rarity: Rare\nX\nCorroded Blade\n+10 to Strength", slot="Weapon 1 Swap")
    assert swap["slot"] == "Weapon 1 Swap"
    listed = {entry["slot"] for entry in engine.call("items_list", includeEmpty=True)["equipped"]}
    assert "Ring 3" not in listed and "Graft 2" not in listed


def test_bandit_and_pantheon_accept_labels(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("build_set_character", bandit="alira", pantheonMajorGod="Soul of Lunaris", pantheonMinorGod="None")
    info = engine.call("build_info")
    assert (info["bandit"], info["pantheonMajorGod"], info["pantheonMinorGod"]) == ("Alira", "Lunaris", "None")
    engine.call("build_set_character", pantheonMajorGod="Brine King", pantheonMinorGod="soul of shakari")
    info = engine.call("build_info")
    assert (info["pantheonMajorGod"], info["pantheonMinorGod"]) == ("TheBrineKing", "Shakari")
    engine.call("build_set_character", pantheonMajorGod="lunaris", bandit="None")
    assert engine.call("build_info")["pantheonMajorGod"] == "Lunaris"
    with pytest.raises(PobError, match="'bandit' must be one of: None, Oak, Kraityn, Alira"):
        engine.call("build_set_character", bandit="nobody")


def test_gems_refuse_jewel_socket_slots(witch):
    with pytest.raises(PobError, match="'Jewel 26725' is a jewel socket"):
        witch.call("skills_add_group", gems=["Fireball"], slot="Jewel 26725")
    with pytest.raises(PobError, match="is a jewel socket"):
        witch.call("skills_update_group", index=1, slot="Jewel 26725")
    assert witch.call("skills_update_group", index=1, slot="helmet")["index"] == 1
    assert witch.call("skills_list")["groups"][0]["slot"] == "Helmet"


def test_ascendancy_names_resolve_to_the_builds_own_node(engine):
    engine.call("build_new", className="Scion", ascendancy="Ascendant", level=90)
    assert engine.call("tree_node", node="Warden")["id"] == 8656
    engine.call("build_new", className="Ranger", ascendancy="Warden", level=90)
    assert engine.call("tree_node", node="Warden")["id"] == 58427
    engine.call("build_new", className="Witch", ascendancy="Elementalist", level=90)
    with pytest.raises(PobError, match=r"several ascendancies: 58427 \(Warden\), 8656 \(Ascendant\)"):
        engine.call("tree_node", node="Warden")


def test_rank_mods_uses_full_dps_and_toggles_inactive_flasks(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Rare\nX\nVaal Axe\nItem Level: 84\n+20 to Strength", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Heavy Strike"], setMain=True, includeInFullDPS=True)
    engine.call("skills_add_group", gems=["Cleave"], includeInFullDPS=True)
    values = engine.call("calc_stats", stats=["FullDPS", "CombinedDPS"])["values"]
    lua_exec(engine, "POBMCP.util.build().viewMode = 'ITEMS'")
    try:
        ranked = engine.call("items_rank_mods", slot="Weapon 1", stat="FullDPS", limit=1)
    finally:
        lua_exec(engine, "POBMCP.util.build().viewMode = 'TREE'")
    assert values["FullDPS"] > values["CombinedDPS"] * 1.2
    assert ranked["baseValue"] == pytest.approx(values["FullDPS"], rel=1e-3)
    engine.call("items_equip", text="Rarity: Magic\nQuicksilver Flask\nItem Level: 84", slot="Flask 1")
    engine.call("items_set_active", slot="Flask 1", active=False)
    flask = engine.call("items_rank_mods", slot="Flask 1", stat="EffectiveMovementSpeedMod", limit=3)
    assert flask["results"][0]["gain"] > 0 and "Movement Speed during Effect" in flask["results"][0]["mod"]


def test_gem_search_kinds_and_imbued_only_gems(engine):
    engine.call("build_new", className="Witch", level=90)
    imbued = engine.call("skills_search_gems", kind="imbued_only", limit=50)["gems"]
    assert imbued and all(gem["imbuedOnly"] and gem["support"] for gem in imbued)
    names = {gem["name"] for gem in imbued}
    assert "Constriction" in names
    imbuable = engine.call("skills_search_gems", kind="imbuable", query="fire", limit=50)["gems"]
    assert imbuable and not any(gem.get("imbuedOnly") for gem in imbuable) and all(gem["support"] for gem in imbuable)
    with pytest.raises(PobError, match="only obtainable as an imbued support; pass imbued_support"):
        engine.call("skills_add_group", gems=["Arc", "Constriction"])
    with pytest.raises(PobError, match="kind"):
        engine.call("skills_search_gems", kind="shiny")


def test_imbued_support_rules(engine):
    engine.call("build_new", className="Witch", level=90)
    with pytest.raises(PobError, match="slot"):
        engine.call("skills_add_group", gems=["Arc"], imbuedSupport="Added Lightning Damage")
    engine.call("skills_add_group", gems=["Arc"], slot="Body Armour", imbuedSupport="Added Lightning Damage", setMain=True)
    group = engine.call("skills_list")["groups"][0]
    assert group["imbuedSupport"] == "Added Lightning Damage"
    assert "Added Lightning Damage" in group["activeSkills"][0]["supportedBy"]
    with pytest.raises(PobError, match="already carries imbued support 'Added Lightning Damage'"):
        engine.call("skills_add_group", gems=["Fireball"], slot="Body Armour", imbuedSupport="Added Fire Damage")
    moved = engine.call("skills_update_group", index=1, slot="Helmet")
    assert moved["index"] == 1 and engine.call("skills_list")["groups"][0]["slot"] == "Helmet"
    other = engine.call("skills_add_group", gems=["Fireball"], slot="Body Armour", imbuedSupport="Added Fire Damage")
    assert other["index"] == 2
    warned = engine.call("skills_add_group", gems=["Heavy Strike"], slot="Gloves", imbuedSupport="Spell Echo")
    assert any("Spell Echo" in warning for warning in warned["warnings"])
    engine.call("skills_update_group", index=1, imbuedSupport="")
    assert "imbuedSupport" not in engine.call("skills_list")["groups"][0]
    engine.call("skills_remove_group", index=2)
    by_slot = lua_exec(engine, "local n = 0 for _ in pairs(POBMCP.util.build().skillsTab.imbuedSupportBySlot or {}) do n = n + 1 end return n")
    assert by_slot == 1


def add_second_tree(engine):
    lua_exec(engine, "local b = POBMCP.util.build() local s = new('PassiveSpec'):PassiveSpec(b, latestTreeVersion) "
                     "s.title = 'Second' table.insert(b.treeTab.specList, s)")


def test_minion_item_sets_keep_loadouts(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Animate Guardian"], setMain=True)
    add_second_tree(engine)
    with pytest.raises(PobError, match="Pass split_loadouts=true"):
        engine.call("items_minion_set", action="create", name="Guardian", group=1)
    created = engine.call("items_minion_set", action="create", name="Guardian", unique="Kaom's Heart", group=1, splitLoadouts=True)
    assert created["assigned"] == ["Animate Guardian"] and created["equippedSlot"] == "Body Armour"
    assert created["loadouts"] == {"renamed": "Default", "copies": [{"id": 2, "title": "Second"}]}
    loadouts = engine.call("build_loadout_list")["loadouts"]
    assert [(entry["name"], entry["itemSetId"]) for entry in loadouts] == [("Default", 1), ("Second", 2)]
    read = engine.call("build_item_set_read", nameOrId="Guardian")
    assert read["itemSet"] == {"id": 3, "title": "Guardian"} and read["items"][0]["name"] == "Kaom's Heart, Glorious Plate"
    boots = "Rarity: Rare\nX\nTitan Greaves\n+50 to maximum Life"
    equipped = engine.call("items_minion_set", action="equip", name="Guardian", itemText=boots)
    assert equipped["equippedSlot"] == "Boots" and any("Minion" in line for line in equipped["statChanges"])
    assert "Boots" not in {entry["slot"] for entry in engine.call("items_list")["equipped"]}
    assert engine.call("items_minion_set", action="unequip", name="Guardian", slot="Boots")["unequipped"] == "Boots"
    engine.call("skills_update_group", index=1, gems=["Animate Guardian", "Minion Life"])
    gem = engine.call("skills_list")["groups"][0]["gems"][0]
    assert gem["minionItemSet"] == {"assigned": True, "id": 3, "title": "Guardian"}
    engine.call("skills_set_main", group=1, minionItemSet="Default")
    assert engine.call("skills_list")["groups"][0]["gems"][0]["minionItemSet"]["title"] == "Default"
    engine.call("skills_add_group", gems=["Arc"])
    with pytest.raises(PobError, match="'Arc' does not equip its minion from an item set"):
        engine.call("skills_set_main", group=2, minionItemSet="Guardian")


def test_single_tree_minion_set_renames_the_player_set(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Animate Guardian"])
    created = engine.call("items_minion_set", action="create", name="Guardian", group=1)
    assert created["loadouts"] == {"renamed": "Default"}
    sets = engine.call("items_minion_set", action="list")["itemSets"]
    assert [(entry["title"], entry.get("minionGems")) for entry in sets] == [("Default", None), ("Guardian", ["#1 Animate Guardian"])]
    loadouts = engine.call("build_loadout_list")["loadouts"]
    assert [(entry["name"], entry["itemSetId"], entry["specId"]) for entry in loadouts] == [("Default", 1, 1)]
    with pytest.raises(PobError, match="No skill group #4"):
        engine.call("items_minion_set", action="assign", name="Guardian", group=4)


def test_weapon_swap(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Rare\nX\nVaal Axe\n+20 to Strength", slot="Weapon 1")
    engine.call("items_equip", text="Rarity: Rare\nX\nCorroded Blade\n+10 to Strength", slot="Weapon 1 Swap")
    swapped = engine.call("items_weapon_swap", set=2)
    assert swapped["weaponSet"] == 2 and swapped["changed"]
    assert any(line.startswith("Strength") for line in swapped["statChanges"])
    assert engine.call("items_weapon_swap", set=2)["changed"] is False
    assert engine.call("items_weapon_swap", set=1)["weaponSet"] == 1
    with pytest.raises(PobError, match="1 or 2"):
        engine.call("items_weapon_swap", set=3)


def test_viscera_search_and_equip(engine):
    engine.call("build_new", className="Witch", level=90)
    found = engine.call("viscera_search", query="ignite", slot="Leg")["viscera"]
    assert found and all(entry["slot"] == "Leg" for entry in found)
    greater = engine.call("viscera_search", tier="greater", limit=200)["viscera"]
    assert greater and all(entry["tier"] == "greater" for entry in greater)
    equipped = engine.call("viscera_equip", name="Scorched Arm", roll=1)
    assert equipped["slot"] == "Arm" and equipped["equipped"]["implicits"] == ["30% chance to Ignite"]
    with pytest.raises(PobError, match="not found; use search_viscera"):
        engine.call("viscera_equip", name="Not A Real Organ")


def test_tattoos_and_runegrafts(engine):
    engine.call("build_new", className="Marauder", ascendancy="Juggernaut", level=90)
    engine.call("tree_allocate", nodes=[STRENGTH_NODE])
    fitting = engine.call("tree_search_tattoos", node=STRENGTH_NODE, limit=200)["tattoos"]
    assert fitting and all(entry["kind"] == "tattoo" for entry in fitting)
    runegrafts = engine.call("tree_search_tattoos", kind="runegraft", limit=200)["tattoos"]
    assert runegrafts and all(entry["target"] == "Mastery" for entry in runegrafts)
    tattooed = engine.call("tree_set_tattoo", node=STRENGTH_NODE, tattoo="Tattoo of the Kitava Rebel")
    assert tattooed["tattooCount"] == 1 and tattooed["overrides"][0]["original"] == "Strength"
    node = engine.call("tree_node", node=STRENGTH_NODE)
    assert node["tattoo"]["name"] == "Tattoo of the Kitava Rebel" and node["stats"] == ["10% chance to Avoid Bleeding"]
    shared = lua_exec(engine, "local t = POBMCP.util.build().spec.tree.tattoo.nodes['Tattoo of the Kitava Rebel'] return tostring(t.id)")
    assert shared != STRENGTH_NODE.encode()
    allocated = engine.call("tree_allocated")
    assert allocated["tattooCount"] == 1 and allocated["overrides"][0]["tattoo"] == "Tattoo of the Kitava Rebel"
    with pytest.raises(PobError, match="does not fit"):
        engine.call("tree_set_tattoo", node=STRENGTH_NODE, tattoo="Runegraft of Bellows")
    removed = engine.call("tree_set_tattoo", node=STRENGTH_NODE, tattoo="")
    assert removed["removed"] == "Tattoo of the Kitava Rebel" and removed["tattooCount"] == 0
    assert engine.call("tree_node", node=STRENGTH_NODE)["name"] == "Strength"


def test_runegrafted_mastery_refuses_set_mastery(engine):
    engine.call("build_new", className="Marauder", level=90)
    mastery = engine.call("tree_search", query="Life Mastery", type="mastery", limit=1)["nodes"][0]
    engine.call("tree_set_mastery", node=str(mastery["id"]), effect="1")
    graft = engine.call("tree_search_tattoos", node=str(mastery["id"]), kind="runegraft", limit=1)["tattoos"][0]
    engine.call("tree_set_tattoo", node=str(mastery["id"]), tattoo=graft["name"])
    with pytest.raises(PobError, match="is runegrafted; remove with set_tattoo"):
        engine.call("tree_set_mastery", node=str(mastery["id"]), effect="1")


def test_party_buffs_round_trip(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Haste"])
    exported = engine.call("build_export", exportPartyBuffs=True)
    assert exported["partyBuffsExported"] and "<Party" in exported["xml"]
    engine.call("build_new", className="Marauder", level=90)
    assert not engine.call("party_buffs")["buffs"]
    imported = engine.call("party_buffs", xml=exported["xml"])
    assert "Haste" in "\n".join(imported["buffs"].get("Aura", []))
    with pytest.raises(PobError, match="needs one destination"):
        engine.call("party_buffs", text="Haste\n20")
    engine.call("party_buffs", text="Enfeeble\n20", destination="curse", append=True)
    assert engine.call("party_buffs")["buffs"]["Curse"][-2:] == ["Enfeeble", "20"]
    cleared = engine.call("party_buffs", clear=True)
    assert not cleared["buffs"]
    with pytest.raises(PobError, match="destination must be"):
        engine.call("party_buffs", text="x", destination="moon")


def test_notes_append(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("build_notes", text="first")
    assert engine.call("build_notes", text="second", append=True)["notes"] == "first\nsecond"
    assert engine.call("build_notes", text="only")["notes"] == "only"


def test_new_mutations_are_what_if_methods(engine):
    methods = set(engine.call("calc_what_if_methods")["methods"])
    assert {"skills_add_spectre", "items_minion_set", "viscera_equip", "tree_set_tattoo", "items_modify",
            "items_weapon_swap", "party_buffs"} <= methods
    engine.call("build_new", className="Marauder", level=90)
    engine.call("tree_allocate", nodes=[STRENGTH_NODE])
    result = engine.call("calc_what_if", operations=[{"method": "tree_set_tattoo",
                                                      "args": {"node": STRENGTH_NODE, "tattoo": "Tattoo of the Kitava Rebel"}}])
    assert result["kept"] is False and result["operations"][0]["result"]["tattooCount"] == 1
    assert engine.call("tree_allocated")["tattooCount"] == 0
