"""Passive tree and item tools."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from .app import run_text, server

NodeRef = Annotated[str, Field(description="Node name (e.g. 'Elemental Overload') or numeric node id")]
ItemSockets = Annotated[str | None, Field(description="Sockets with R/G/B/W/A letters, '-' links and spaces between groups, e.g. 'R-R-G-B B'")]
Eldritch = Annotated[
    list[str] | None,
    Field(description="Eldritch implicits on helmets, body armours, gloves and boots: 'exarch: words' and/or 'eater: words'; a grade 1-6 may follow the name ('eater 5: life'), 6 = Exceptional by default"),
]
CorruptedImplicits = Annotated[list[str] | None, Field(description="Corrupted implicits in words (1-2; Vestigial lines are kept); marks the item Corrupted")]


@server.tool()
async def search_passives(
    query: Annotated[str | None, Field(description="Words that must all appear in the node name or stats, e.g. 'lightning damage'")] = None,
    node_type: Annotated[str | None, Field(description="normal, notable, keystone, mastery, socket or ascendancy")] = None,
    ascendancy: Annotated[str | None, Field(description="Restrict to one ascendancy's nodes")] = None,
    allocated: Annotated[bool | None, Field(description="true = only allocated, false = only unallocated")] = None,
    include_ascendancy: Annotated[bool, Field(description="Include ascendancy nodes in a general search")] = False,
    limit: Annotated[int, Field(ge=1, le=200)] = 25,
) -> str:
    """Search the passive tree. Results include id, type, stats and pointsToAllocate (path cost from the current tree)."""
    return await run_text(
        "tree_search",
        query=query,
        type=node_type,
        ascendancy=ascendancy,
        allocated=allocated,
        includeAscendancy=include_ascendancy or None,
        limit=limit,
    )


@server.tool()
async def passive_info(node: NodeRef, prefer_allocated: bool = False) -> str:
    """Full detail for one passive: stats, reminder text, links, path from the tree, what removing it would also remove, mastery options, jewel socket contents, and conqueredBy (timeless jewel conqueror and seed) when a jewel transforms it."""
    return await run_text("tree_node", node=node, preferAllocated=prefer_allocated or None)


@server.tool()
async def allocate_passives(
    nodes: Annotated[list[Any], Field(description="Node names/ids; for masteries use {'node': name_or_id, 'effect': effect id or text}")],
    mastery_effects: Annotated[dict[str, Any] | None, Field(description="Optional map of mastery node name/id -> effect id or text")] = None,
) -> str:
    """Allocate passives, automatically allocating the shortest path to each. Returns points spent and stat changes."""
    return await run_text("tree_allocate", nodes=nodes, masteryEffects=mastery_effects)


@server.tool()
async def deallocate_passives(nodes: Annotated[list[str], Field(description="Allocated node names/ids")]) -> str:
    """Remove passives (and any nodes that would become disconnected). Returns stat changes."""
    return await run_text("tree_deallocate", nodes=nodes)


@server.tool()
async def set_mastery(node: NodeRef, effect: Annotated[str, Field(description="Mastery effect id or words from its text")]) -> str:
    """Choose (or change) the effect of a mastery node, allocating it if needed. Runegrafted masteries refuse; use set_tattoo."""
    return await run_text("tree_set_mastery", node=node, effect=effect)


@server.tool()
async def allocated_passives(detail: Annotated[bool, Field(description="Include stats for small passives too")] = False) -> str:
    """List allocated keystones, notables, masteries, sockets, ascendancy nodes and small passives, with point totals, plus grantedByItems (passives anoints and Forbidden jewel pairs grant),
    'overrides' (tattoos and runegrafts on the tree) and 'tattooCount' (counted against the 50 cap; runegrafts excluded)."""
    return await run_text("tree_allocated", detail=detail or None)


@server.tool()
async def reset_tree(keep_ascendancy: bool = True) -> str:
    """Deallocate every passive (optionally keeping the ascendancy class)."""
    return await run_text("tree_reset", keepAscendancy=keep_ascendancy)


@server.tool()
async def export_tree_url() -> str:
    """Official pathofexile.com passive tree URL for the current tree."""
    return await run_text("tree_export_url")


@server.tool()
async def import_tree_url(url: Annotated[str, Field(description="pathofexile.com/passive-skill-tree/... or poeplanner-style tree URL")]) -> str:
    """Replace the current passive tree with one decoded from a tree URL (jewels are kept)."""
    return await run_text("tree_import_url", url=url)


@server.tool()
async def search_tattoos(
    node: Annotated[str | None, Field(description="Only tattoos that fit this passive (name or id)")] = None,
    query: Annotated[str | None, Field(description="Words in the tattoo name or stats")] = None,
    kind: Annotated[str | None, Field(description="tattoo, runegraft or ascendancy")] = None,
    include_legacy: Annotated[bool, Field(description="Include tattoos no longer obtainable")] = False,
    limit: Annotated[int, Field(ge=1, le=200)] = 30,
) -> str:
    """Search tattoos and runegrafts (mastery replacements) with their target node type and stats, filtered as PoB's tree tab does."""
    return await run_text("tree_search_tattoos", node=node, query=query, kind=kind, includeLegacy=include_legacy or None, limit=limit)


