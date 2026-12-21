"""MCP application object, lazily-started PoB engine and shared tool helpers."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import __version__
from .engine import PobEngine, PobError
from .net import NetError
from .codes import CodeError

log = logging.getLogger("pob_mcp")

INSTRUCTIONS = """\
Path of Building (PoE1) running headlessly: every number comes from PoB's own calculation engine.

Typical workflow to create a build (guide('workflow') has the full version):
0. league_info: the league prices come from (the trade site's current challenge league unless POB_MCP_LEAGUE is
   set) and a warning when Path of Building models an older patch.
1. new_build (class/ascendancy/level) or load_build (code, pobb.in/pob.codes/poe.ninja/maxroll URL, saved name).
2. add_skill_group with the main skill + supports (set_main=true; rank_supports ranks them by PoB's DPS;
   imbued_support adds an Imbued support), then auras/curses/movement in more groups (rank_gems ranks them).
3. search_passives / rank_passives to pick nodes, allocate_passives (paths are found automatically);
   rank_masteries, rank_cluster_notables, rank_pantheons, search_tattoos / set_tattoo / rank_tattoos.
4. equip_unique, craft_rare (rares from mod requests, real tiers; rank_item_mods picks the mods) or equip_item;
   modify_item edits an equipped item, rank_uniques and rank_anoints rank options, jewel_sockets lists sockets.
   3.30: search_viscera / equip_viscera; minion_item_set gives Animate Guardian its own gear; weapon_swap;
   party_buffs.
5. set_config for combat conditions (charges, enemy boss type, shocked, etc.) - only 'relevant' options matter.
6. build_info / get_stats; explain_stat shows PoB's exact breakdown math; calc_sections walks the Calcs tab
   (every intermediate value); mod_sources lists every modifier.
7. what_if to test changes without committing; undo reverts; build_audit lists what is unfinished; export_build
   returns the share code.
Every mutating tool returns 'statChanges' (before -> after). The 'guide' tool has 24 guides: mechanics from
PoB's code ('workflow', 'damage', 'defences', 'ailments', 'buffs', 'items' (item text format), 'skills', 'tree',
'config', 'modifiers') and the game context below. unsupported_mechanics(scope='build') lists node/item/gem lines PoB
ignores; research those with poedb_search/poedb_page and model them with custom_mods or set_config.
Game context PoB lacks is in guides 'archetypes' (skill and ascendancy choice), 'progression' (leveling stages),
'economy' (budget tiers and costs), 'endgame' (content targets), 'layering' (defence, ailment, reservation and
utility recipes), 'triggers' (CDR breakpoints), 'minions' (spectres and Animate Guardian), 'scaling'
(conversion, crit and DoT traps), 'covens' (3.30 Bloodlines, Viscera, Exceptional/Imbued supports, Putrid Seed),
'gear' (flasks, tinctures, clusters, timeless/unique jewels, anoints, realistic rare crafting), 'crafting'
(corrupted, essence, veiled, bench, beastcraft and Delve mods), 'bossing' (boss presets, map mods) and 'stacking'
(attribute, mana, defence and charge stacking). To improve an existing build, read 'improve' and ask the user
which kind of improvement they want unless they said so.
Live prices: price_check (poe.ninja), trade_search (official trade site; rank_stat ranks listings by stat gain),
price_build (build total; rares only with include_rares=true); leveling stages are PoB loadouts made with
manage_loadouts(action='create', name=..., copy_from=...).
"""


class EngineHolder:
    """Starts the PoB engine on first use (or eagerly from the lifespan) and keeps one instance."""

    def __init__(self) -> None:
        self._engine: PobEngine | None = None
        self._error: Exception | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        """Begin booting in the background; errors are reported on first tool call."""
        with self._lock:
            if self._engine is None and self._error is None:
                try:
                    self._engine = PobEngine()
                except Exception as exc:  # noqa: BLE001 - surfaced to the caller as a tool error
                    self._error = exc

    def get(self) -> PobEngine:
        """Return the engine, raising a ToolError with setup guidance if it cannot start."""
        self.start()
        if self._error is not None:
            raise ToolError(f"Path of Building engine unavailable: {self._error}")
        assert self._engine is not None
        return self._engine

    def shutdown(self) -> None:
        with self._lock:
            engine, self._engine, self._error = self._engine, None, None
        if engine is not None:
            engine.shutdown()


engines = EngineHolder()


@asynccontextmanager
async def lifespan(_server: MCPServer) -> AsyncIterator[None]:
    engines.start()
    try:
        yield None
    finally:
        engines.shutdown()


server = MCPServer(
    "path-of-building",
    title="Path of Building",
    description="Create, inspect and optimise Path of Exile builds with Path of Building's calculation engine.",
    instructions=INSTRUCTIONS,
    version=__version__,
    lifespan=lifespan,
)


def to_text(result: Any) -> str:
    """Serialise a tool result compactly for the model."""
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


async def run(method: str, **args: Any) -> Any:
    """Call a Lua API method, converting engine errors into tool errors the model can act on."""
    engine = engines.get()
    try:
        return await engine.acall(method, **args)
    except PobError as exc:
        raise ToolError(str(exc)) from exc


async def run_text(method: str, **args: Any) -> str:
    return to_text(await run(method, **args))


def user_error(exc: Exception) -> ToolError:
    """Map expected failures (network, bad codes) to tool errors."""
    if isinstance(exc, (NetError, CodeError, PobError, ValueError)):
        return ToolError(str(exc))
    return ToolError(f"{type(exc).__name__}: {exc}")
