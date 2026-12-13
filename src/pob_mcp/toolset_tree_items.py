"""Passive tree and item tools."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from .app import run_text, server

NodeRef = Annotated[str, Field(description="Node name (e.g. 'Elemental Overload') or numeric node id")]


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
    """Choose (or change) the effect of a mastery node, allocating it if needed."""
    return await run_text("tree_set_mastery", node=node, effect=effect)


@server.tool()
async def allocated_passives(detail: Annotated[bool, Field(description="Include stats for small passives too")] = False) -> str:
    """List allocated keystones, notables, masteries, sockets, ascendancy nodes and small passives, with point totals, plus grantedByItems (passives anoints and Forbidden jewel pairs grant)."""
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
async def equip_item(
    text: Annotated[str, Field(description="Item in PoB/in-game copy format: 'Rarity: Rare', name, base type, then mod lines (see guide 'items')")],
    slot: Annotated[str | None, Field(description="Slot such as 'Weapon 1', 'Body Armour', 'Ring 2', 'Flask 1' or a jewel socket node; auto-picked if omitted")] = None,
) -> str:
    """Create an item from text and equip it. Lines PoB cannot calculate are flagged '[NOT SUPPORTED BY POB]';
    rare and magic items get 'craftCheck': whether their mods could exist on the base at its item level."""
    return await run_text("items_equip", text=text, slot=slot)


@server.tool()
async def equip_unique(
    name: Annotated[str, Field(description="Unique item name, e.g. 'Shavronne's Wrappings'")],
    slot: Annotated[str | None, Field(description="Target slot; auto-picked if omitted")] = None,
    variant: Annotated[str | None, Field(description="Variant number or label (default: current/latest)")] = None,
    extra_mods: Annotated[str | None, Field(description="Additional lines appended (e.g. corruption implicits, anoint 'Allocates X', enchant)")] = None,
) -> str:
    """Equip a unique from PoB's database (rolls default to the middle of each range)."""
    return await run_text("items_equip_unique", name=name, slot=slot, variant=variant, text=extra_mods)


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
