"""Build lifecycle through the real engine: creation, points, export/import, history, snapshots."""

from __future__ import annotations

import pytest

from pob_mcp import codes

pytestmark = pytest.mark.engine


def test_new_build_info(engine):
    info = engine.call("build_new", className="Templar", ascendancy="Inquisitor", level=75)
    assert info["className"] == "Templar"
    assert info["ascendancy"] == "Inquisitor"
    assert info["level"] == 75
    assert info["passivePoints"]["availableAtLevel"] == 74 + 23 + 1
    assert info["ascendancyPoints"]["availableAtLevel"] == 8
    assert any(line.startswith("Total Life") for line in info["sidebar"])


def test_unknown_class_is_a_clean_error(engine):
    with pytest.raises(Exception, match="(?i)class"):
        engine.call("build_new", className="Wizard")


def test_export_and_reload_roundtrip(witch):
    witch.call("tree_allocate", nodes=["Arcanist's Dominion"])
    before = witch.call("calc_stats", stats=["TotalDPS", "Life"])["values"]
    xml = witch.call("build_export")["xml"]
    code = codes.encode(xml)
    witch.call("build_new", className="Marauder", level=1)
    info = witch.call("build_load_xml", xml=codes.decode(code), name="roundtrip")
    assert info["className"] == "Witch"
    after = witch.call("calc_stats", stats=["TotalDPS", "Life"])["values"]
    assert after == before


def test_set_character_and_undo(witch):
    life_90 = witch.call("calc_stats", stats=["Life"])["values"]["Life"]
    changed = witch.call("build_set_character", level=50, bandit="Oak")
    assert any("Total Life" in c for c in changed["statChanges"])
    str_50 = witch.call("calc_stats", stats=["Str"])["values"]["Str"]
    life_50 = witch.call("calc_stats", stats=["Life"])["values"]["Life"]
    assert life_50 == 38 + 12 * 50 + str_50 // 2 + 40
    undone = witch.call("build_undo")
    assert undone["undone"] == "set character"
    assert witch.call("calc_stats", stats=["Life"])["values"]["Life"] == life_90


def test_snapshot_compare_restore(witch):
    witch.call("build_snapshot", name="base")
    witch.call("tree_allocate", nodes=["Arcanist's Dominion"])
    diff = witch.call("build_compare", name="base")
    assert any(c.startswith("Hit DPS") for c in diff["changes"])
    witch.call("build_restore", name="base")
    assert witch.call("tree_allocated")["counts"]["Notable"] == 0


def test_loadouts_and_notes(witch):
    loadouts = witch.call("build_loadouts")
    assert loadouts["passiveTrees"][0]["active"] is True
    assert witch.call("build_notes", text="Arc league starter")["notes"] == "Arc league starter"


def test_history_is_bounded(witch):
    for _ in range(45):
        witch.call("config_set", values={"usePowerCharges": True})
    assert len(witch.call("build_history")["undoStack"]) == 40
