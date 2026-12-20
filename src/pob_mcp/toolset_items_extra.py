"""Item authoring, minion item set, weapon swap, viscera, jewel socket and party buff tools."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from . import codes
from .app import run_text, server
from .toolset_build import _xml_from_source
from .toolset_tree_items import CorruptedImplicits, Eldritch, ItemSockets

ItemSlot = Annotated[str | None, Field(description="Slot holding the item, e.g. 'Body Armour', 'Ring 1', 'Jewel 26725'")]


@server.tool()
async def minion_item_set(
    action: Annotated[str, Field(description="list, create, equip, unequip or assign")] = "list",
    name: Annotated[str | None, Field(description="Item set title or id (create: the new set's title)")] = None,
    group: Annotated[int | None, Field(description="Skill group index (list_skills) whose minion gems get the set: create and assign")] = None,
    item_text: Annotated[str | None, Field(description="Item in PoB/in-game copy format to put in the set: create and equip")] = None,
    unique: Annotated[str | None, Field(description="Unique name to put in the set instead of item_text, e.g. 'Kaom's Heart'")] = None,
    item_id: Annotated[int | None, Field(description="An item already in the build (list_items) to put in the set")] = None,
    slot: Annotated[str | None, Field(description="Slot in the set; auto-picked from the item if omitted (unequip: the slot to clear)")] = None,
    split_loadouts: Annotated[bool, Field(description="With one item set and several passive trees, give every tree its own copy of the player's gear so the loadouts survive")] = False,
) -> str:
    """Gear for minions that wear an item set (Animate Guardian): 'create' makes a new item set (with an optional first
    item) and, with group, assigns it to that group's minion gems; 'equip'/'unequip' change it without touching the
    player's gear; 'assign' points a group's minion gems at an existing set. Loadouts are kept: a lone player set
    is renamed to its tree's title, and several trees need split_loadouts."""
    return await run_text(
        "items_minion_set", action=action, name=name, group=group, itemText=item_text, unique=unique, itemId=item_id,
        slot=slot, splitLoadouts=split_loadouts or None,
    )


@server.tool()
async def weapon_swap(set: Annotated[int, Field(ge=1, le=2, description="1 = main weapons, 2 = swap weapons")] = 2) -> str:
    """Switch the active weapon set, as PoB's 'Swap' button does; gems socketed in the swap weapons apply while it is active."""
    return await run_text("items_weapon_swap", set=set)


@server.tool()
async def search_viscera(
    query: Annotated[str | None, Field(description="Words in the viscera name or stats, e.g. 'ignite'")] = None,
    slot: Annotated[str | None, Field(description="Head, Body, Arm or Leg")] = None,
    tier: Annotated[str | None, Field(description="normal or greater")] = None,
    limit: Annotated[int, Field(ge=1, le=200)] = 30,
) -> str:
    """Search 3.30 viscera (the Wickerman's Head, Body, Arm and Leg slots) with their stat ranges."""
    return await run_text("viscera_search", query=query, slot=slot, tier=tier, limit=limit)


@server.tool()
async def equip_viscera(
    name: Annotated[str, Field(description="Viscera name from search_viscera, e.g. 'Greater Primate Foot'")],
    slot: Annotated[str | None, Field(description="Head, Body, Arm or Leg (default: the viscera's own)")] = None,
    roll: Annotated[float, Field(ge=0, le=1, description="Where each stat rolls in its range (0 = min, 1 = max)")] = 0.5,
) -> str:
    """Equip a viscera in its Wickerman slot. Needs a 3.30 passive tree. Returns stat changes."""
    return await run_text("viscera_equip", name=name, slot=slot, roll=roll)


@server.tool()
async def modify_item(
    slot: ItemSlot = None,
    item_id: Annotated[int | None, Field(description="Item id from list_items, instead of slot")] = None,
    anoint: Annotated[str | None, Field(description="Notable to anoint, e.g. 'Whispers of Doom'")] = None,
    quality: Annotated[int | None, Field(ge=0, le=30)] = None,
    sockets: ItemSockets = None,
    eldritch: Eldritch = None,
    crafted_mod: Annotated[str | None, Field(description="A bench craft in words, e.g. 'Cold Resistance'")] = None,
    corrupted_implicits: CorruptedImplicits = None,
    foulborn: Annotated[bool | list[str] | None, Field(description="Uniques: true = every Foulborn mutation, or words picking the lines")] = None,
    seed: Annotated[int | None, Field(description="Timeless jewel seed")] = None,
    remove_lines: Annotated[list[str] | None, Field(description="Words matching enchant, implicit or explicit lines to delete")] = None,
    roll: Annotated[float, Field(ge=0, le=1, description="Roll for added mods")] = 0.5,
) -> str:
    """Change an item the build already holds, keeping its id and slot: anoint, quality, sockets, Eldritch or corrupted
    implicits, a bench craft, Foulborn mutations, a timeless seed or deleted lines. Corrupted and mirrored items
    accept only remove_lines. Returns the modified item, what was applied and stat changes."""
    return await run_text(
        "items_modify", slot=slot, id=item_id, anoint=anoint, quality=quality, sockets=sockets, eldritch=eldritch,
        craftedMod=crafted_mod, corruptedImplicits=corrupted_implicits, foulborn=foulborn, seed=seed,
        removeLines=remove_lines, roll=roll,
    )


@server.tool()
async def jewel_sockets(
    size: Annotated[str | None, Field(description="basic, small, medium, large (cluster sockets on the outer ring) or charm")] = None,
    include_unallocated: Annotated[bool, Field(description="Also list sockets not yet allocated, with the points to reach them")] = True,
) -> str:
    """Jewel sockets on the tree, cheapest first: slot name, allocation, points to allocate and the jewel in it.
    equip_item(slot='auto-socket') takes the first free one."""
    return await run_text("items_jewel_sockets", size=size, includeUnallocated=include_unallocated)


async def _party_source(source: str) -> dict[str, Any]:
    text = source.strip()
    try:
        xml, _ = await _xml_from_source(text)
    except ToolError:
        if codes.looks_like_xml(text) or codes.looks_like_url(text):
            raise
        return {"text": source}
    return {"xml": xml}


@server.tool()
async def party_buffs(
    source: Annotated[str | None, Field(description="A party member's build (code, build-site URL or XML exported with export_party_buffs) or raw buff text in PoB's party tab format; omit to read")] = None,
    destination: Annotated[str, Field(description="all, party member stats, aura, curse, warcry, link, enemy conditions or enemy mods (raw text needs one)")] = "all",
    append: Annotated[bool, Field(description="Add to the existing buffs instead of replacing them")] = False,
    clear: Annotated[bool, Field(description="Clear the destination's buffs first (alone: just clear)")] = False,
) -> str:
    """Read or set the Party tab's buffs: auras, curses, warcries and links a party member provides, their stats, and
    enemy conditions and mods. Returns the buffs per destination and stat changes."""
    payload = await _party_source(source) if source and source.strip() else {}
    return await run_text("party_buffs", destination=destination, append=append or None, clear=clear or None, **payload)
