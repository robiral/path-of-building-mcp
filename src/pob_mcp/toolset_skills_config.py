"""Skill gem and configuration tools."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from .app import run_text, server

ImbuedSupport = Annotated[
    str | None,
    Field(
        description="3.27+ imbued support on the group's item slot, e.g. 'Added Fire Damage' ('' clears). Needs a slot; "
        "one per slot; not for groups granted by items; search_gems(kind='imbuable') lists candidates"
    ),
]

GemList = Annotated[
    list[Any],
    Field(
        description="Gem names, or objects {name, level, quality, enabled, count}. Level defaults to the gem's max natural level, quality to 20. "
        "Transfigured/Vaal/awakened gems use their full name (e.g. 'Arc of Surging', 'Awakened Added Lightning Damage')."
    ),
]


@server.tool()
async def list_skills() -> str:
    """Socket groups with gems, errors (e.g. unsupported combinations), active skills with their supports, parts, minions and which is the main skill."""
    return await run_text("skills_list")


@server.tool()
async def search_gems(
    query: Annotated[str | None, Field(description="Words in the gem name or tags, e.g. 'lightning projectile'")] = None,
    support: Annotated[bool | None, Field(description="true = supports only, false = actives only")] = None,
    tag: Annotated[str | None, Field(description="Gem tag such as 'spell', 'attack', 'minion', 'aura', 'curse'")] = None,
    kind: Annotated[str | None, Field(description="exceptional, transfigured, awakened, vaal, imbuable (supports that can be an imbued_support) or imbued_only (supports obtainable only as an imbued support)")] = None,
    limit: Annotated[int, Field(ge=1, le=200)] = 25,
    brief: Annotated[bool, Field(description="Names only")] = False,
) -> str:
    """Search skill and support gems (including transfigured variants); gems PoB hides from its gem list are skipped."""
    return await run_text(
        "skills_search_gems", query=query, support=support, tag=tag, kind=kind, limit=limit, brief=brief or None,
    )


@server.tool()
async def gem_info(
    name: str,
    level: Annotated[int | None, Field(ge=1, le=40)] = None,
    quality: Annotated[int | None, Field(ge=0, le=40)] = None,
) -> str:
    """The gem's full tooltip at a level/quality: tags, costs, cast/attack time, crit, damage effectiveness, stats and quality bonus."""
    return await run_text("skills_gem_info", name=name, level=level, quality=quality)


@server.tool()
async def add_skill_group(
    gems: GemList,
    slot: Annotated[str | None, Field(description="Item slot the gems are socketed in (e.g. 'Body Armour'); lets PoB apply that item's socketed-gem mods")] = None,
    label: str | None = None,
    enabled: bool = True,
    include_in_full_dps: Annotated[bool, Field(description="Count this group's skill in Full DPS")] = False,
    set_main: Annotated[bool, Field(description="Make this the main skill shown in the sidebar")] = False,
    imbued_support: ImbuedSupport = None,
) -> str:
    """Add a socket group (one active skill plus its supports, or several auras). Returns the new group index and stat changes,
    and 'warnings' when the imbued support supports none of the group's active skills."""
    return await run_text(
        "skills_add_group",
        gems=gems,
        slot=slot,
        label=label,
        enabled=enabled,
        includeInFullDPS=include_in_full_dps or None,
        setMain=set_main or None,
        imbuedSupport=imbued_support,
    )


@server.tool()
async def update_skill_group(
    index: Annotated[int, Field(description="Group index from list_skills")],
    gems: Annotated[list[Any] | None, Field(description="Replacement gem list (same format as add_skill_group)")] = None,
    slot: Annotated[str | None, Field(description="New slot ('' to clear)")] = None,
    label: str | None = None,
    enabled: bool | None = None,
    include_in_full_dps: bool | None = None,
    set_main: bool = False,
    imbued_support: ImbuedSupport = None,
) -> str:
    """Change an existing socket group's gems, slot, label, enabled state or imbued support. Minion item sets assigned
    to gems carry over; a slot change moves the group's imbued support with it."""
    return await run_text(
        "skills_update_group",
        index=index,
        gems=gems,
        slot=slot,
        label=label,
        enabled=enabled,
        includeInFullDPS=include_in_full_dps,
        setMain=set_main or None,
        imbuedSupport=imbued_support,
    )


