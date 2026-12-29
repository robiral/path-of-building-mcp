"""Calculation insight, optimisation, game-data lookup, poedb and mechanics-guide tools."""

from __future__ import annotations

import inspect
import re
from functools import cache
from typing import Annotated, Any

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field, ValidationError

from . import knowledge
from .app import run_text, server, to_text
from .poedb import PoeDB
from .toolset_items_extra import _party_source
from .toolset_prices import _threaded

Actor = Annotated[str, Field(description="'player' or 'minion'")]

WHAT_IF_TOOLS = {
    "allocate_passives": "tree_allocate",
    "deallocate_passives": "tree_deallocate",
    "set_mastery": "tree_set_mastery",
    "reset_tree": "tree_reset",
    "import_tree_url": "tree_import_url",
    "equip_item": "items_equip",
    "equip_unique": "items_equip_unique",
    "craft_rare": "items_craft_rare",
    "remove_item": "items_remove",
    "set_flask_active": "items_set_active",
    "add_skill_group": "skills_add_group",
    "add_spectre": "skills_add_spectre",
    "update_skill_group": "skills_update_group",
    "remove_skill_group": "skills_remove_group",
    "set_main_skill": "skills_set_main",
    "set_config": "config_set",
    "custom_mods": "config_custom_mods",
    "set_character": "build_set_character",
    "loadouts": "build_set_loadout",
    "set_tattoo": "tree_set_tattoo",
    "minion_item_set": "items_minion_set",
    "equip_viscera": "viscera_equip",
    "modify_item": "items_modify",
    "weapon_swap": "items_weapon_swap",
    "party_buffs": "party_buffs",
}
ARG_OVERRIDES = {
    "include_in_full_dps": "includeInFullDPS",
    "node_type": "type",
    "item_id": "id",
    "extra_mods": "text",
    "pantheon_major": "pantheonMajorGod",
    "pantheon_minor": "pantheonMinorGod",
}

_poedb = PoeDB()


# WHY: extraMods is the established example of a misspelt what_if key (tests/test_mcp_cli_hardening.py, pinned by
# .rehab/defects/mcp-what-if-unknown-args.json), so its natural camelCase spelling stays an error.
REJECTED_ALIASES = frozenset({"extraMods"})


def _natural_camel(name: str) -> str:
    return re.sub(r"_([a-z])", lambda m: m.group(1).upper(), name)


def _camel(name: str) -> str:
    return ARG_OVERRIDES.get(name) or _natural_camel(name)


@cache
def what_if_params(tool: str) -> tuple[str, ...]:
    """Parameter names of a registered tool; ``what_if`` accepts each in snake_case or camelCase."""
    registered = server._tool_manager.get_tool(tool)
    if registered is None:
        raise ToolError(f"'{tool}' is not a registered tool")
    return tuple(inspect.signature(registered.fn).parameters)


@cache
def what_if_keys(tool: str) -> dict[str, str]:
    """Argument key ``what_if`` accepts for a tool -> engine argument name: each parameter in snake_case, as the
    engine's key and in natural camelCase (``item_id``, ``id`` or ``itemId``)."""
    keys: dict[str, str] = {}
    for param in what_if_params(tool):
        for key in (param, _camel(param), _natural_camel(param)):
            if key not in REJECTED_ALIASES:
                keys.setdefault(key, _camel(param))
    return keys


