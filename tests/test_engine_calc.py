"""Calculation tools checked against the game's formulas, not just for shape."""

from __future__ import annotations

import pytest

from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine


def stats(engine, *names):
    return engine.call("calc_stats", stats=list(names))["values"]


def test_life_matches_game_formula(witch):
    values = stats(witch, "Life", "Str")
    assert values["Life"] == 38 + 12 * 90 + values["Str"] // 2


def test_hit_dps_is_average_hit_times_speed(witch):
    values = stats(witch, "TotalDPS", "AverageHit", "Speed")
    assert values["TotalDPS"] == pytest.approx(values["AverageHit"] * values["Speed"], rel=1e-4)


def test_power_charges_scale_crit_chance(witch):
    base = stats(witch, "CritChance")["CritChance"]
    witch.call("config_set", values={"usePowerCharges": True})
    assert stats(witch, "CritChance")["CritChance"] == pytest.approx(base * 2.5, rel=1e-3)


def test_enemy_resistance_scales_damage(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    engine.call("config_set", values={"enemyLightningResist": 0})
    unresisted = stats(engine, "TotalDPS")["TotalDPS"]
    engine.call("config_set", values={"enemyLightningResist": 40})
    assert stats(engine, "TotalDPS")["TotalDPS"] == pytest.approx(unresisted * 0.6, rel=1e-3)


def test_breakdown_shows_life_sources(witch):
    result = witch.call("calc_breakdown", stat="Life")
    assert result["value"] == stats(witch, "Life")["Life"]
    rows = result["sections"][0]["rows"]
    assert any("per Level" in cell for row in rows for cell in row)


def test_breakdown_shows_dps_formula(witch):
    lines = witch.call("calc_breakdown", stat="TotalDPS")["sections"][0]["lines"]
    assert any("average hit" in line for line in lines) and any("cast rate" in line for line in lines)


def test_unknown_breakdown_explains(witch):
    result = witch.call("calc_breakdown", stat="Lyfe")
    assert result["sections"] == [] and "note" in result


def test_mod_sources_totals(witch):
    witch.call("config_custom_mods", text="+40 to maximum Life\n10% increased maximum Life")
    totals = witch.call("calc_mod_sources", modName=["Life"])["totals"]["Life"]
    assert totals["increased"] == 10
    assert stats(witch, "Life")["Life"] == pytest.approx(round(totals["base"] * 1.1), abs=1)


def test_parse_mod_reports_flags_and_unsupported(engine):
    results = engine.call("calc_parse_mod", text="12% increased Spell Damage\nGain a pet dragon")["results"]
    spell = results[0]["mods"][0]
    assert (spell["name"], spell["type"], spell["value"], spell["flags"]) == ("Damage", "INC", 12, ["Spell"])
    assert results[1]["supported"] is False and results[1]["unsupportedPart"] == "a pet dragon"


def test_what_if_restores_build(witch):
    before = stats(witch, "CritChance", "TotalDPS")
    history = witch.call("build_history")["undoStack"]
    result = witch.call("calc_what_if", operations=[{"method": "config_set", "args": {"values": {"usePowerCharges": True}}}])
    assert result["kept"] is False and any("Crit Chance" in c for c in result["statChanges"])
    assert stats(witch, "CritChance", "TotalDPS") == before
    assert witch.call("build_history")["undoStack"] == history


def test_what_if_keep_applies(witch):
    witch.call("calc_what_if", operations=[{"method": "config_set", "args": {"values": {"usePowerCharges": True}}}], keep=True)
    entry = witch.call("config_search", query="usePowerCharges", onlySet=True)["options"]
    assert entry and entry[0]["value"] is True


def test_what_if_rejects_unlisted_method(witch):
    with pytest.raises(PobError):
        witch.call("calc_what_if", operations=[{"method": "build_new", "args": {"className": "Witch"}}])


def test_what_if_failure_restores_build(witch):
    before = stats(witch, "TotalDPS")
    with pytest.raises(PobError):
        witch.call(
            "calc_what_if",
            operations=[
                {"method": "config_set", "args": {"values": {"usePowerCharges": True}}},
                {"method": "config_set", "args": {"values": {"enemyIsBoss": "Dragon"}}},
            ],
        )
    assert stats(witch, "TotalDPS") == before


def test_rank_passives_add(witch):
    result = witch.call("calc_rank_passives", stat="Life", limit=5)
    assert result["evaluated"] > 50 and result["results"]
    per_point = [r["perPoint"] for r in result["results"]]
    assert per_point == sorted(per_point, reverse=True)
    for entry in result["results"]:
        assert entry["perPoint"] == pytest.approx(entry["pathGain"] / entry["pointsNeeded"], rel=1e-3)


def test_rank_passives_remove(witch):
    witch.call("tree_allocate", nodes=["Arcanist's Dominion"])
    result = witch.call("calc_rank_passives", stat="TotalDPS", mode="remove", limit=50)
    assert result["mode"] == "remove" and result["results"]
    assert all("pointsRefunded" in r for r in result["results"])


def test_compare_items_ring(witch):
    result = witch.call(
        "calc_compare_items",
        candidates=[{"text": "Rarity: Rare\nTest Loop\nIron Ring\n+60 to maximum Life"}, {"unique": "Kaom's Sign"}],
        slot="Ring 1",
        stat="Life",
    )
    by_index = {r["index"]: r for r in result["results"]}
    assert by_index[1]["statDelta"] == 60
    assert stats(witch, "Life")["Life"] == 38 + 12 * 90 + stats(witch, "Str")["Str"] // 2


def test_combined_dps_composition(witch):
    witch.call("tree_allocate", nodes=["Shaper of Flames"])
    result = witch.call("calc_breakdown", stat="CombinedDPS")
    lines = result["sections"][0]["lines"]
    values = stats(witch, "TotalDPS", "IgniteDPS", "CombinedDPS")
    assert any("(IgniteDPS)" in line for line in lines)
    assert values["CombinedDPS"] == pytest.approx(values["TotalDPS"] + values["IgniteDPS"], rel=1e-4)
    assert result["value"] == pytest.approx(values["CombinedDPS"])


def test_full_dps_lists_included_skills(witch):
    witch.call("skills_update_group", index=1, includeInFullDPS=True)
    witch.call("skills_add_group", gems=["Fireball"], includeInFullDPS=True)
    lines = witch.call("calc_breakdown", stat="FullDPS")["sections"][0]["lines"]
    assert any(line.startswith("+ Arc") for line in lines) and any(line.startswith("+ Fireball") for line in lines)


def test_calcs_tab_lists_relevant_sections(witch):
    ids = {s["id"] for s in witch.call("calc_sections")["sections"]}
    assert {"HitDamage", "Speed", "Crit", "Life", "Resist", "DamageTaken"} <= ids
    assert "Warcries" not in ids


def test_calcs_tab_values_match_output(witch):
    result = witch.call("calc_sections", section="HitDamage", detail=True)
    rows = {r["label"]: r for r in result["sections"][0]["subsections"][0]["rows"]}
    columns = result["sections"][0]["subsections"][0]["columns"]
    lightning = columns.index("Lightning")
    assert rows["Total Increased"]["values"][lightning] == "20%"
    assert "LightningDamage" in rows["Total Increased"]["explain"][str(lightning + 1)]["modNames"]


def test_calcs_tab_cell_breakdown_lists_sources(witch):
    cell = witch.call("calc_sections", section="HitDamage", row="Total Increased", column="Lightning")
    sources = {row[-1] for section in cell["sections"] for row in section.get("rows", [])}
    assert cell["value"] == "20%" and {"Lightning Penetration", "Added Lightning Damage"} <= sources


def test_calcs_tab_follows_the_main_skill_and_minion_skill(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    engine.call("skills_add_group", gems=["Raise Zombie"])
    engine.call("skills_add_group", gems=["Fireball"])
    for group in (3, 1):
        engine.call("skills_set_main", group=group)
        cell = engine.call("calc_sections", section="HitDamage", row="Skill Average Hit", column=1)
        assert float(cell["value"].replace(",", "")) == pytest.approx(stats(engine, "AverageHit")["AverageHit"], rel=1e-3)
    for minion_skill in (2, 1, "Slam"):
        engine.call("skills_set_main", group=2, minionSkill=minion_skill)
        cell = engine.call("calc_sections", actor="minion", section="HitDamage", row="MH Average Hit", column=1)
        minion = engine.call("calc_stats", actor="minion", stats=["MainHand.AverageHit"])["values"]["MainHand.AverageHit"]
        assert float(cell["value"].replace(",", "")) == pytest.approx(minion, rel=1e-3)
    with pytest.raises(PobError, match="has no minion"):
        engine.call("skills_set_main", group=3, minionSkill="Slam")


def test_calcs_tab_unknown_section(witch):
    with pytest.raises(PobError, match="calc_sections"):
        witch.call("calc_sections", section="NoSuchSection")
