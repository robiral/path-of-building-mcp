"""Numbers are verified, ignored lines come with working models, and every parsed passive reaches the calculation."""

from __future__ import annotations

import pytest
from conftest import lua_exec
from test_engine_coverage import ARCHETYPES, build

pytestmark = pytest.mark.engine

RESERVED_ENEMY_LIFE = "Nearby Enemy Monsters have at least 8% of Life Reserved"

ALLOCATE_EVERY_NODE = """
local spec = POBMCP.util.build().spec
for id, node in pairs(spec.nodes) do
  if node.type ~= "ClassStart" and node.type ~= "AscendClassStart" and node.type ~= "Mastery" and node.sd and #node.sd > 0 then
    spec.allocNodes[id] = node
    node.alloc = true
  end
end
"""

MISSING_NODE_MODS = """
local U = POBMCP.util
local seen, out, checked = {}, {}, 0
for name, list in pairs(U.env().player.modDB.mods) do
  for _, mod in ipairs(list) do seen[tostring(mod.source) .. "|" .. name] = true end
end
for id, node in pairs(U.build().spec.nodes) do
  for _, mod in ipairs(node.modList or {}) do
    local wanted = node.alloc and true or false
    checked = checked + (wanted and 1 or 0)
    if wanted ~= (seen["Tree:" .. id .. "|" .. mod.name] or false) then
      table.insert(out, (node.dn or tostring(id)) .. " " .. mod.name)
    end
  end
end
return checked .. "\\n" .. table.concat(out, "\\n")
"""


def test_every_parsed_passive_modifier_reaches_the_calculation(engine):
    engine.call("build_new", className="Scion", level=100)
    engine.call("skills_add_group", gems=["Arc"], setMain=True)
    lua_exec(engine, ALLOCATE_EVERY_NODE + 'local n = POBMCP.util.build().spec.nodes[POBMCP.util.findNode("Point Blank").id]'
             ' POBMCP.util.build().spec.allocNodes[n.id] = nil n.alloc = false POBMCP.util.recalc()')
    checked, *wrong = lua_exec(engine, MISSING_NODE_MODS).decode().split("\n")
    assert int(checked) > 4000
    wrong = [line for line in wrong if line]
    assert wrong == [], "\n".join(wrong)


NODE_ALONE = """
local U = POBMCP.util
local spec, node = U.build().spec, U.findNode(%s)
local function snapshot()
  local out = {}
  for key, value in pairs(U.env().player.output) do if type(value) == "number" and value == value then out[key] = value end end
  return out
end
U.recalc()
local before = snapshot()
spec.allocNodes[node.id], node.alloc = node, true
U.recalc()
local changed, after = {}, snapshot()
for key, value in pairs(after) do if before[key] ~= value then table.insert(changed, key) end end
for key in pairs(before) do if after[key] == nil then table.insert(changed, key) end end
spec.allocNodes[node.id], node.alloc = nil, false
U.recalc()
table.sort(changed)
return table.concat(changed, ",")
"""