def _what_if_operation(index: int, op: Any) -> dict[str, Any]:
    if not isinstance(op, dict):
        raise ToolError(f"Operation {index}: expected {{'tool': name, 'args': {{...}}}}")
    tool = op.get("tool") or op.get("method")
    method = WHAT_IF_TOOLS.get(str(tool))
    if not method:
        raise ToolError(f"Operation {index}: '{tool}' is not allowed. Allowed: {', '.join(sorted(WHAT_IF_TOOLS))}")
    given = op.get("args", {})
    if not isinstance(given, dict):
        raise ToolError(f"Operation {index}: 'args' must be an object of {tool} arguments")
    keys = what_if_keys(str(tool))
    unknown = sorted(str(key) for key in given if key not in keys)
    if unknown:
        allowed = ", ".join(what_if_params(str(tool)))
        raise ToolError(f"Operation {index}: {tool} has no argument {', '.join(map(repr, unknown))}. Allowed: {allowed}")
    params = {_camel(name): name for name in what_if_params(tool)}
    arguments = {params[keys[k]]: v for k, v in given.items()}
    registered = server._tool_manager.get_tool(tool)
    try:
        validated = registered.fn_metadata.validate_arguments(arguments)
    except ValidationError as exc:
        raise ToolError(f"Operation {index}: invalid arguments for {tool}: {exc}") from exc
    if tool == "weapon_swap":
        arguments = validated
    return {"method": method, "args": {_camel(k): validated[k] for k in arguments if validated[k] is not None}}


@server.tool()
async def get_stats(
    stats: Annotated[list[str] | None, Field(description="Exact calc output keys, e.g. ['Life', 'TotalDPS', 'FireResist', 'MainHand.Accuracy']")] = None,
    query: Annotated[str | None, Field(description="List every output key containing these words, e.g. 'ignite', 'block', 'leech'")] = None,
    actor: Actor = "player",
    limit: Annotated[int, Field(ge=1, le=1000)] = 150,
) -> str:
    """Raw calculated values. With no arguments returns PoB's formatted sidebar plus warnings."""
    return await run_text("calc_stats", stats=stats, query=query, actor=actor, limit=limit)


@server.tool()
async def explain_stat(
    stat: Annotated[str, Field(description="Output key or sidebar label: 'Life', 'TotalDPS', 'CritChance', 'Armour', 'FireResist', 'IgniteDPS', 'EnergyShield', 'Speed', 'TotalEHP'...")],
    actor: Actor = "player",
    mod_names: Annotated[list[str] | None, Field(description="Extra modifier names to tabulate alongside the breakdown")] = None,
    max_rows: Annotated[int, Field(ge=1, le=500)] = 80,
) -> str:
    """PoB's own step-by-step calculation for a stat (the hover breakdown): formula lines plus tables of every contributing modifier and its source.
    'check' says whether the shown math reproduces the value (and how: shown total, table total, modifier totals, PoB formula)."""
    return await run_text("calc_breakdown", stat=stat, actor=actor, modNames=mod_names, maxRows=max_rows)


@server.tool()
async def calc_sections(
    section: Annotated[str | None, Field(description="Calcs tab section id or subsection label, e.g. 'HitDamage', 'Speed', 'Crit', 'Life', 'Resist', 'Armour', 'DamageAvoidance', 'DamageTaken', 'Effective \"Health\" Pool', 'EleAilments', 'Charges'")] = None,
    row: Annotated[str | None, Field(description="Row label to find (e.g. 'Total Increased', 'Crit Chance', 'Effective DPS Mod'); searches all sections when section is omitted")] = None,
    column: Annotated[str | int | None, Field(description="Column header (e.g. 'Lightning') or 1-based index; with row, returns that cell's full breakdown")] = None,
    breakdown: Annotated[bool, Field(description="With row: return the breakdown of the row's first visible cell")] = False,
    actor: Actor = "player",
    detail: Annotated[bool, Field(description="Include each cell's breakdown keys and modifier names")] = False,
    include_hidden: Annotated[bool, Field(description="Also list sections PoB hides for this skill")] = False,
    max_rows: Annotated[int, Field(ge=1, le=500)] = 80,
) -> str:
    """PoB's complete Calcs tab: every section/row/value it shows (damage per type, conversion, speed, crit, ailments, leech, attributes, pools, resists, mitigation, avoidance, EHP, max hit, degens) and the hover breakdown of any cell.
    A cell breakdown carries 'check': whether its math reproduces the cell's number."""
    return await run_text(
        "calc_sections", section=section, row=row, column=column, breakdown=breakdown or None, actor=actor,
        detail=detail or None, includeHidden=include_hidden or None, maxRows=max_rows,
    )


