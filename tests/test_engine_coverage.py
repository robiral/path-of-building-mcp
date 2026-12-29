"""Every number PoB shows is explainable, across the main build archetypes."""

from __future__ import annotations

import json
import math

import pytest
from conftest import lua_exec

pytestmark = pytest.mark.engine

ARCHETYPES = {
    "spell": ("Witch", "Elementalist", ["Arc", "Lightning Penetration"], None, []),
    "melee": ("Marauder", "Juggernaut", ["Boneshatter", "Brutality"], "Rarity: Rare\nX\nVaal Axe\nAdds 20 to 40 Physical Damage", []),
    "bow": ("Ranger", "Deadeye", ["Lightning Arrow", "Mirage Archer"], "Rarity: Rare\nX\nThicket Bow\n50% increased Physical Damage", []),
    "ignite": ("Witch", "Elementalist", ["Fireball", "Burning Damage"], None, ["Shaper of Flames"]),
    "poison": ("Shadow", "Assassin", ["Viper Strike", "Deadly Ailments"], "Rarity: Rare\nX\nAmbusher\n+20% to Global Critical Strike Multiplier", []),
    "bleed": ("Duelist", "Gladiator", ["Lacerate", "Chance to Bleed"], "Rarity: Rare\nX\nVaal Axe\nAdds 20 to 40 Physical Damage", []),
    "dot": ("Witch", "Occultist", ["Essence Drain", "Efficacy"], None, []),
    "minion": ("Witch", "Necromancer", ["Summon Raging Spirit", "Minion Damage"], None, []),
    "totem": ("Templar", "Hierophant", ["Freezing Pulse", "Spell Totem"], None, []),
    "trap": ("Shadow", "Saboteur", ["Lightning Trap", "Trap and Mine Damage"], None, []),
    "mine": ("Shadow", "Saboteur", ["Pyroclast Mine", "Trap and Mine Damage"], None, []),
    "brand": ("Templar", "Inquisitor", ["Storm Brand", "Elemental Focus"], None, []),
    "ci": ("Witch", "Occultist", ["Bane", "Despair"], None, ["Chaos Inoculation"]),
}


def build(engine, name):
    class_name, ascendancy, gems, item, nodes = ARCHETYPES[name]
    engine.call("build_new", className=class_name, ascendancy=ascendancy, level=90)
    engine.call("skills_add_group", gems=gems, setMain=True)
    if item:
        engine.call("items_equip", text=item)
    if nodes:
        engine.call("tree_allocate", nodes=nodes)
    return engine.call("build_info")


@pytest.mark.parametrize("name", sorted(ARCHETYPES))
def test_every_sidebar_stat_is_explained(engine, name):
    info = build(engine, name)
    assert info["mainSkill"] == ARCHETYPES[name][2][0]
    explained = 0
    labels = [line.split(":")[0].strip() for line in info["sidebar"] if ": " in line]
    assert labels, name
    for label in labels:
        result = engine.call("calc_breakdown", stat=label)
        assert result["sections"] or result.get("note"), label
        explained += bool(result["sections"])
    assert explained >= len(labels) - 4


@pytest.mark.parametrize("name", sorted(ARCHETYPES))
def test_every_calcs_section_renders(engine, name):
    build(engine, name)
    sections = engine.call("calc_sections")["sections"]
    assert len(sections) >= 15
    for section in sections:
        detail = engine.call("calc_sections", section=section["id"], detail=True)
        assert detail["sections"][0]["id"] == section["id"]


@pytest.mark.parametrize("name", sorted(ARCHETYPES))
def test_every_calcs_cell_is_explained(engine, name):
    build(engine, name)
    checked = 0
    for section in engine.call("calc_sections")["sections"]:
        detail = engine.call("calc_sections", section=section["id"])["sections"][0]
        for subsection in detail["subsections"]:
            for row in subsection["rows"]:
                for column, value in enumerate(row.get("values") or [], start=1):
                    if isinstance(value, str) and value:
                        cell = engine.call("calc_sections", section=section["id"], row=row["label"], column=column)
                        assert cell["sections"], (section["id"], row["label"], column)
                        checked += 1
    assert checked > 60


def test_formula_cells_show_inputs_and_damage_types(engine):
    build(engine, "brand")
    cell = engine.call("calc_sections", row="Skill Hit Damage", column=1)
    assert cell["source"] == "cell formula"
    assert any(line.startswith("TotalMin = ") for line in cell["sections"][0]["lines"])
    assert any(section.get("label") == "Lightning damage" for section in cell["sections"][1:])


def test_dot_dps_composes_per_element_breakdowns(engine):
    build(engine, "dot")
    result = engine.call("calc_breakdown", stat="DoT DPS")
    lines = result["sections"][0]["lines"]
    assert any("(ChaosDot)" in line for line in lines) and lines[-1].startswith("=")
    assert len(result["sections"]) > 1


