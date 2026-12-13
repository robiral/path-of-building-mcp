"""rank_supports ranks the support gems a socket group could take by PoB's own calculation."""

from __future__ import annotations

import pytest

from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine

GEMS = ["Cyclone", "Melee Physical Damage"]


def dps(engine):
    return engine.call("calc_stats", stats=["CombinedDPS"])["values"]["CombinedDPS"]


def cyclone(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip", text="Rarity: Normal\nVaal Axe", slot="Weapon 1")
    engine.call("skills_add_group", gems=GEMS, setMain=True, slot="Weapon 1")


def test_gains_match_adding_the_gem(engine):
    cyclone(engine)
    before = dps(engine)
    ranked = engine.call("skills_rank_supports", limit=200)
    gains = {entry["name"]: entry for entry in ranked["results"]}
    assert ranked["baseValue"] == pytest.approx(before, abs=1e-3) and ranked["evaluated"] == len(ranked["results"]) > 50
    assert [entry["gain"] for entry in ranked["results"]] == sorted(gains[name]["gain"] for name in gains)[::-1]
    assert "Melee Physical Damage" not in gains and "Spell Echo" not in gains and "Arcane Surge" not in gains
    assert (ranked["group"], ranked["gems"], ranked["sockets"], ranked["freeSockets"], ranked["stat"]) == (1, 2, 6, 4, "CombinedDPS")
    for name in [ranked["results"][0]["name"], "Brutality", "Concentrated Effect"]:
        engine.call("skills_update_group", index=1, gems=GEMS + [name])
        assert dps(engine) - before == pytest.approx(gains[name]["gain"], abs=1e-2)
        engine.call("skills_update_group", index=1, gems=GEMS)
    assert gains["Nightblade"]["needsWeapon"] == "Claw, Dagger" and gains["Nightblade"]["gain"] == pytest.approx(-before, abs=1e-2)
    assert "needsWeapon" not in gains["Brutality"] and gains["Brutality"]["tags"] == "Physical, Support"
    engine.call("items_equip", text="Rarity: Normal\nGlass Shank", slot="Weapon 1")
    dagger = engine.call("skills_rank_supports", query="Nightblade")["results"][0]
    assert dagger["name"] == "Nightblade" and "needsWeapon" not in dagger and dagger["gain"] > 0


def test_swaps_and_filters_leave_the_build_alone(engine):
    cyclone(engine)
    before = dps(engine)
    swapped = engine.call("skills_rank_supports", replace="Melee Physical Damage", limit=200)
    gains = {entry["name"]: entry["gain"] for entry in swapped["results"]}
    assert swapped["replaces"] == "Melee Physical Damage" and gains["Melee Physical Damage"] == 0
    added = {entry["name"]: entry["gain"] for entry in engine.call("skills_rank_supports", limit=200)["results"]}
    assert gains["Brutality"] < added["Brutality"] and engine.call("skills_rank_supports", replace=2)["replaces"] == "Melee Physical Damage"
    names = [entry["name"] for entry in engine.call("skills_rank_supports", query="cold", limit=200)["results"]]
    assert "Added Cold Damage" in names and "Brutality" not in names
    level1 = engine.call("skills_rank_supports", query="Added Cold Damage", level=1)["results"]
    plain = engine.call("skills_rank_supports", query="Added Cold Damage", quality=0)["results"]
    assert level1[0]["gain"] < plain[0]["gain"] < added["Added Cold Damage"] and "Awakened Brutality" not in added
    legacy = engine.call("skills_rank_supports", query="Awakened Brutality", includeLegacy=True)["results"]
    assert [entry["name"] for entry in legacy] == ["Awakened Brutality"]
    assert engine.call("skills_rank_supports", timeLimitSeconds=0)["truncated"] is True
    assert dps(engine) == before and [gem["name"] for gem in engine.call("skills_list")["groups"][0]["gems"]] == GEMS


def test_refusals(engine):
    cyclone(engine)
    with pytest.raises(PobError, match="has no gem 'Brutality'"):
        engine.call("skills_rank_supports", replace="Brutality")
    with pytest.raises(PobError, match="No skill group #4"):
        engine.call("skills_rank_supports", group=4)
    engine.call("skills_add_group", gems=["Brutality"])
    with pytest.raises(PobError, match="no active skill"):
        engine.call("skills_rank_supports", group=2)


def test_free_sockets_count_every_group_in_the_slot(engine):
    cyclone(engine)
    assert "Weapon 1 has 4 free sockets for the main skill's supports" in [entry["issue"] for entry in engine.call("build_audit")["consider"]]
    engine.call("skills_add_group", gems=["Herald of Ash", "Herald of Ice", "Herald of Thunder"], slot="Weapon 1")
    engine.call("skills_update_group", index=1, gems=GEMS + [{"name": "Brutality", "enabled": False}])
    ranked = engine.call("skills_rank_supports", limit=1)
    assert (ranked["gems"], ranked["sockets"], ranked["freeSockets"]) == (3, 6, 1)
    assert "Weapon 1 has 1 free socket for the main skill's supports" in [entry["issue"] for entry in engine.call("build_audit")["consider"]]
    engine.call("skills_update_group", index=2, enabled=False)
    engine.call("items_equip", text="Rarity: Rare\nX\nVaal Axe\nSockets: R-R-A\nGrants Level 20 Hatred Skill", slot="Weapon 1")
    assert engine.call("skills_rank_supports", limit=1)["freeSockets"] == 0
    assert not any("free socket" in entry["issue"] for entry in engine.call("build_audit")["consider"])
    engine.call("skills_update_group", index=1, slot="")
    assert "sockets" not in engine.call("skills_rank_supports", limit=1)


def test_trigger_supports_are_marked(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Essence Drain"], setMain=True)
    ranked = {entry["name"]: entry for entry in engine.call("skills_rank_supports", limit=200)["results"]}
    assert ranked["Cast when Stunned"]["trigger"] is True and "trigger" not in ranked["Controlled Destruction"]
    assert "trigger=true supports are rated at PoB's trigger rate" in engine.call("skills_rank_supports", limit=1)["note"]
