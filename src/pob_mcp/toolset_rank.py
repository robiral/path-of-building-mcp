"""PoB-backed rankers for masteries, anoints, aura/curse/guard gems, cluster notables, uniques, pantheons and tattoos."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from .app import run_text, server

Stat = Annotated[str, Field(description="Stat to optimise, as in rank_passives: CombinedDPS, FullDPS, TotalEHP, Life, EnergyShield, PhysicalMaximumHitTaken, ...")]
Limit = Annotated[int, Field(ge=1, le=100)]
Seconds = Annotated[float, Field(ge=1, le=300)]


@server.tool()
async def rank_masteries(stat: Stat = "CombinedDPS", limit: Limit = 15, time_limit_seconds: Seconds = 45) -> str:
    """Rank every other effect of each allocated mastery by the stat change of swapping to it (options another mastery
    already uses are skipped). Apply the best with set_mastery(node, effect)."""
    return await run_text("calc_rank_masteries", stat=stat, limit=limit, timeLimitSeconds=time_limit_seconds)


@server.tool()
async def rank_anoints(
    stat: Stat = "CombinedDPS",
    limit: Limit = 15,
    query: Annotated[str | None, Field(description="Only notables whose name or stats contain these words")] = None,
    time_limit_seconds: Seconds = 45,
) -> str:
    """Rank anointable notables: a fast screen allocates each on top of the build, then the best 3*limit are recalculated
    on the equipped amulet in place of its current anoint (exact=true). Returns the oils and the amulet line."""
    return await run_text("calc_rank_anoints", stat=stat, limit=limit, query=query, timeLimitSeconds=time_limit_seconds)


@server.tool()
async def rank_gems(
    kind: Annotated[str, Field(description="aura, herald, curse, guard or warcry")] = "aura",
    stat: Stat = "CombinedDPS",
    limit: Limit = 15,
    query: Annotated[str | None, Field(description="Only gems whose name contains these words")] = None,
    level: Annotated[int | None, Field(ge=1, le=40, description="Gem level (default: each gem's max natural level)")] = None,
    quality: Annotated[int, Field(ge=0, le=23)] = 20,
    time_limit_seconds: Seconds = 45,
) -> str:
    """Rank auras, heralds, curses, guards or warcries the build does not use by the stat change of adding each in its
    own group. 'fits' says whether mana and life stay unreserved-positive; curse results show the curse limit."""
    return await run_text(
        "calc_rank_gems", kind=kind, stat=stat, limit=limit, query=query, level=level, quality=quality,
        timeLimitSeconds=time_limit_seconds,
    )


@server.tool()
async def rank_cluster_notables(
    stat: Stat = "CombinedDPS",
    limit: Limit = 15,
    size: Annotated[str | None, Field(description="Large, Medium or Small: only notables that roll on that cluster jewel size")] = None,
    query: Annotated[str | None, Field(description="Only notables whose name or stats contain these words")] = None,
    time_limit_seconds: Seconds = 45,
) -> str:
    """Rank cluster jewel notables by the stat change of allocating each, with the jewel sizes and enchants it rolls on."""
    return await run_text(
        "calc_rank_cluster_notables", stat=stat, limit=limit, size=size, query=query, timeLimitSeconds=time_limit_seconds,
    )


@server.tool()
async def rank_uniques(
    slot: Annotated[str, Field(description="Slot to fill, e.g. 'Body Armour', 'Ring 1', 'Flask 2' or an allocated 'Jewel <id>'")],
    stat: Stat = "CombinedDPS",
    limit: Limit = 15,
    query: Annotated[str | None, Field(description="Only uniques whose name contains these words")] = None,
    time_limit_seconds: Seconds = 45,
) -> str:
    """Rank the uniques that fit a slot (current variants, usable at the character's level) by the stat change of wearing
    each instead of what the slot holds. Tree-changing jewels (timeless, clusters, Thread of Hope) are left out."""
    return await run_text("calc_rank_uniques", slot=slot, stat=stat, limit=limit, query=query, timeLimitSeconds=time_limit_seconds)


@server.tool()
async def rank_pantheons(stat: Stat = "TotalEHP") -> str:
    """Rank every major and minor pantheon god (all souls upgraded) by the stat change of choosing it, with the number
    of soul lines PoB does not calculate. Apply with set_character(pantheon_major=..., pantheon_minor=...)."""
    return await run_text("calc_rank_pantheons", stat=stat)


@server.tool()
async def rank_tattoos(
    node: Annotated[str | int | None, Field(description="Only this allocated node (name or id); default every allocated small or mastery node")] = None,
    kind: Annotated[str | None, Field(description="'tattoo' or 'runegraft' (default both)")] = None,
    stat: Stat = "CombinedDPS",
    limit: Limit = 15,
    time_limit_seconds: Seconds = 45,
) -> str:
    """Rank tattoos and runegrafts by the stat change of putting each on its best allocated target node, following PoB's
    target rules (node type, attribute, linked nodes; no legacy tattoos)."""
    return await run_text(
        "calc_rank_tattoos", node=node, kind=kind, stat=stat, limit=limit, timeLimitSeconds=time_limit_seconds,
    )
