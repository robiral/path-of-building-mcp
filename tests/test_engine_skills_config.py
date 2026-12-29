"""Skill gems, main skill selection and configuration options through the real engine."""

from __future__ import annotations

import pytest

from conftest import lua_exec
from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine


def test_skill_group_lists_supports(witch):
    listed = witch.call("skills_list")
    group = listed["groups"][0]
    assert [g["name"] for g in group["gems"]][:1] == ["Arc"]
    main = next(s for s in group["activeSkills"] if s.get("main"))
    assert "Lightning Penetration" in main["supportedBy"]


def test_unknown_gem_suggests_search(witch):
    with pytest.raises(PobError, match="search_gems"):
        witch.call("skills_add_group", gems=["Arcc"])


def test_gem_info_tooltip(engine):
    engine.call("build_new", className="Witch", level=90)
    info = engine.call("skills_gem_info", name="Arc", level=20, quality=20)
    text = " ".join(info["tooltip"])
    assert "Cast Time" in text and "Lightning" in text


def test_search_gems_filters_supports(engine):
    found = engine.call("skills_search_gems", query="penetration", support=True, brief=True)
    assert found["gems"] and all("Penetration" in g["name"] and "description" not in g for g in found["gems"])


def test_update_group_changes_damage(witch):
    before = witch.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    changed = witch.call(
        "skills_update_group", index=1, gems=["Arc", "Lightning Penetration", "Added Lightning Damage", "Controlled Destruction"]
    )
    assert any(c.startswith("Hit DPS") for c in changed["statChanges"])
    assert witch.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"] != before


def test_set_main_skill_switches_sidebar(witch):
    witch.call("skills_add_group", gems=["Fireball"])
    assert witch.call("build_info")["mainSkill"] == "Arc"
    witch.call("skills_set_main", group=2)
    assert witch.call("build_info")["mainSkill"] == "Fireball"


def test_config_search_relevance(witch):
    shocked = witch.call("config_search", query="enemy shocked", limit=5)["options"]
    entry = next(o for o in shocked if o["var"] == "conditionEnemyShocked")
    assert entry["type"] == "check" and entry["relevant"] in (True, False)
    relevant = witch.call("config_search", onlyRelevant=True, limit=500)["options"]
    assert all(o["relevant"] for o in relevant)


def test_config_set_coerces_and_resets(witch):
    witch.call("tree_allocate", nodes=["Arcanist's Dominion"])
    result = witch.call("config_set", values={"enemyIsBoss": "Standard Boss", "usePowerCharges": "yes"})
    by_var = {o["var"]: o for o in result["options"]}
    assert by_var["enemyIsBoss"]["value"] == "Boss"
    assert by_var["usePowerCharges"]["value"] is True
    assert any("Crit Chance" in c for c in result["statChanges"])
    reset = witch.call("config_set", values={"usePowerCharges": None})
    assert reset["options"][0]["isSet"] is False


def test_config_rejects_bad_values(witch):
    with pytest.raises(PobError, match="must be one of"):
        witch.call("config_set", values={"enemyIsBoss": "Dragon"})
    with pytest.raises(PobError, match="Unknown config option"):
        witch.call("config_set", values={"notARealOption": 1})


def test_config_warns_on_irrelevant_option(witch):
    result = witch.call("config_set", values={"conditionUsingFlask": True})
    entry = result["options"][0]
    assert entry["isSet"] and not entry["relevant"]
    assert result["warnings"] == [f"'{entry['label']}' has no effect on the current build (its condition or skill is not present)"]


def test_custom_mods_apply_and_report_unsupported(witch):
    before = witch.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    result = witch.call("config_custom_mods", text="50% more Damage\nGain a pet dragon")
    assert [line.split(" (")[0] for line in result["unsupportedLines"]] == ["Gain a pet dragon"]
    after = witch.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"]
    assert after == pytest.approx(before * 1.5, rel=1e-3)
    witch.call("config_custom_mods", mode="clear")
    assert witch.call("calc_stats", stats=["TotalDPS"])["values"]["TotalDPS"] == pytest.approx(before)


def test_disabled_skill_names_the_support_that_excludes_the_weapon(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nCoronal Maul")
    result = engine.call("skills_add_group", gems=["Boneshatter", "Close Combat"], setMain=True)
    problem = result["mainSkillProblem"]
    assert "Two Handed Mace" in problem and "Close Combat only works with" in problem
    assert problem in engine.call("build_info")["warnings"]
    fixed = engine.call("skills_update_group", index=1, gems=["Boneshatter", "Brutality"])
    assert "mainSkillProblem" not in fixed


MINION_TYPE = "return POBMCP.util.env().player.mainSkill.minion.type"


@pytest.mark.parametrize("minion", ["Summoned Skeleton Caster", "Skeleton Caster", "RaisedSkeletonCaster"])
def test_set_main_minion_accepts_name_or_id(engine, minion):
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text="Rarity: Rare\nMage Test\nIron Ring\n"
                "With at least 40 Intelligence in Radius, Summon Skeletons can Summon up to 5 Skeleton Mages")
    engine.call("skills_add_group", gems=["Summon Skeletons"], setMain=True)
    assert lua_exec(engine, MINION_TYPE) == b"RaisedSkeleton"
    engine.call("skills_set_main", group=1, minion=minion)
    assert lua_exec(engine, MINION_TYPE) == b"RaisedSkeletonCaster"


def test_set_main_unknown_minion_fails(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Summon Skeletons"], setMain=True)
    with pytest.raises(PobError, match="Could not find 'Zombie'"):
        engine.call("skills_set_main", group=1, minion="Zombie")
