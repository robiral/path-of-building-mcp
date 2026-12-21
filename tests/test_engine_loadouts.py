"""PoB Loadouts through the real engine: create, copy, switch, rename, delete, undo and export round trips."""

from __future__ import annotations

import pytest

from conftest import lua_exec

pytestmark = pytest.mark.engine

NOTABLE = "Arcanist's Dominion"


def _names(engine) -> list[str]:
    return [entry["name"] for entry in engine.call("build_loadout_list")["loadouts"]]


def _active(engine) -> str:
    return next(entry["name"] for entry in engine.call("build_loadout_list")["loadouts"] if entry["active"])


def _gems(engine) -> list[list[str]]:
    return [[gem["name"] for gem in group["gems"]] for group in engine.call("skills_list")["groups"]]


def _tree(engine) -> tuple[int, list[str]]:
    allocated = engine.call("tree_allocated")
    return allocated["passivePointsUsed"], [node["name"] for node in allocated["Notable"]]


@pytest.fixture()
def staged(witch):
    """The witch with one notable allocated and an 'Act 1' loadout copied from the default one."""
    witch.call("tree_allocate", nodes=[NOTABLE])
    witch.call("build_loadout_new", name="Act 1")
    return witch


def test_list_has_the_default_loadout(witch):
    listing = witch.call("build_loadout_list")
    assert [(entry["name"], entry["active"]) for entry in listing["loadouts"]] == [("Default", True)]
    assert listing["sets"]["passiveTrees"][0]["active"] is True
    assert "shared by all loadouts" in listing["note"]


def test_create_copies_the_active_loadout(witch):
    witch.call("tree_allocate", nodes=[NOTABLE])
    source = (_tree(witch), _gems(witch))
    created = witch.call("build_loadout_new", name="Act 1")
    assert created["copiedFrom"] == "Default"
    assert _active(witch) == "Act 1"
    assert (_tree(witch), _gems(witch)) == source
    assert source[1] and source[0][0] > 0


def test_loadouts_keep_their_own_tree_and_skills(staged):
    staged.call("tree_deallocate", nodes=[NOTABLE])
    staged.call("skills_add_group", gems=["Frostbolt"])
    act1 = (_tree(staged), _gems(staged))
    staged.call("build_loadout_switch", name="Default")
    assert _active(staged) == "Default"
    assert NOTABLE in _tree(staged)[1]
    assert ["Frostbolt"] not in _gems(staged)
    staged.call("build_loadout_switch", name="act 1")
    assert (_tree(staged), _gems(staged)) == act1


def test_blank_loadout_is_empty(staged):
    staged.call("build_loadout_new", name="Fresh", blank=True)
    assert _active(staged) == "Fresh"
    assert _gems(staged) == []
    assert _tree(staged)[0] == 0


def test_copy_from_named_source(staged):
    staged.call("tree_deallocate", nodes=[NOTABLE])
    staged.call("build_loadout_new", name="Act 2", copyFrom="Default")
    assert NOTABLE in _tree(staged)[1]
    assert _names(staged) == ["Default", "Act 1", "Act 2"]


def test_loadouts_survive_export_and_load(staged):
    staged.call("tree_deallocate", nodes=[NOTABLE])
    xml = staged.call("build_export")["xml"]
    staged.call("build_new", className="Marauder", level=1)
    staged.call("build_load_xml", xml=xml, name="loadouts")
    assert _names(staged) == ["Default", "Act 1"]
    assert _active(staged) == "Act 1"
    assert NOTABLE not in _tree(staged)[1]
    staged.call("build_loadout_switch", name="Default")
    assert NOTABLE in _tree(staged)[1]


def test_rename(staged):
    renamed = staged.call("build_loadout_rename", name="Act 1", newName="Act 1-3 (1-33)")
    assert renamed["to"] == "Act 1-3 (1-33)"
    assert _names(staged) == ["Default", "Act 1-3 (1-33)"]
    assert _active(staged) == "Act 1-3 (1-33)"


def test_delete_active_first_loadout_activates_the_next(staged):
    staged.call("tree_deallocate", nodes=[NOTABLE])
    act1_tree = staged.call("tree_allocated")
    act1_info = staged.call("build_info")
    staged.call("build_loadout_switch", name="Default")
    deleted = staged.call("build_loadout_delete", name="Default")
    assert deleted["active"] == "Act 1"
    assert _names(staged) == ["Act 1"]
    assert _active(staged) == "Act 1"
    assert staged.call("tree_allocated") == act1_tree
    info = staged.call("build_info")
    assert info["passivePoints"] == act1_info["passivePoints"]
    assert info["sidebar"] == act1_info["sidebar"]


def test_delete_inactive_keeps_the_active_one(staged):
    staged.call("build_loadout_new", name="Act 2")
    staged.call("build_loadout_switch", name="Act 1")
    staged.call("build_loadout_delete", name="Act 2")
    assert _names(staged) == ["Default", "Act 1"]
    assert _active(staged) == "Act 1"


def test_undo_restores_a_deleted_loadout(staged):
    staged.call("build_loadout_delete", name="Act 1")
    assert _names(staged) == ["Default"]
    assert staged.call("build_undo")["undone"] == "delete loadout Act 1"
    assert _names(staged) == ["Default", "Act 1"]


def test_errors(staged):
    with pytest.raises(Exception, match="already"):
        staged.call("build_loadout_new", name="act 1")
    with pytest.raises(Exception, match="No loadout named 'Nope'"):
        staged.call("build_loadout_new", name="Act 2", copyFrom="Nope")
    with pytest.raises(Exception, match="braces"):
        staged.call("build_loadout_new", name="Act {2}")
    with pytest.raises(Exception, match="empty"):
        staged.call("build_loadout_new", name="  ")
    with pytest.raises(Exception, match="60"):
        staged.call("build_loadout_new", name="x" * 61)
    with pytest.raises(Exception, match="No loadout named"):
        staged.call("build_loadout_switch", name="Nope")
    staged.call("build_loadout_delete", name="Act 1")
    with pytest.raises(Exception, match="only loadout"):
        staged.call("build_loadout_delete", name="Default")
    assert _names(staged) == ["Default"]


def test_linked_loadout_names(staged):
    with pytest.raises(Exception, match="braces"):
        staged.call("build_loadout_rename", name="Act 1", newName="Act 1 {1}")
    lua_exec(staged, 'POBMCP.util.build():RenameLoadout("Act 1", "Act 1 {1}")')
    assert _names(staged) == ["Default", "Act 1 {1}"]
    staged.call("build_loadout_switch", name="Default")
    staged.call("build_loadout_switch", name="Act 1 {1}")
    assert _active(staged) == "Act 1 {1}"
    staged.call("build_loadout_rename", name="Act 1 {1}", newName="Stage one")
    assert _names(staged) == ["Default", "Stage one {1}"]
    staged.call("build_loadout_rename", name="Stage one {1}", newName="Stage 1 {1}")
    assert _names(staged) == ["Default", "Stage 1 {1}"]
    staged.call("build_loadout_delete", name="Stage 1 {1}")
    assert _names(staged) == ["Default"]
    assert _active(staged) == "Default"
    assert NOTABLE in _tree(staged)[1]