CONTEXT_NODES = {
    "Always Angry": ("Marauder", ["Lightning Strike"], "Driftwood Club",
                     lambda e: (e.call("config_custom_mods", text="Gain 1 Rage on Attack Hit"), e.call("config_set", values={"multiplierRage": 0})),
                     "Rage"),
    "Claw Critical Strike Chance": ("Shadow", ["Lightning Strike"], "Rusted Sword",
                                    lambda e: e.call("items_equip", text="Rarity: Normal\nNailed Fist", slot="Weapon 1"), "CritChance"),
    "Knowledge Barrier": ("Witch", ["Arc"], "Driftwood Wand",
                          lambda e: e.call("tree_allocate", nodes=[{"node": "Life Mastery", "effect": "Life"}]), "EnergyShieldRecharge"),
    "Curse Mana Reservation Efficiency": ("Witch", ["Arc"], "Driftwood Wand",
                                          lambda e: e.call("skills_add_group", gems=["Blasphemy", "Despair"]), "ManaReserved"),
    "Mine Duration": ("Shadow", ["Fireball"], "Nailed Fist",
                      lambda e: e.call("skills_add_group", gems=["Smoke Mine"], setMain=True), "Duration"),
    "Corpse Life": ("Witch", ["Fireball"], "Driftwood Wand",
                    lambda e: e.call("skills_add_group", gems=["Unearth"], setMain=True), "CorpseLife"),
    "Settling Ash": ("Witch", ["Fireball"], "Driftwood Wand",
                     lambda e: e.call("config_set", values={"conditionStationary": 4}), "AverageHit"),
    "Mixed Munitions": ("Shadow", ["Bear Trap"], "Nailed Fist",
                        lambda e: e.call("config_set", values={"multiplierMineDetonatedRecently": 5}), "TrapCooldown"),
    "Incorporeal": ("Shadow", ["Withering Step"], "Nailed Fist",
                    lambda e: e.call("config_set", values={"buffElusive": True}), "ElusiveEffectMod"),
}


@pytest.mark.parametrize("node", sorted(CONTEXT_NODES))
def test_context_nodes_change_numbers_only_in_their_context(engine, node):
    class_name, gems, weapon, add_context, stat = CONTEXT_NODES[node]
    engine.call("build_new", className=class_name, level=90)
    engine.call("items_equip", text="Rarity: Normal\nVaal Regalia", slot="Body Armour")
    engine.call("items_equip", text=f"Rarity: Normal\n{weapon}", slot="Weapon 1")
    engine.call("skills_add_group", gems=gems, setMain=True)
    alone = lua_exec(engine, NODE_ALONE % repr(node)).decode()
    assert alone == "", alone
    add_context(engine)
    changed = lua_exec(engine, NODE_ALONE % repr(node)).decode().split(",")
    assert stat in changed, changed