@server.tool()
async def rank_supports(
    group: Annotated[int | None, Field(description="Socket group index from list_skills (default: the main skill's group)")] = None,
    stat: Annotated[str, Field(description="Stat to optimise, as in rank_passives: CombinedDPS, FullDPS, TotalDot, AverageDamage, ...")] = "CombinedDPS",
    replace: Annotated[str | None, Field(description="A gem in the group (name or position) to swap out, for groups that fill their item's sockets")] = None,
    query: Annotated[str | None, Field(description="Only supports whose name or tags contain these words")] = None,
    level: Annotated[int | None, Field(ge=1, le=40, description="Gem level (default: each gem's max natural level)")] = None,
    quality: Annotated[int, Field(ge=0, le=23)] = 20,
    include_legacy: bool = False,
    limit: Annotated[int, Field(ge=1, le=200)] = 20,
    time_limit_seconds: Annotated[float, Field(ge=1, le=300)] = 45,
) -> str:
    """Rank every support gem that can apply to a group's active skills by the stat change PoB calculates when it is
    added to the group (or swapped in for 'replace'), as PoB's gem list sorts by DPS. 'needsWeapon' marks supports the
    current weapon disables; 'sockets' is the group's item socket count."""
    return await run_text(
        "skills_rank_supports", group=group, stat=stat, replace=replace, query=query, level=level, quality=quality,
        includeLegacy=include_legacy or None, limit=limit, timeLimitSeconds=time_limit_seconds,
    )


@server.tool()
async def remove_skill_group(index: Annotated[int, Field(description="Group index from list_skills")]) -> str:
    """Delete a socket group."""
    return await run_text("skills_remove_group", index=index)


@server.tool()
async def set_main_skill(
    group: Annotated[int, Field(description="Socket group index")],
    skill: Annotated[str | None, Field(description="Active skill within the group (index or name) when it grants several")] = None,
    part: Annotated[str | None, Field(description="Skill part (index or name), e.g. 'All Projectiles'")] = None,
    stages: Annotated[int | None, Field(description="Stage count for stage-based skills")] = None,
    mines: Annotated[int | None, Field(description="Active mine count")] = None,
    minion: Annotated[str | None, Field(description="Minion for skills that summon a choice of minions: a name from list_skills' 'minions' (e.g. 'Summoned Skeleton Caster') or a PoB minion id")] = None,
    minion_skill: Annotated[str | None, Field(description="Which minion skill to calculate")] = None,
    minion_item_set: Annotated[str | None, Field(description="Item set (title or id) the minion wears, for skills such as Animate Guardian; see minion_item_set")] = None,
) -> str:
    """Choose the main skill (and part/stages/minion) that the sidebar stats are calculated for."""
    return await run_text(
        "skills_set_main",
        group=group,
        skill=skill,
        part=part,
        stages=stages,
        mines=mines,
        minion=minion,
        minionSkill=minion_skill,
        minionItemSet=minion_item_set,
    )


@server.tool()
async def add_spectre(name: Annotated[str, Field(description="Monster name from PoB's spectre list")]) -> str:
    """Add a monster to the build's spectre library so Raise Spectre can use it."""
    return await run_text("skills_add_spectre", name=name)


@server.tool()
async def full_dps() -> str:
    """PoB's Full DPS: per-skill DPS for every group flagged include_in_full_dps, and the combined total."""
    return await run_text("skills_full_dps")


@server.tool()
async def search_config(
    query: Annotated[str | None, Field(description="Words in the option name/label, e.g. 'power charges', 'shocked', 'boss'")] = None,
    section: Annotated[str | None, Field(description="General, Skill Options, Map Modifiers and Player Debuffs, When In Combat, For Effective DPS, Enemy Stats")] = None,
    only_relevant: Annotated[bool, Field(description="Only options that affect this build (as shown in PoB's Configuration tab)")] = False,
    only_set: Annotated[bool, Field(description="Only options changed from their defaults")] = False,
    detail: Annotated[bool, Field(description="Include tooltips")] = False,
    limit: Annotated[int, Field(ge=1, le=500)] = 60,
) -> str:
    """Search the Configuration tab: combat conditions, charges, buffs, enemy stats, bandit, pantheon. Shows current value, type, options, and whether it is relevant."""
    return await run_text(
        "config_search",
        query=query,
        section=section,
        onlyRelevant=only_relevant or None,
        onlySet=only_set or None,
        detail=detail or None,
        limit=limit,
    )


@server.tool()
async def set_config(
    values: Annotated[dict[str, Any], Field(description="Map of option var (or label) -> value. Checkboxes take true/false, counts take numbers, lists take a value or label; null resets to default.")],
) -> str:
    """Set configuration options. Warns when an option has no effect on the current build. Returns stat changes."""
    return await run_text("config_set", values=values)


@server.tool()
async def custom_mods(
    mode: Annotated[str | None, Field(description="list, add, replace, toggle, remove or clear (default: add when text is given, else list)")] = None,
    text: Annotated[str | None, Field(description="Modifier lines, one per line, in item-mod wording (e.g. '10% more Damage')")] = None,
    title: str | None = None,
    index: Annotated[int | None, Field(description="Block index for replace/toggle/remove")] = None,
    enabled: bool | None = None,
) -> str:
    """Manage custom modifier blocks (extra mods applied to the build, e.g. for buffs PoB does not model). Reports lines PoB cannot parse."""
    return await run_text("config_custom_mods", mode=mode, text=text, title=title, index=index, enabled=enabled)