def test_minion_stats_resolve_to_minion(engine):
    build(engine, "minion")
    result = engine.call("calc_breakdown", stat="Average Damage")
    assert result["actor"] == "minion" and result["sections"]


def test_unreserved_mana_shows_reservation(engine):
    build(engine, "mine")
    result = engine.call("calc_breakdown", stat="ManaUnreserved")
    assert "reserved" in result["sections"][0]["lines"][0]
    assert result["sections"][1]["rows"][0][0] == "Pyroclast Mine"


def test_tree_coverage_is_exhaustive_and_consistent(engine):
    engine.call("build_new", className="Witch", level=90)
    result = engine.call("data_coverage", scope="tree", limit=100000)
    counts = result["counts"]
    assert set(counts) == {"passive", "ascendancy", "mastery"}
    assert counts["passive"]["lines"] > 3000
    assert counts["mastery"]["lines"] > 300
    assert len(result["findings"]) == sum(c["unsupported"] for c in counts.values())
    assert counts["passive"]["supportedPercent"] > 90
    for status in ("unrecognised", "partial"):
        sample = [f["line"] for f in result["findings"] if f["status"] == status][:40]
        assert len(sample) >= 10
        parsed = engine.call("calc_parse_mod", text=sample)["results"]
        assert [entry["line"] for entry in parsed] == sample
        assert all(not entry["supported"] for entry in parsed)
        if status == "partial":
            expected = [lua_exec(engine, f"return #(modLib.parseMod({json.dumps(line, ensure_ascii=False)}) or {{}})")
                        for line in sample]
            assert any(expected) and [len(entry["mods"]) for entry in parsed] == expected
            assert all(entry["unsupportedPart"] for entry in parsed)
        else:
            assert all(entry["mods"] == [] for entry in parsed)


def test_tree_coverage_names_known_gaps_only(engine):
    engine.call("build_new", className="Witch", level=90)
    gaps = engine.call("data_coverage", scope="tree", query="Inexorable")["findings"]
    assert [f["line"] for f in gaps] == ["25% chance to gain an Endurance Charge when you are Hit"]
    assert engine.call("data_coverage", scope="tree", query="Ancestral Bond")["findings"] == []
    node = engine.call("tree_node", node="Inexorable")
    assert node["notCalculatedByPoB"] == ["25% chance to gain an Endurance Charge when you are Hit"]
    assert "notCalculatedByPoB" not in engine.call("tree_node", node="Ancestral Bond")


def test_unique_coverage_flags_unparsed_lines(engine):
    engine.call("build_new", className="Witch", level=90)
    result = engine.call("data_coverage", scope="uniques", query="Headhunter")
    assert set(result["counts"]) == {"unique"}
    lines = {f["line"]: f["status"] for f in result["findings"] if f["name"] == "Headhunter"}
    assert lines["When you Kill a Rare monster, you gain its Modifiers for 60 seconds"] == "unrecognised"


