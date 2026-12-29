"""build_audit's setup, keystone, accuracy, trigger, link, minion, ailment, floor and utility checks."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine

RING = "Rarity: Rare\nX\nIron Ring\n"


def audit(engine):
    result = engine.call("build_audit")
    assert not [entry for entry in result["fix"] + result["consider"] if entry["area"] == "audit"]
    return result


def issues(result, kind):
    return [entry["issue"] for entry in result[kind]]


def found(result, kind, words):
    return [line for line in issues(result, kind) if words in line]


def cyclone(engine, level=90, gems=("Cyclone", "Melee Physical Damage")):
    engine.call("build_new", className="Marauder", level=level)
    engine.call("items_equip", text="Rarity: Normal\nVaal Axe", slot="Weapon 1")
    engine.call("skills_add_group", gems=list(gems), setMain=True, slot="Weapon 1")


def test_precise_technique_accuracy_warning_points_at_accuracy(engine):
    cyclone(engine)
    engine.call("tree_allocate", nodes=["Precise Technique"])
    entry = next(entry for entry in audit(engine)["fix"] if entry["issue"].startswith("You do not have enough Accuracy"))
    assert entry["how"].startswith("rank_passives(stat='Accuracy')") and "Life" not in entry["how"]


def test_items_in_slots_pob_ignores(engine):
    cyclone(engine)
    engine.call("config_custom_mods", text="+1 Ring Slot")
    engine.call("items_equip", text=RING + "+30 to maximum Life", slot="Ring 3")
    assert not found(audit(engine), "fix", "Ring 3")
    engine.call("config_custom_mods", mode="clear")
    assert found(audit(engine), "fix", "Ring 3 holds 'X, Iron Ring' but PoB ignores it")
    engine.call("items_equip", text="Rarity: Normal\nStone Axe", slot="Weapon 1 Swap")
    assert not found(audit(engine), "fix", "Weapon 1 Swap")


def test_jewel_in_an_unallocated_socket(engine):
    cyclone(engine)
    node = engine.call("tree_search", query="", type="Socket", limit=1)["nodes"][0]
    assert node["type"] == "Socket" and "Jewel Socket" in node["name"]
    socket = node["id"]
    engine.call("tree_allocate", nodes=[socket])
    engine.call("items_equip", text="Rarity: Rare\nX\nCrimson Jewel\n+10 to Strength", slot=f"Jewel {socket}")
    assert not found(audit(engine), "fix", "socket is not allocated")
    engine.call("tree_deallocate", nodes=[socket])
    assert found(audit(engine), "fix", f"Jewel {socket} holds 'X, Crimson Jewel' but the socket is not allocated")


def test_animate_guardian_on_the_players_item_set(engine):
    cyclone(engine)
    engine.call("skills_add_group", gems=["Animate Guardian"])
    assert found(audit(engine), "fix", "Animate Guardian equips the player's own item set")


def test_eldritch_battery_without_energy_shield(engine):
    cyclone(engine)
    assert not found(audit(engine), "fix", "Eldritch Battery")
    engine.call("tree_allocate", nodes=["Eldritch Battery"])
    entry = next(entry for entry in audit(engine)["fix"] if "Eldritch Battery" in entry["issue"])
    assert "no energy shield" in entry["issue"]


def test_resolute_technique_cancels_invested_crit(engine):
    cyclone(engine)
    engine.call("tree_allocate", nodes=["Resolute Technique"])
    assert not found(audit(engine), "fix", "Resolute Technique cancels")
    engine.call("items_equip", text=RING + "40% increased Global Critical Strike Chance", slot="Ring 1")
    assert found(audit(engine), "fix", "Resolute Technique cancels 1 tree or item modifier to critical strike")
    engine.call("config_custom_mods", text="50% increased Global Critical Strike Chance")
    assert found(audit(engine), "fix", "Resolute Technique cancels 1 tree")


def test_avatar_of_fire_flags_chaos_but_not_cold(engine):
    cyclone(engine)
    engine.call("tree_allocate", nodes=["Avatar of Fire"])
    engine.call("items_equip", text=RING + "30% increased Cold Damage", slot="Ring 1")
    assert not found(audit(engine), "fix", "Avatar of Fire")
    engine.call("items_equip", text=RING + "30% increased Chaos Damage", slot="Ring 2")
    assert found(audit(engine), "fix", "Avatar of Fire cancels 1 tree or item modifier to chaos damage")


def test_brutality_support_cancels_elemental_damage(engine):
    cyclone(engine, gems=("Cyclone", "Brutality"))
    assert not found(audit(engine), "fix", "Brutality cancels")
    engine.call("items_equip", text=RING + "30% increased Fire Damage", slot="Ring 1")
    assert found(audit(engine), "fix", "Brutality cancels 1 tree or item modifier to elemental or chaos damage")


def test_life_flask_under_chaos_inoculation(engine):
    cyclone(engine)
    engine.call("items_equip", text="Rarity: Normal\nDivine Life Flask", slot="Flask 1")
    engine.call("items_equip", text="Rarity: Normal\nSacred Hybrid Flask", slot="Flask 2")
    assert not found(audit(engine), "fix", "Chaos Inoculation")
    engine.call("tree_allocate", nodes=["Chaos Inoculation"])
    assert found(audit(engine), "fix", "Chaos Inoculation") == ["Flask 1 is a Life Flask, which does nothing under Chaos Inoculation"]


def test_attack_accuracy_and_crit_double_roll(engine):
    cyclone(engine)
    lines = found(audit(engine), "consider", "Main Hand hit the enemy")
    assert lines and "% of the time against its evasion" in lines[0]
    engine.call("config_custom_mods", text="Your hits can't be Evaded")
    assert not found(audit(engine), "consider", "hit the enemy")
    cyclone(engine, level=60)
    assert not found(audit(engine), "consider", "hit the enemy")


def test_trigger_rate_shortfall(engine):
    cyclone(engine, gems=("Cyclone", "Cast On Critical Strike", "Arc"))
    assert not found(audit(engine), "consider", "triggered skill fires")
    engine.call("skills_set_main", group=1, skill="Arc")
    values = engine.call("calc_stats", stats=["SkillTriggerRate", "TriggerRateCap"])["values"]
    line = found(audit(engine), "consider", "The triggered skill fires")
    assert line == [f"The triggered skill fires {values['SkillTriggerRate']:.2f} times a second of a {values['TriggerRateCap']:.2f} cap: "
                    "the source skill is too slow"]


def test_unparsed_ascendancy_lines_are_named(engine):
    engine.call("build_new", className="Witch", ascendancy="Elementalist", level=90)
    engine.call("tree_allocate", nodes=["Liege of the Primordial"])
    result = audit(engine)
    line = "Liege of the Primordial (Elementalist): 'Summoned Golems are Resummoned 4 seconds after being Killed' is not calculated"
    named = [entry for entry in result["consider"] if entry["issue"].startswith(line)]
    assert len(named) == 1 and named[0]["issue"].endswith(")") and "query=\"Liege of the Primordial\"" in named[0]["how"]
    assert not found(result, "consider", " on the build "), "ascendancy lines are counted apart from the generic total"


def test_main_skill_links_and_socket_colours(engine):
    cyclone(engine)
    assert found(audit(engine), "consider", "Cyclone sits in a socket of another colour")
    engine.call("skills_update_group", index=1, slot="")
    assert found(audit(engine), "consider", "The main skill group is not socketed in an item")
    engine.call("skills_update_group", index=1, gems=["Cyclone"])
    assert not found(audit(engine), "consider", "not socketed in an item")


def test_minion_count_in_full_dps(engine):
    engine.call("build_new", className="Witch", ascendancy="Necromancer", level=90)
    engine.call("skills_add_group", gems=["Raise Zombie"], setMain=True, includeInFullDPS=True)
    limit = engine.call("calc_stats", stats=["ActiveMinionLimit"])["values"]["ActiveMinionLimit"]
    assert found(audit(engine), "consider", f"Full DPS counts 1 Raise Zombie of the {limit} the build can keep up")
    engine.call("skills_update_group", index=1, includeInFullDPS=False)
    assert not found(audit(engine), "consider", "Full DPS counts")


def test_ailment_mitigation_with_an_inactive_flask(engine):
    cyclone(engine)
    names = [line.split(" immunity")[0] for line in found(audit(engine), "consider", "immunity")]
    assert names == ["No Freeze", "No Chill", "No Shock", "No Ignite", "No Bleed", "No Corrupted Blood", "No Poison"]
    flask = ("Rarity: Magic\nQuicksilver Flask of Heat\nGrants Immunity to Chill for 4 seconds if used while Chilled\n"
             "Grants Immunity to Freeze for 4 seconds if used while Frozen")
    engine.call("items_equip", text=flask, slot="Flask 1")
    engine.call("items_set_active", slot="Flask 1", active=False)
    names = [line.split(" immunity")[0] for line in found(audit(engine), "consider", "immunity")]
    assert "No Freeze" not in names and "No Chill" not in names and "No Shock" in names
    cyclone(engine, level=79)
    assert not found(audit(engine), "consider", "immunity")


def test_red_map_floors_and_suppression(engine):
    cyclone(engine)
    result = audit(engine)
    assert found(result, "consider", "Physical max hit is ") and found(result, "consider", "with the current config, under the 10000")
    assert found(result, "consider", "Life is ") and not found(result, "consider", "Energy shield is ")
    assert not found(result, "consider", "Spell suppression")
    engine.call("config_custom_mods", text="+40% chance to Suppress Spell Damage\n+20000 to maximum Life")
    result = audit(engine)
    assert found(result, "consider", "Spell suppression is 40%: invested but not capped") and not found(result, "consider", "Life is ")
    cyclone(engine, level=89)
    assert not found(audit(engine), "consider", "red-map floor")


def test_utility_gaps_from_level_70(engine):
    cyclone(engine)
    engine.call("items_equip", text="Rarity: Normal\nQuicksilver Flask", slot="Flask 1")
    engine.call("items_equip", text="Rarity: Magic\nQuicksilver Flask", slot="Flask 2")
    result = audit(engine)
    for words in ["No enabled guard skill", "No enabled movement skill", "No enabled curse or mark", "No Life Flask is equipped",
                  "Flask 1 is a normal flask", "Flask 2 is a magic utility flask without a suffix"]:
        assert found(result, "consider", words), words
    for gem in ["Steelskin", "Flame Dash", "Vulnerability"]:
        engine.call("skills_add_group", gems=[gem])
    engine.call("items_equip", text="Rarity: Magic\nDivine Life Flask of Staunching", slot="Flask 3")
    result = audit(engine)
    assert not found(result, "consider", "No enabled") and not found(result, "consider", "No Life Flask")
    cyclone(engine, level=69)
    assert not found(audit(engine), "consider", "No enabled")