@server.tool()
async def set_tattoo(
    node: NodeRef,
    tattoo: Annotated[str, Field(description="Tattoo or runegraft name or id from search_tattoos; '' removes the node's tattoo")],
) -> str:
    """Tattoo a passive (or runegraft a mastery). Enforces the 50-tattoo cap (runegrafts excluded), 'Limited to N' lines and
    one Ascendancy tattoo. Returns stat changes and the tree's overrides."""
    return await run_text("tree_set_tattoo", node=node, tattoo=tattoo)


@server.tool()
async def equip_item(
    text: Annotated[str, Field(description="Item in PoB/in-game copy format: 'Rarity: Rare', name, base type, then mod lines (see guide 'items')")],
    slot: Annotated[str | None, Field(description="Slot such as 'Weapon 1', 'Body Armour', 'Ring 2', 'Flask 1', a jewel socket node, or 'auto-socket' (jewels: allocate the cheapest free socket); auto-picked if omitted")] = None,
) -> str:
    """Create an item from text and equip it. Lines PoB cannot calculate are flagged '[NOT SUPPORTED BY POB]';
    rare and magic items get 'craftCheck': whether their mods could exist on the base at its item level.
    Slots the build cannot use (Ring 3 without its modifier, Graft and Wickerman slots on other tree versions) are refused."""
    return await run_text("items_equip", text=text, slot=slot)


@server.tool()
async def equip_unique(
    name: Annotated[str, Field(description="Unique item name, e.g. 'Shavronne's Wrappings'")],
    slot: Annotated[str | None, Field(description="Target slot; auto-picked if omitted")] = None,
    variant: Annotated[str | None, Field(description="Variant number or label (default: current/latest)")] = None,
    extra_mods: Annotated[str | None, Field(description="Additional lines appended (e.g. corruption implicits, anoint 'Allocates X', enchant)")] = None,
    seed: Annotated[int | None, Field(description="Timeless jewel seed (Elegant Hubris: 2000-160000 in steps of 20)")] = None,
    conqueror: Annotated[str | None, Field(description="Timeless jewel conqueror, e.g. 'Cadiro' (picks the variant)")] = None,
    foulborn: Annotated[bool | list[str] | None, Field(description="true = every Foulborn mutation, or words picking the lines to mutate")] = None,
    vestigial: Annotated[str | None, Field(description="Vestigial implicit in words (unique armour pieces and shields)")] = None,
    anoint: Annotated[str | None, Field(description="Notable to anoint on an amulet, e.g. 'Whispers of Doom'")] = None,
    sockets: ItemSockets = None,
    corrupted_implicits: CorruptedImplicits = None,
) -> str:
    """Equip a unique from PoB's database (rolls default to the middle of each range), optionally with a timeless seed,
    Foulborn mutations, a Vestigial implicit, anoint, sockets or corrupted implicits ('applied' lists what was set).
    slot='auto-socket' places a jewel in the cheapest free socket."""
    return await run_text(
        "items_equip_unique", name=name, slot=slot, variant=variant, text=extra_mods, seed=seed, conqueror=conqueror,
        foulborn=foulborn, vestigial=vestigial, anoint=anoint, sockets=sockets, corruptedImplicits=corrupted_implicits,
    )