def test_build_coverage_covers_allocated_nodes_and_items(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("tree_allocate", nodes=["Inexorable"])
    engine.call("items_equip_unique", name="Headhunter")
    result = engine.call("data_coverage", scope="build")
    names = {(f["kind"], f["name"]) for f in result["findings"]}
    assert ("passive", "Inexorable") in names
    assert ("item", "Headhunter (Belt)") in names
    assert not any("(20-30)" in f["line"] for f in result["findings"])
    assert result["counts"]["item"]["lines"] >= 5


def test_coverage_limits_and_rejects_bad_scope(engine):
    engine.call("build_new", className="Witch", level=90)
    result = engine.call("data_coverage", scope="all", limit=1)
    assert len(result["findings"]) == 1 and result["truncated"] is True
    with pytest.raises(Exception, match="scope must be"):
        engine.call("data_coverage", scope="everything")


def test_every_active_gem_calculates_and_every_sidebar_stat_is_explained(engine):
    engine.call("build_new", className="Scion", level=90)
    gems = [g["name"] for g in engine.call("skills_search_gems", support=False, limit=5000, brief=True)["gems"]]
    assert len(gems) > 500
    engine.call("skills_add_group", gems=[gems[0]], setMain=True)
    unexplained, unverified = [], []
    for gem in gems:
        engine.call("skills_update_group", index=1, gems=[gem])
        info = engine.call("build_info")
        assert info["mainSkill"], gem
        labels = [line.split(":")[0].strip() for line in info["sidebar"] if ": " in line]
        assert labels, gem
        checked = 0
        for label in labels:
            result = engine.call("calc_breakdown", stat=label)
            if not result["sections"]:
                unexplained.append((gem, label))
            elif type(result.get("value")) in (int, float) and math.isfinite(result["value"]):
                checked += 1
                if not result.get("check", {}).get("matches"):
                    unverified.append((gem, label, result["value"]))
        assert checked, gem
    assert unexplained == []
    assert unverified == []


def test_shared_labels_resolve_to_the_displayed_stat(engine):
    engine.call("build_new", className="Scion", level=90)
    engine.call("skills_add_group", gems=["Manabond"], setMain=True)
    result = engine.call("calc_breakdown", stat="Mana Cost")
    assert result["breakdownKey"] == "ManaPercentCost" and result["value"] > 0


def test_composed_values_show_their_parts(engine):
    engine.call("build_new", className="Scion", level=90)
    engine.call("skills_add_group", gems=["Devouring Totem"], setMain=True)
    lines = engine.call("calc_breakdown", stat="Mana Leech/On Hit Rate")["sections"][0]["lines"]
    assert "(ManaLeechRate)" in lines[0] and lines[-1].startswith("=")
    engine.call("skills_update_group", index=1, gems=["Corrupting Fever"])
    result = engine.call("calc_breakdown", stat="Corrupting Blood DPS")
    assert "TotalDotInstance" in result["sections"][0]["lines"][-1] and len(result["sections"]) > 1
    engine.call("skills_update_group", index=1, gems=["Frost Wall"])
    lines = engine.call("calc_breakdown", stat="Average Hit")["sections"][0]["lines"]
    assert any("(ColdHitAverage)" in line for line in lines)


def _unique_catalogue(engine):

    rows = lua_exec(
        engine,
        'local t = {} for _, unique in ipairs(POBMCP.util.uniques()) do local item = unique.item '
        'table.insert(t, unique.name:lower() .. "\\t" .. tostring(item.type) .. "\\t" .. '
        '((item.clusterJewel or item.base.subType == "Blightcore") and "large" or "")) end '
        'table.sort(t) return table.concat(t, "\\n")',
    )
    return [row.split("\t") for row in rows.decode().split("\n")]


def test_uniques_equip_and_calculate(engine):
    import os

    catalogue = _unique_catalogue(engine)
    assert len(catalogue) > 1000
    stride = 1 if os.environ.get("POB_MCP_FULL_SWEEP") == "1" else 15
    engine.call("build_new", className="Scion", level=100)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    small = engine.call("tree_search", query="Basic Jewel Socket", limit=1)["nodes"][0]["id"]
    large = engine.call("tree_search", query="Large Jewel Socket", limit=1)["nodes"][0]["id"]
    engine.call("tree_allocate", nodes=[small, large])
    failures = []
    for title, item_type, socket in catalogue[::stride]:
        slot = f"Jewel {large if socket else small}" if item_type == "Jewel" else None
        if item_type == "Shield":
            engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
        elif item_type == "Quiver":
            engine.call("items_equip", text="Rarity: Normal\nShort Bow", slot="Weapon 1")
        try:
            engine.call("items_equip_unique", name=title, slot=slot)
            assert engine.call("build_info")["sidebar"]
        except Exception as exc:  # noqa: BLE001 - collected for one assertion
            failures.append((title, str(exc)[:120]))
    assert failures == []


def test_slot_errors_explain_the_rule(engine):
    engine.call("build_new", className="Scion", level=90)
    small = engine.call("tree_search", query="Basic Jewel Socket", limit=1)["nodes"][0]["id"]
    engine.call("tree_allocate", nodes=[small])
    with pytest.raises(Exception, match="Large Jewel Socket"):
        engine.call("items_equip_unique", name="Putrid Seed", slot=f"Jewel {small}")
    engine.call("items_equip", text="Rarity: Normal\nGreat Mallet")
    with pytest.raises(Exception, match="one-handed Weapon 1"):
        engine.call("items_equip_unique", name="Ahn's Heritage")
    with pytest.raises(Exception, match="need a bow"):
        engine.call("items_equip_unique", name="Blackgleam")


def test_gem_coverage_lists_lines_pob_marks_unsupported(engine):
    engine.call("build_new", className="Scion", level=90)
    result = engine.call("data_coverage", scope="gems", query="Penance", limit=300)
    assert result["counts"]["gem"]["lines"] > 3000
    lines = [f["line"] for f in result["findings"] if f["name"] == "Penance"]
    assert lines == ["Supported Skills Sacrifice all but 20% of your maximum Life and Energy Shield on Use"]
    tooltip = engine.call("skills_gem_info", name="Penance")["tooltip"]
    assert any(line.endswith("(Not supported in PoB yet)") for line in tooltip)


def test_dot_cell_composes_per_element_damage(engine):
    build(engine, "ci")
    cell = engine.call("calc_sections", row="Damage over Time", column=1)
    assert cell["source"] != "cell formula"
    assert any("(ChaosDot)" in line for line in cell["sections"][0]["lines"])