def test_item_granted_keystone_does_not_take_over_the_tree_keystone(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("items_equip_unique", name="Giantsbane")
    engine.call("build_new", className="Marauder", level=90)
    engine.call("tree_allocate", nodes=["Iron Grip"])
    sources = lua_exec(
        engine,
        'local out = {} for _, mod in ipairs(POBMCP.util.env().player.modDB.mods.IronGrip or {}) do '
        'table.insert(out, tostring(mod.source)) end return table.concat(out, ",")',
    ).decode()
    assert sources.startswith("Tree:"), sources


def test_breakdown_check_fails_when_the_shown_math_disagrees(engine):
    result = lua_exec(
        engine,
        'local r = { value = 5, sections = { { type = "text", lines = { "2 x 2", "= 4" } } } } '
        'POBMCP.util.verifyBreakdown(r) local ok = { value = 4, sections = r.sections } POBMCP.util.verifyBreakdown(ok) '
        'return tostring(r.check.matches) .. " " .. tostring(ok.check.matches)',
    )
    assert result.decode() == "false true"


@pytest.mark.parametrize("name", sorted(ARCHETYPES))
def test_sidebar_numbers_are_reproduced_by_their_breakdowns(engine, name):
    info = build(engine, name)
    checked = 0
    for label in [line.split(":")[0].strip() for line in info["sidebar"] if ": " in line]:
        result = engine.call("calc_breakdown", stat=label)
        if "check" in result:
            assert result["check"]["matches"], (label, result["value"], result["sections"][:2])
            checked += 1
    assert checked >= 20


@pytest.mark.parametrize("name", sorted(ARCHETYPES))
def test_calcs_cell_numbers_are_reproduced_by_their_breakdowns(engine, name):
    build(engine, name)
    matched, mismatched = 0, []
    for section in engine.call("calc_sections")["sections"]:
        detail = engine.call("calc_sections", section=section["id"])["sections"][0]
        for subsection in detail["subsections"]:
            for row in subsection["rows"]:
                for column, value in enumerate(row.get("values") or [], start=1):
                    if isinstance(value, str) and any(ch.isdigit() for ch in value):
                        cell = engine.call("calc_sections", section=section["id"], row=row["label"], column=column)
                        if cell.get("check", {}).get("matches"):
                            matched += 1
                        else:
                            mismatched.append((section["id"], row["label"], value, cell.get("check")))
    assert matched > 100
    assert mismatched == []


def test_derived_values_add_the_math_they_were_checked_with(engine):
    engine.call("build_new", className="Witch", ascendancy="Occultist", level=90)
    engine.call("tree_allocate", nodes=["Chaos Inoculation"])
    life = engine.call("calc_breakdown", stat="Total Life")
    assert life["check"] == {"matches": True, "by": "modifier totals", "line": "Chaos Inoculation sets maximum Life = 1"}
    engine.call("skills_add_group", gems=["Enduring Cry"], setMain=True)
    cast = engine.call("calc_breakdown", stat="Cast Time")
    assert cast["check"]["by"] == "PoB formula" and cast["sections"][-1]["lines"] == [cast["check"]["line"]]
    assert "warcry speed" in cast["check"]["line"]
    engine.call("skills_update_group", index=1, gems=["Icicle Mine"])
    mine = engine.call("calc_breakdown", stat="Mine Throwing Time")
    assert mine["check"]["by"] == "reciprocal of shown rate"


def test_modifier_and_gear_cells_are_checked_against_their_parts(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("skills_add_group", gems=["Cleave"], setMain=True)
    engine.call("items_equip", text="Rarity: Normal\nRusted Sword", slot="Weapon 1")
    engine.call("items_equip", text="Rarity: Normal\nPlate Vest", slot="Body Armour")
    engine.call("items_equip", text="Rarity: Normal\nIron Hat", slot="Helmet")
    increased = engine.call("calc_sections", section="HitDamage", row="MH Total Increased", column=2)
    assert increased["check"]["by"] == "modifier totals" and increased["check"]["line"].startswith("sum of the Value column")
    assert increased["value"] != "0%" and increased["check"]["line"].endswith("= " + increased["value"].rstrip("%"))
    gear = engine.call("calc_sections", section="Armour", row="Base from Armours", column=1)
    assert gear["check"] == {"matches": True, "by": "table total", "line": "sum of the Value column = " + gear["value"]}
    assert len(gear["sections"][0]["rows"]) == 2
    cut = engine.call("calc_sections", section="Armour", row="Base from Armours", column=1, maxRows=1)
    assert cut["check"]["line"] == "sum of the base Armour of the 2 armour pieces that have it = " + gear["value"]
    engine.call("items_remove", slot="Body Armour")
    engine.call("items_remove", slot="Helmet")
    bare = engine.call("calc_sections", section="Armour", row="Base from Armours", column=1)
    assert bare["check"]["line"] == "sum of the base Armour of the 0 armour pieces that have it = 0"


def test_ignored_lines_come_with_working_models(engine):
    engine.call("build_new", className="Witch", level=90)
    result = engine.call("data_coverage", scope="all", limit=100000)
    findings = result["findings"]
    assert result["findingsWithModel"] / len(findings) > 0.45
    models = {f["line"]: f.get("model") or {} for f in findings}
    vanquisher = models["Crush Enemies for 4 seconds when you Hit them while they are on Full Life"]
    assert "conditionEnemyCrushed" in [c["var"] for c in vanquisher["config"]]
    assert "usePowerCharges" in [c["var"] for c in models["Cannot gain Power Charges"]["config"]]
    cooldown = models["200% increased Cooldown Recovery Rate if used while a Unique Enemy is in your Presence"]
    assert cooldown["customMod"] == "200% increased Cooldown Recovery Rate"
    assert "customMod" not in models["Gain 100 Life when you lose an Endurance Charge"]
    known = {o["var"] for o in engine.call("config_search", query="", limit=100000)["options"]}
    suggested = {c["var"] for m in models.values() for c in m.get("config", [])}
    assert suggested and suggested <= known
    custom = sorted({m["customMod"] for m in models.values() if "customMod" in m})
    assert len(custom) > 20
    parsed = engine.call("calc_parse_mod", text=custom)["results"]
    assert [entry["line"] for entry in parsed] == custom
    assert all(entry["supported"] for entry in parsed)
    assert models["(20-30)% increased Damage with Hits against Rare monsters"]["customMod"] == "30% increased Damage with Hits"
    assert models["This Gem gains 100% increased Experience"]["outsideCalc"]["category"] == "non-combat"
    assert models["100% increased Stealth"]["outsideCalc"]["category"] == "non-combat"
    bite = models["Critical Strikes have (10-20)% chance to Blind Enemies while you have Cat's Stealth"]
    assert "outsideCalc" not in bite and "aspectOfTheCatCatsStealth" in [c["var"] for c in bite["config"]]
    assert models["Reflects 15 Fire Damage to Melee Attackers"]["outsideCalc"]["category"] == "not simulated"
    assert models["up to a maximum of 150%"]["partOf"].startswith("Damageable Minions deal 30% increased Damage")
    fungal = models["Create Fungal Ground instead of Consecrated Ground"]
    assert fungal["customMod"] == "You have Fungal Ground around you while stationary" and "noEffect" in fungal
    assert {"conditionOnFungalGround", "conditionEnemyOnFungalGround"} <= {c["var"] for c in fungal["config"]}
    crab = models["your maximum number of Crab Barriers"]["partOf"]
    assert crab.startswith("10% chance that if you would gain a Crab Barrier, you instead gain up to")
    names = {f["name"] for f in findings}
    assert "Avatar of the Wilds (Warden)" in names and not any("(Raider)" in name for name in names)
    assert models["Take 40% less Damage from Hits"]["customMod"] == "40% less Damage taken from Hits"
    assert models["80% reduced Life Regeneration rate"]["customMod"] == "80% reduced Life Regeneration rate"
    categories = {
        "Your Mercenary can equip Unique Rings": "not simulated",
        "Damage of Enemies Hitting you is Unlucky": "not simulated",
        "Recover 4% of Life when you use a Flask": "event",
        "Recover 50% of Life on use": "event",
        "Maximum 7 Raised Zombies": "limit",
        "Grants Level 20 Surging Torrent": "grants skill",
        "You cannot have Non-Spectre Minions": "restriction",
        "Supported Skills deal 5% more Damage for each prior Mine in Detonation Sequence": None,
        "Strikes an Enemy every 0.2 seconds": "PoB gap",
        "One impact every 0.15 seconds": "PoB gap",
        "Supported Skills also count as Blessing Skills": "applied elsewhere",
        "Corrupted": "applied elsewhere",
        "Socketed Lightning Spells have no Cost if Triggered": "applied elsewhere",
        "Fissure erupts 5 additional times": "PoB gap",
        "You have Sacrifice of Blood if at least 8 Corrupted Items are Equipped": "PoB gap",
        "Base Mine Detonation Time is 0.3 seconds": "not simulated",
        "Totems Regenerate 2% of Life per second": "not simulated",
        "Hits up to 19 Enemies": "limit",
        "1% increased Melee Physical Damage with Unarmed Attacks per 3 Dexterity Allocated in Radius": "PoB gap",
        "20% increased Valour gained": "build-up",
        "Freezes you inflict spread to other Enemies within 1.2 metres": "not simulated",
        "Summon 2 additional Skeletons with Summon Skeletons": "limit",
        "Using Supported Skills is Instant": "not simulated",
        "Reflects 10 Cold Damage to Melee Attackers": "not simulated",
    }
    for line, category in categories.items():
        assert (models[line].get("outsideCalc") or {}).get("category") == category, line
    assert "config" not in models["Reflects 10 Cold Damage to Melee Attackers"]
    derived = {
        "30% increased Effect of Cruelty": "9% more Damage over Time",
        "30% chance to take 50% less Area Damage from Hits": "15% less Damage taken from Hits",
        "(30-40)% chance for Elemental Resistances to count as being 90% against Enemy Hits":
            "24% less Elemental Damage taken from Hits",
        "8% of Damage from Hits is taken from Marked Target's Life before you": "8% less Damage taken from Hits",
    }
    for line, custom_mod in derived.items():
        assert models[line]["customMod"] == custom_mod and models[line]["derivation"], line
    assert "52%" in models["30% increased Effect of Cruelty"]["derivation"]
    counted = {
        "10% less Movement Speed per Stage": "10% less Movement Speed",
        "(6-8)% increased Global Defences per Empty Socket": "8% increased Global Defences",
        "3% increased Attack Speed for each Map Item Modifier affecting the Area": "3% increased Attack Speed",
        "20% increased Attack and Movement Speed with Her Blessing": "20% increased Attack Speed",
        "With 5 Corrupted Items Equipped: 50% of Chaos Damage taken does not bypass Energy Shield, and 50% of Physical "
        "Damage taken bypasses Energy Shield": "50% of Chaos Damage taken does not bypass Energy Shield",
    }
    for line, custom_mod in counted.items():
        assert models[line]["customMod"] == custom_mod and models[line]["derivation"], line
    reworded = {
        "Marked Enemy grants 20% increased Flask Charges to you": "20% increased Flask Charges gained",
        "Flasks gain 2 Charges when you hit a Non-Unique Enemy, no more than once per second":
            "Flasks gain 2 Charges every 1 seconds",
        "Auras from your Skills have 8% increased Effect on you for":
            "Auras from your Skills have 8% increased Effect on you for each Herald affecting you, up to 40%",
        "100% of Life Recovery from Flasks is applied to Allies within 7.5 metres instead of You":
            "100% less Life Recovery from Flasks",
        "Ignore Stuns while Casting": "100% chance to Avoid being Stunned",
        "25% reduced Enemy Stun Threshold with this Weapon": "25% reduced Enemy Stun Threshold",
        "Take 50% less Damage over Time if you've started taking Damage over Time in the past second":
            "50% less Damage over Time taken",
        "+5% more Damage with Hits and Ailments for each stage": "5% more Damage with Hits and Ailments",
        "Supported Skills deal 5% more Damage for each prior Mine in Detonation Sequence": "5% more Damage",
    }
    for line, custom_mod in reworded.items():
        assert models[line]["customMod"] == custom_mod, line
    suggested_by_line = {}
    for finding in findings:
        options = (finding.get("model") or {}).get("config", [])
        suggested_by_line.setdefault(finding["line"], set()).update(c["var"] for c in options)
    unrelated = {
        "Corrupted": "conditionCorruptingCryStages",
        "Deals 50 Chaos Damage per second to Enemies within 3 metres": "enemyChaosDamage",
        "20% of Overkill Damage is Leeched as Life": "hoaOverkill",
        "25% chance to gain an Endurance Charge when you Block": "enemyBlockChance",
        "Gain 1 Endurance Charge every second if you've been Hit Recently": "multiplierEnduranceChargesLostRecently",
    }
    for line, var in unrelated.items():
        assert line in suggested_by_line and var not in suggested_by_line[line], line
    assert "intensifyIntensity" in suggested_by_line["This Spell gains Intensity when you Cast it, to a maximum of 3"]
    blind = models["20% chance to Blind Enemies on Hit with Attacks"]["config"]
    assert blind[0]["var"] == "conditionEnemyBlinded"
    glacial = models["With at least 40 Strength in Radius, Glacial Hammer deals"]
    assert glacial["partOf"].endswith("deals Cold-only Splash Damage to surrounding targets")
    assert glacial["outsideCalc"]["category"] == "not simulated"
    assert models["Minions count as having the same number of"]["partOf"].endswith("Power Charges as you")
    assert result["findingsWithModel"] + result["findingsOutsideCalc"] == len(findings)


def test_the_fungal_ground_model_restores_the_keystone_effect(engine):
    engine.call("build_new", className="Templar", level=90)
    engine.call("skills_add_group", gems=["Holy Flame Totem"], setMain=True)
    keystone = engine.call("tree_node", node="Worship the Blightheart")
    assert keystone["notCalculatedByPoB"] == ["Create Fungal Ground instead of Consecrated Ground"]
    before = engine.call("calc_stats", stats=["AverageHit", "ChaosResist"])["values"]
    engine.call("config_custom_mods", text="You have Fungal Ground around you while stationary")
    engine.call("config_set", values={"conditionOnFungalGround": True, "conditionEnemyOnFungalGround": True})
    after = engine.call("calc_stats", stats=["AverageHit", "ChaosResist"])["values"]
    assert after["ChaosResist"] == before["ChaosResist"] + 25
    assert after["AverageHit"] > before["AverageHit"] * 1.05


def test_the_purposeful_harbinger_model_scales_with_heralds(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    engine.call("skills_add_group", gems=["Clarity"])
    engine.call("skills_add_group", gems=["Herald of Ice"])
    hints = engine.call("data_coverage", scope="all", query="Purposeful Harbinger", limit=10)["findings"]
    custom_mod = hints[0]["model"]["customMod"]
    regen = [engine.call("calc_stats", stats=["ManaRegen"])["values"]["ManaRegen"]]
    engine.call("config_custom_mods", text=custom_mod)
    regen.append(engine.call("calc_stats", stats=["ManaRegen"])["values"]["ManaRegen"])
    engine.call("skills_add_group", gems=["Herald of Ash"])
    regen.append(engine.call("calc_stats", stats=["ManaRegen"])["values"]["ManaRegen"])
    assert regen[0] < regen[1] < regen[2]


def test_the_blood_price_model_counts_the_reserved_enemy_life(engine):
    engine.call("build_new", className="Witch", level=90)
    engine.call("skills_add_group", gems=["Fireball"], setMain=True)
    hints = engine.call("data_coverage", scope="all", query="Blood Price", limit=10)["findings"]
    models = [h["model"] for h in hints if h["line"].endswith("of Life Reserved")]
    assert models and all(m.get("customMod") == RESERVED_ENEMY_LIFE and "outsideCalc" not in m for m in models)
    before = engine.call("calc_stats", stats=["CombinedDPS"])["values"]["CombinedDPS"]
    engine.call("config_custom_mods", text=RESERVED_ENEMY_LIFE)
    after = engine.call("calc_stats", stats=["CombinedDPS"])["values"]["CombinedDPS"]
    assert before > 0 and after == pytest.approx(before * 100 / 92)


def test_the_arrows_fork_model_makes_the_bow_skill_fork(engine):
    build(engine, "bow")
    engine.call("items_equip_unique", name="Rigwald's Quills")
    findings = engine.call("data_coverage", scope="build", query="Arrows Fork", limit=10)["findings"]
    models = [f["model"] for f in findings if f["line"] == "Arrows Fork"]
    assert models and models[0]["customMod"] == "Projectiles from Attacks Fork" and "outsideCalc" not in models[0]
    assert "ForkCountMax" not in engine.call("calc_stats", stats=["ForkCountMax"])["values"]
    engine.call("config_custom_mods", text=models[0]["customMod"])
    assert engine.call("calc_stats", stats=["ForkCountMax"])["values"]["ForkCountMax"] == 1


def test_a_suggested_model_changes_the_numbers(engine):
    build(engine, "melee")
    before = engine.call("build_info")
    result = engine.call("config_set", values={"conditionEnemyCrushed": True})
    assert result["warnings"] == []
    after = engine.call("build_info")
    assert after != before
    assert any(change for change in result.get("statChanges", []))