@server.tool()
async def craft_rare(
    base: Annotated[str, Field(description="Item base, e.g. 'Vaal Regalia', 'Two-Stone Ring', 'Cobalt Jewel' (search_bases)")],
    mods: Annotated[list[str], Field(description="One request per mod, in words or mod text: 'maximum Life', '+40% to Fire Resistance' (a number picks the tier and roll that reach it), 'crafted: Cold Resistance', 'essence: ...', 'veiled: ...', 'beastcraft: Aspect of the Cat'")],
    item_level: Annotated[int, Field(ge=1, le=100, description="Item level; tiers above it are not used (86 unlocks the top tiers)")] = 84,
    influences: Annotated[list[str] | None, Field(description="Shaper, Elder, Crusader, Redeemer, Hunter, Warlord")] = None,
    roll: Annotated[float, Field(ge=0, le=1, description="Where in each tier's range requests without a number roll (0 = min, 1 = max)")] = 0.5,
    tier: Annotated[int, Field(ge=1, le=30, description="1 = best tier at the item level, 2 = the one below, ...")] = 1,
    rarity: Annotated[str, Field(description="rare, or magic: one prefix and one suffix (the only choice for flasks and tinctures)")] = "rare",
    quality: Annotated[int | None, Field(ge=0, le=30, description="Default 20 on weapons, armour and flasks")] = None,
    name: Annotated[str | None, Field(description="Item name")] = None,
    enchants: Annotated[list[str] | None, Field(description="Anoint or lab enchant lines, e.g. 'Allocates Constitution' (search_anoints, search_enchantments)")] = None,
    cluster: Annotated[str | None, Field(description="Cluster jewel bases: the enchant, e.g. 'Fire Damage'; notables then go in mods by name")] = None,
    passives: Annotated[int | None, Field(ge=2, le=12, description="Passives a cluster jewel adds (default: its minimum, 8/4/2)")] = None,
    equip: Annotated[bool, Field(description="Also equip it (returns statChanges)")] = False,
    slot: Annotated[str | None, Field(description="Slot when equipping; auto-picked if omitted; 'auto-socket' equips a jewel in the cheapest free socket")] = None,
    sockets: ItemSockets = None,
    eldritch: Eldritch = None,
    corrupted_implicits: CorruptedImplicits = None,
) -> str:
    """Write a rare (or magic item) that could exist from mod requests: each takes a real tier on the base within the
    item level, the 3 prefix / 3 suffix limits (2/2 on jewels, 1/1 magic), one mod per group, one essence mod and the bench-craft limit (adds
    'Can have up to 3 Crafted Modifiers' for a second craft). Returns the item text, each pick with its group, tier and
    alternatives, and the requests that did not fit with the reason; edit the text and pass it to equip_item if needed.
    Cluster jewels take 'cluster' and 'passives'; only notables that roll with that enchant are found."""
    return await run_text(
        "items_craft_rare", base=base, mods=mods, itemLevel=item_level, influences=influences, roll=roll, tier=tier,
        rarity=rarity, quality=quality, name=name, enchants=enchants, cluster=cluster, passives=passives, equip=equip or None,
        slot=slot, sockets=sockets, eldritch=eldritch, corruptedImplicits=corrupted_implicits,
    )


@server.tool()
async def rank_item_mods(
    slot: Annotated[str, Field(description="Slot whose item to improve, e.g. 'Body Armour', 'Ring 1', 'Jewel 26725'")],
    stat: Annotated[str, Field(description="Stat to optimise, as in rank_passives: CombinedDPS, FullDPS, TotalEHP, Life, ...")] = "CombinedDPS",
    base: Annotated[str | None, Field(description="Start from a blank rare of this base instead of the equipped rare")] = None,
    source: Annotated[str, Field(description="natural, crafted, essence or veiled")] = "natural",
    item_level: Annotated[int | None, Field(ge=1, le=100, description="Default: the item's own, else 84")] = None,
    influences: Annotated[list[str] | None, Field(description="Influences for a blank base")] = None,
    roll: Annotated[float, Field(ge=0, le=1, description="Roll inside each mod's best tier")] = 0.5,
    limit: Annotated[int, Field(ge=1, le=100)] = 20,
    time_limit_seconds: Annotated[float, Field(ge=1, le=300)] = 45,
) -> str:
    """Rank the mods a slot's rare could still get by how much each raises a stat: every mod family of the base (not
    already on the item) is added at its best tier and evaluated with PoB's calculator. Results carry 'fits' (a prefix
    or suffix of that kind is free) and a 'request' string to pass to craft_rare."""
    return await run_text(
        "items_rank_mods", slot=slot, stat=stat, base=base, source=source, itemLevel=item_level, influences=influences,
        roll=roll, limit=limit, timeLimitSeconds=time_limit_seconds,
    )


@server.tool()
async def list_items(
    detail: Annotated[bool, Field(description="Include full mods, defences, weapon DPS")] = False,
    include_empty: Annotated[bool, Field(description="Also list empty slots")] = False,
) -> str:
    """Equipped items by slot (with flask activation) and unequipped items in the build."""
    return await run_text("items_list", detail=detail or None, includeEmpty=include_empty or None)


@server.tool()
async def get_item(
    slot: Annotated[str | None, Field(description="Slot name")] = None,
    item_id: Annotated[int | None, Field(description="Item id from list_items")] = None,
) -> str:
    """Full detail of one item: mods with support flags, influences, sockets, defences, weapon DPS, raw text,
    and for rares and magic items the 'craftCheck' of whether their mods could exist on the base."""
    return await run_text("items_get", slot=slot, id=item_id)


@server.tool()
async def remove_item(
    slot: Annotated[str | None, Field(description="Slot to clear")] = None,
    item_id: Annotated[int | None, Field(description="Item id to delete")] = None,
    keep_in_inventory: Annotated[bool, Field(description="Unequip but keep the item in the build's item list")] = False,
) -> str:
    """Unequip or delete an item. Returns stat changes."""
    return await run_text("items_remove", slot=slot, id=item_id, keepInInventory=keep_in_inventory or None)


@server.tool()
async def set_flask_active(
    slot: Annotated[str, Field(description="'Flask 1'..'Flask 5' or a tincture slot")],
    active: bool = True,
) -> str:
    """Toggle whether a flask/tincture's effect is counted as active in calculations."""
    return await run_text("items_set_active", slot=slot, active=active)
