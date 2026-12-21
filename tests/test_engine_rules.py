"""Restriction lines PoB does not enforce are checked against the build, naming the skills, flasks or keystones that break them."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.engine

MINION_GEMS = ["Raise Zombie", "Summon Raging Spirit", "Herald of Purity", "Summon Flame Golem", "Animate Weapon",
               "Raise Spectre"]
WOLF_CLAW = ("Rarity: Rare\nWolf Test\nNailed Fist\n"
             "20% chance to Trigger Level 20 Summon Spectral Wolf on Critical Strike with this Weapon")


def estimates(engine, query):
    result = engine.call("data_coverage", scope="build", query=query, limit=20)["findings"]
    return {f["line"]: f["model"]["estimate"] for f in result if (f.get("model") or {}).get("estimate")}


def minion_build(engine, gems, wolf=True):
    engine.call("build_new", className="Witch", level=90)
    if wolf:
        engine.call("items_equip", text=WOLF_CLAW, slot="Weapon 1")
    for gem in [*gems, "Fireball"]:
        engine.call("skills_add_group", gems=[gem])


@pytest.mark.parametrize(("unique", "variant", "line", "allowed"), [
    ("The Dark Monarch", "Raised Zombies", "Cannot have Minions other than Raised Zombies", "Raise Zombie"),
    ("The Dark Monarch", "Sentinels of Purity", "Cannot have Minions other than Sentinels of Purity", "Herald of Purity"),
    ("The Dark Monarch", "Summoned Spectral Wolves", "Cannot have Minions other than Summoned Spectral Wolves",
     "Summon Spectral Wolf"),
    ("The Dark Monarch", "Summoned Golems", "Cannot have Minions other than Summoned Golems", "Summon Flame Golem"),
    ("The Dark Monarch", "Animated Weapons", "Cannot have Minions other than Animated Weapons", "Animate Weapon"),
    ("The Dark Monarch", "Raised Spectres", "Cannot have Minions other than Raised Spectres", "Raise Spectre"),
    ("The Dark Monarch", "Summoned Raging Spirits", "Cannot have Minions other than Summoned Raging Spirits",
     "Summon Raging Spirit"),
    ("Wraithlord", None, "You cannot have Non-Spectre Minions", "Raise Spectre"),
    ("The Primordial Chain", None, "You cannot have non-Golem Minions", "Summon Flame Golem"),
    ("Chains of Command", None, "You cannot have Non-Animated, Non-Manifested Minions", "Animate Weapon"),
])
def test_minion_rules_name_the_other_minion_skills(engine, unique, variant, line, allowed):
    chosen = {"variant": variant} if variant else {}
    minion_build(engine, MINION_GEMS)
    engine.call("items_equip_unique", name=unique, **chosen)
    values = estimates(engine, line)[line]["values"]
    everyone = set(MINION_GEMS) | {"Summon Spectral Wolf"}
    assert values["followsRule"] is False and set(values["otherMinionSkills"]) == everyone - {allowed}
    wolf = allowed == "Summon Spectral Wolf"
    minion_build(engine, [] if wolf else [allowed], wolf=wolf)
    engine.call("items_equip_unique", name=unique, **chosen)
    values = estimates(engine, line)[line]["values"]
    assert values["followsRule"] is True and not values["otherMinionSkills"]


def test_disabled_minion_skills_do_not_break_a_minion_rule(engine):
    line = "Cannot have Minions other than Raised Zombies"
    minion_build(engine, ["Summon Raging Spirit"], wolf=False)
    engine.call("items_equip_unique", name="The Dark Monarch", variant="Raised Zombies")
    assert estimates(engine, line)[line]["values"]["otherMinionSkills"] == ["Summon Raging Spirit"]
    engine.call("config_custom_mods", text="Your Spells are disabled")
    assert estimates(engine, line)[line]["values"]["followsRule"] is True


def test_one_herald_rule_lists_the_heralds(engine):
    line = "You can only have one Herald"
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip", text=f"Rarity: Rare\nHerald Test\nIron Ring\n{line}")
    for gem in ["Herald of Ice", "Fireball", "Herald of Ice"]:
        engine.call("skills_add_group", gems=[gem])
    assert estimates(engine, line)[line]["values"] == {"followsRule": True, "heralds": ["Herald of Ice"]}
    engine.call("skills_add_group", gems=["Herald of Purity"])
    assert estimates(engine, line)[line]["values"] == {"followsRule": False,
                                                       "heralds": ["Herald of Ice", "Herald of Purity"]}


@pytest.mark.parametrize(("unique", "kind", "blocked"), [
    ("Khatal's Geyser", "Life", {"Divine Life Flask", "Hallowed Hybrid Flask"}),
    ("Khatal's Weeping", "Mana", {"Divine Mana Flask", "Hallowed Hybrid Flask"}),
])
def test_flask_rules_name_the_flasks_that_cannot_be_used(engine, unique, kind, blocked):
    line = f"Can't use {kind} Flasks"
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name=unique)
    assert estimates(engine, line)[line]["values"]["followsRule"] is True
    for slot, base in enumerate(["Divine Life Flask", "Divine Mana Flask", "Hallowed Hybrid Flask"], start=1):
        engine.call("items_equip", text=f"Rarity: Normal\n{base}", slot=f"Flask {slot}")
    estimate = estimates(engine, line)[line]
    assert estimate["values"]["followsRule"] is False and set(estimate["values"]["flasksThatCannotBeUsed"]) == blocked
    assert f"equipped {kind.lower()} flasks" in estimate["how"]


def test_bane_names_the_curses_above_its_level_cap(engine):
    line = "This Gem can only Support Skill Gems requiring Level 70 or lower"
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=[{"name": "Fireball", "level": 21}, "Controlled Destruction"], setMain=True)
    engine.call("skills_add_group", gems=[{"name": "Despair", "level": 20}, "Bane"])
    assert estimates(engine, line)[line]["values"] == {"followsRule": True, "skillsItCannotSupport": []}
    engine.call("skills_add_group", gems=[{"name": "Vulnerability", "level": 21}, "Bane"])
    assert estimates(engine, line)[line]["values"] == {"followsRule": False,
                                                       "skillsItCannotSupport": ["Vulnerability (requires level 72)"]}


def test_pob_already_leaves_other_supports_off_constricted_skills(engine):
    line = "Supported Skills cannot be Supported by other Supports"
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Arc", "Controlled Destruction"], slot="Body Armour", imbuedSupport="Constriction",
                setMain=True)
    finding = engine.call("data_coverage", scope="build", query=line, limit=5)["findings"][0]
    assert finding["model"]["outsideCalc"]["category"] == "applied elsewhere" and "estimate" not in finding["model"]
    group = engine.call("skills_list")["groups"][0]
    assert [s["supportedBy"] for s in group["activeSkills"]] == [["Constriction"]]


def test_cadigans_authority_caps_the_main_totem_skill(engine):
    line = "You cannot have more than 2 Summoned Totems of the same type"
    engine.call("build_new", className="Templar", level=90)
    engine.call("items_equip_unique", name="Cadigan's Authority")
    engine.call("skills_add_group", gems=["Freezing Pulse"], setMain=True)
    assert estimates(engine, line)[line] == {"how": "make a totem skill the main skill (set_main_skill) to cap its totems"}
    engine.call("skills_add_group", gems=["Freezing Pulse", "Spell Totem"], setMain=True)
    limit = engine.call("calc_stats", stats=["ActiveTotemLimit"])["values"]["ActiveTotemLimit"]
    estimate = estimates(engine, line)[line]
    assert limit > 2 and estimate["values"] == {"pobTotemLimit": limit, "totemsOfThisType": 2}
    assert estimate["config"] == {"TotemsSummoned": 2}
    engine.call("config_set", values=estimate["config"])
    assert engine.call("calc_stats", stats=["TotemsSummoned"])["values"]["TotemsSummoned"] == 2
    engine.call("config_set", values={"TotemsSummoned": None})
    for fewer, kept in ((limit - 2, 2), (1, 1)):
        engine.call("config_custom_mods", text=f"-{fewer} to maximum number of Summoned Totems")
        estimate = estimates(engine, line)[line]
        assert estimate["values"] == {"pobTotemLimit": kept, "totemsOfThisType": kept} and "config" not in estimate


def test_chaos_inoculation_conflict(engine):
    line = "Cannot be used with Chaos Inoculation"
    engine.call("build_new", className="Witch", level=90)
    engine.call("items_equip_unique", name="Midnight Bargain")
    assert estimates(engine, line)[line]["values"]["followsRule"] is True
    engine.call("tree_allocate", nodes=["Chaos Inoculation"])
    assert estimates(engine, line)[line]["values"] == {"followsRule": False, "conflicts": ["Chaos Inoculation"]}


FISSURE_LINE = "Supported Skills can only be used with Axes, Maces, Sceptres or Staves"


def test_fissure_names_supported_skills_the_main_hand_cannot_use(engine):
    engine.call("build_new", className="Duelist", level=90)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("skills_add_group", gems=["Leap Slam", "Ground Slam", "Fissure"], setMain=True)
    engine.call("skills_add_group", gems=["Cleave"])
    values = estimates(engine, "Axes, Maces")[FISSURE_LINE]["values"]
    assert values == {"followsRule": False, "skillsWithOtherWeapons": ["Leap Slam (One Handed Sword)"]}
    engine.call("items_equip", text="Rarity: Normal\nDriftwood Club", slot="Weapon 1")
    assert estimates(engine, "Axes, Maces")[FISSURE_LINE]["values"]["followsRule"] is True
    engine.call("items_remove", slot="Weapon 1")
    assert estimates(engine, "Axes, Maces")[FISSURE_LINE]["values"]["followsRule"] is True


ETERNAL_LINE = ("Your Non-Blessing Skills which Reserve Mana are Disabled while you have an Aura from a Supported Skill "
                "on you")
GUARDIAN_LINE = "Supported Skills cannot apply Auras on you unless you have Minions from a Supported Skill"


def test_eternal_blessing_names_the_mana_reservations_it_disables(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Grace"])
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("skills_add_group", gems=["Hatred", "Eternal Blessing"])
    values = estimates(engine, "Non-Blessing")[ETERNAL_LINE]["values"]
    assert values == {"followsRule": False, "disabledSkills": ["Grace"]}
    engine.call("skills_update_group", index=3, gems=[{"name": "Hatred", "enabled": False}, "Eternal Blessing"])
    assert estimates(engine, "Non-Blessing")[ETERNAL_LINE]["values"]["followsRule"] is True


def test_guardians_blessing_names_auras_without_a_supported_minion_skill(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Raise Zombie", "Purity of Fire", "Guardian's Blessing"], setMain=True)
    engine.call("skills_add_group", gems=["Raise Zombie"])
    engine.call("skills_add_group", gems=["Purity of Ice", "Guardian's Blessing"])
    values = estimates(engine, "unless you have Minions")[GUARDIAN_LINE]["values"]
    assert values == {"followsRule": False, "aurasWithoutMinions": ["Purity of Ice"]}
    engine.call("config_custom_mods", text="Your Spells are disabled")
    assert estimates(engine, "unless you have Minions")[GUARDIAN_LINE]["values"]["followsRule"] is True


DELIRIOUS_LINE = "Non-Cluster, Non-Passage, Non-Mycelium Jewels Socketed in your Passive Skill Tree have no effect"
THAT_DIDNT_HAPPEN = 52408


def test_delirious_bloodline_names_tree_jewels_that_have_no_effect(engine):
    engine.call("build_new", className="Scion", level=100)
    engine.call("build_set_character", secondaryAscendancy="Delirious Bloodline")
    small = engine.call("tree_search", query="Basic Jewel Socket", limit=1)["nodes"][0]["id"]
    large = engine.call("tree_search", query="Large Jewel Socket", limit=1)["nodes"][0]["id"]
    engine.call("tree_allocate", nodes=[THAT_DIDNT_HAPPEN, small, large])
    engine.call("items_equip", text="Rarity: Rare\nDull Spark\nCrimson Jewel\n+10 to Strength", slot=f"Jewel {small}")
    engine.call("items_equip_unique", name="Voices", slot=f"Jewel {large}")
    values = estimates(engine, "Non-Passage")[DELIRIOUS_LINE]["values"]
    assert values == {"followsRule": False, "jewelsWithNoEffect": ["Dull Spark"]}
    engine.call("items_equip_unique", name="Putrid Seed", slot=f"Jewel {large}")
    assert estimates(engine, "Non-Passage")[DELIRIOUS_LINE]["values"]["jewelsWithNoEffect"] == ["Dull Spark"]
    engine.call("tree_deallocate", nodes=[small])
    assert estimates(engine, "Non-Passage")[DELIRIOUS_LINE]["values"]["followsRule"] is True
    engine.call("tree_allocate", nodes=[small])
    engine.call("items_equip_unique", name="Intuitive Leap", slot=f"Jewel {small}")
    assert estimates(engine, "Non-Passage")[DELIRIOUS_LINE]["values"]["followsRule"] is True