@server.tool()
async def mod_sources(
    mod_name: Annotated[list[str], Field(description="Internal modifier names, e.g. ['Damage'], ['Life'], ['CritChance'], ['LightningDamage', 'ElementalDamage'], ['Speed']")],
    mod_type: Annotated[str | None, Field(description="BASE, INC, MORE, FLAG, OVERRIDE (default all)")] = None,
    actor: Actor = "player",
    enemy: Annotated[bool, Field(description="Inspect modifiers applied to the enemy (curses, exposure, etc.)")] = False,
    use_skill_config: Annotated[bool, Field(description="Evaluate with the main skill's flags (spell/attack/projectile...) so conditional mods resolve")] = True,
    max_rows: Annotated[int, Field(ge=1, le=500)] = 120,
) -> str:
    """Every modifier to the named stat(s) with value, type, conditions and source (item, passive, gem, config), plus BASE/INC/MORE totals."""
    return await run_text(
        "calc_mod_sources",
        modName=mod_name,
        modType=mod_type,
        actor=actor,
        enemy=enemy or None,
        useSkillConfig=use_skill_config,
        maxRows=max_rows,
    )


@server.tool()
async def parse_mod(text: Annotated[str, Field(description="One or more modifier lines (item or passive wording)")]) -> str:
    """How PoB's parser understands each line: internal mods (name/type/value/flags/conditions) and any unsupported part."""
    return await run_text("calc_parse_mod", text=text)


@server.tool()
async def what_if(
    operations: Annotated[
        list[dict[str, Any]],
        Field(description="Ordered list of {'tool': <mutating tool name>, 'args': {...same args as that tool}}, e.g. [{'tool':'allocate_passives','args':{'nodes':['Arcane Potency']}}, {'tool':'set_config','args':{'values':{'usePowerCharges':true}}}]"),
    ],
    keep: Annotated[bool, Field(description="Keep the changes instead of reverting")] = False,
    limit: Annotated[int, Field(ge=1, le=300)] = 60,
) -> str:
    """Apply several changes, report the combined stat changes and resulting sidebar, then revert (unless keep=true)."""
    converted = [_what_if_operation(i, op) for i, op in enumerate(operations, 1)]
    for op in converted:
        if op["method"] == "party_buffs" and "source" in op["args"]:
            source = str(op["args"].pop("source"))
            op["args"].update(await _party_source(source) if source.strip() else {})
    return await run_text("calc_what_if", operations=converted, keep=keep or None, limit=limit)


@server.tool()
async def rank_passives(
    stat: Annotated[str, Field(description="Stat to optimise: FullDPS, CombinedDPS, TotalDPS, AverageDamage, Speed, TotalDot, IgniteDPS, PoisonDPS, BleedDPS, Life, EnergyShield, Mana, Armour, Evasion, TotalEHP, PhysicalMaximumHitTaken, SecondMinimalMaximumHitTaken, TotalDotDPS, FullDotDPS, Str/Dex/Int, BlockChance, SpellSuppressionChance or any output key")] = "CombinedDPS",
    mode: Annotated[str, Field(description="'add' ranks unallocated nodes; 'remove' finds the least valuable allocated nodes")] = "add",
    max_distance: Annotated[int, Field(ge=1, le=30, description="Only nodes within this many points")] = 10,
    node_types: Annotated[list[str] | None, Field(description="Restrict to Normal, Notable, Keystone, Mastery, Socket")] = None,
    query: Annotated[str | None, Field(description="Only nodes whose name/stats contain these words")] = None,
    include_masteries: bool = True,
    sort_by: Annotated[str, Field(description="perPoint (default), gain or pathGain")] = "perPoint",
    limit: Annotated[int, Field(ge=1, le=100)] = 20,
    time_limit_seconds: Annotated[float, Field(ge=1, le=300)] = 45,
) -> str:
    """PoB's node power calculation: the stat gain from each candidate passive (and its whole path), per point spent."""
    return await run_text(
        "calc_rank_passives",
        stat=stat,
        mode=mode,
        maxDistance=max_distance,
        types=node_types,
        query=query,
        includeMasteries=include_masteries,
        sortBy=sort_by,
        limit=limit,
        timeLimitSeconds=time_limit_seconds,
    )


@server.tool()
async def compare_items(
    candidates: Annotated[
        list[dict[str, Any]],
        Field(description="Items to try: {'text': item text} or {'unique': name, 'variant': n}; each may set its own 'slot'"),
    ],
    slot: Annotated[str | None, Field(description="Slot to test them in (auto-picked per item if omitted)")] = None,
    stat: Annotated[str | None, Field(description="Sort by the change in this stat (e.g. 'CombinedDPS', 'Life')")] = None,
    limit: Annotated[int, Field(ge=1, le=100)] = 25,
    stats: Annotated[list[str] | None, Field(description="Several stats to report (e.g. ['CombinedDPS', 'TotalEHP']); with more than one, rows sort by the sum of their percent changes")] = None,
) -> str:
    """Compare candidate items against what is equipped, without changing the build: stat changes for each.
    A flask tried in an inactive flask slot is calculated as active."""
    return await run_text("calc_compare_items", candidates=candidates, slot=slot, stat=stat, stats=stats, limit=limit)


@server.tool()
async def search_uniques(
    query: Annotated[str | None, Field(description="Words in the name/base (or in the mods with search_mods_text)")] = None,
    item_type: Annotated[str | None, Field(description="Item type, e.g. 'Body Armour', 'Ring', 'Jewel', 'Bow'")] = None,
    search_mods_text: bool = False,
    detail: Annotated[bool, Field(description="Include full item text and variants")] = False,
    limit: Annotated[int, Field(ge=1, le=200)] = 30,
) -> str:
    """Search PoB's unique item database."""
    return await run_text("data_search_uniques", query=query, type=item_type, searchMods=search_mods_text or None, detail=detail or None, limit=limit)


@server.tool()
async def search_bases(
    query: Annotated[str | None, Field(description="Words in the base name/type/implicit")] = None,
    item_type: Annotated[str | None, Field(description="Item type, e.g. 'Body Armour', 'Two Handed Sword', 'Amulet'")] = None,
    detail: Annotated[bool, Field(description="Include implicits, requirements, armour/weapon stats, tags")] = False,
    limit: Annotated[int, Field(ge=1, le=200)] = 30,
) -> str:
    """Search item base types (highest level first)."""
    return await run_text("data_search_bases", query=query, type=item_type, detail=detail or None, limit=limit)


@server.tool()
async def search_mods(
    base: Annotated[str, Field(description="Item base name, e.g. 'Vaal Regalia', 'Two-Stone Ring', 'Cobalt Jewel'")],
    query: Annotated[str | None, Field(description="Words in the mod text/group")] = None,
    source: Annotated[str, Field(description="natural (prefix/suffix pool), crafted (bench), essence or veiled")] = "natural",
    affix_type: Annotated[str | None, Field(description="Prefix or Suffix")] = None,
    influences: Annotated[list[str] | None, Field(description="Influences on the item: Shaper, Elder, Crusader, Redeemer, Hunter, Warlord")] = None,
    cluster: Annotated[str | None, Field(description="Cluster jewel bases (required there): the enchant, e.g. 'Fire Damage'")] = None,
    limit: Annotated[int, Field(ge=1, le=300)] = 60,
) -> str:
    """Mods that can appear on a base, with tier ranges, item level requirements and spawn weights. Use to write realistic
    rare items. On a cluster jewel the notables listed are the ones that roll with its 'cluster' enchant."""
    return await run_text(
        "data_search_mods", base=base, query=query, source=source, affixType=affix_type, influences=influences,
        cluster=cluster, limit=limit,
    )


@server.tool()
async def search_enchantments(
    slot: Annotated[str, Field(description="Helmet, Boots, Gloves, Belt, Body Armour, Weapon or Flask")] = "Helmet",
    query: str | None = None,
    limit: Annotated[int, Field(ge=1, le=200)] = 40,
) -> str:
    """Lab and other enchantments available for a slot."""
    return await run_text("data_search_enchantments", slot=slot, query=query, limit=limit)


@server.tool()
async def search_anoints(
    query: Annotated[str | None, Field(description="Words in the notable's name or stats")] = None,
    limit: Annotated[int, Field(ge=1, le=200)] = 30,
) -> str:
    """Notables that can be anointed on an amulet, with the oil recipe. Add 'Allocates <Notable>' as an amulet mod line."""
    return await run_text("data_search_anoints", query=query, limit=limit)


@server.tool()
async def unsupported_mechanics(
    query: Annotated[str | None, Field(description="Words in the node/item name or the stat line, e.g. 'Headhunter', 'power charge'")] = None,
    scope: Annotated[
        str, Field(description="build (allocated nodes and equipped items), all, tree (every passive, ascendancy and mastery), uniques or gems")
    ] = "all",
    limit: Annotated[int, Field(ge=1, le=300)] = 50,
) -> str:
    """Passive, ascendancy, mastery, unique-item and gem stat lines PoB does not calculate, with coverage percentages.
    Each finding's 'model' suggests a set_config or custom_mods approximation, or says why it is outside PoB's
    calculations; scope='build' adds 'estimate' values worked out from the build. guide('workflow') explains each field."""
    return await run_text("data_coverage", query=query, scope=scope, limit=limit)


@server.tool()
async def poedb_search(
    query: Annotated[str, Field(description="Name of a gem, item, passive, mod, mechanic, monster, boss...; '' with category lists that category")] = "",
    category: Annotated[str | None, Field(description="Filter by poedb category label, e.g. 'Passive', 'Gem', 'Unique', 'Wiki'")] = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 15,
) -> str:
    """Find pages on poedb.tw (current game data). Follow up with poedb_page."""
    results = await _threaded(_poedb.search, query, category, limit, pass_tool_errors=False)
    return to_text({"results": results})


@server.tool()
async def poedb_page(
    page: Annotated[str, Field(description="Page slug from poedb_search (e.g. 'Arc', 'Elemental_Overload') or a poedb.tw URL")],
    find: Annotated[str | None, Field(description="Jump to the first occurrence of this text")] = None,
    offset: Annotated[int, Field(ge=0)] = 0,
    max_chars: Annotated[int, Field(ge=500, le=40000)] = 12000,
) -> str:
    """Read a poedb.tw page as plain text (tables flattened with '|'). Page through long pages with offset/nextOffset."""
    result = await _threaded(_poedb.page, page, offset, max_chars, find, pass_tool_errors=False)
    return to_text(result)


@server.tool()
async def guide(
    topic: Annotated[str | None, Field(description="Guide topic; omit to list topics")] = None,
) -> str:
    """Path of Exile / Path of Building guides: mechanics from PoB's calculation code (workflow, damage, defences,
    ailments, buffs, items, skills, tree, config, modifiers) and game context for planning (archetypes, progression,
    economy, endgame, improve, layering, triggers, minions, scaling, covens, gear, crafting, bossing, stacking)."""
    if not topic:
        return to_text({"topics": knowledge.topics()})
    text = knowledge.read(topic)
    if text is None:
        raise ToolError(f"Unknown topic '{topic}'. Topics: {', '.join(t['topic'] for t in knowledge.topics())}")
    return text
