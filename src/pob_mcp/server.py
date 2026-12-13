"""Path of Building MCP server: registers all tools, guide resources and prompts."""

from __future__ import annotations

from mcp.server.mcpserver.exceptions import ResourceError

from . import knowledge, toolset_build, toolset_calc_data, toolset_skills_config, toolset_tree_items
from .app import engines, run_text, server

TOOLSETS = (toolset_build, toolset_tree_items, toolset_skills_config, toolset_calc_data)


@server.resource("pob://guides", name="guide-index", mime_type="application/json")
def guide_index() -> list[dict[str, str]]:
    """Index of the bundled mechanics guides."""
    return knowledge.topics()


@server.resource("pob://guides/{topic}", name="guide", mime_type="text/markdown")
def guide_resource(topic: str) -> str:
    """A mechanics guide by topic (see pob://guides)."""
    text = knowledge.read(topic)
    if text is None:
        raise ResourceError(f"Unknown guide '{topic}'")
    return text


@server.resource("pob://build/summary", name="current-build", mime_type="application/json")
async def current_build() -> str:
    """The current build's summary (same as the build_info tool)."""
    return await run_text("build_info")


@server.prompt()
def create_build(goal: str, budget: str = "any", league: str = "current") -> str:
    """Plan and assemble a complete build with the Path of Building tools."""
    return (
        f"Create a Path of Exile build for this goal: {goal}. Budget: {budget}. League/patch: {league}.\n"
        "Work step by step with the path-of-building tools and verify every claim with PoB's numbers:\n"
        "1. Read guide('workflow') and guide('damage') if unsure about mechanics.\n"
        "2. new_build with a fitting class/ascendancy at level 90.\n"
        "3. add_skill_group for the main skill (set_main=true); fill it to 5-6 supports with rank_supports, "
        "then check list_skills for errors.\n"
        "4. Add auras/heralds/curses/guard/movement groups; keep mana/life reservation under 100% (build_info warnings).\n"
        "5. Use rank_passives (mode add) and search_passives to path to key notables/keystones/masteries; "
        "respect available passive points from build_info.\n"
        "6. Equip a weapon and armour: equip_unique for build-enabling uniques, craft_rare for rares "
        "(real tiers from mod requests; equip_item for hand-written text). Cap elemental resistances (75%) and meet attribute requirements.\n"
        "7. set_config for realistic conditions (search_config only_relevant=true), e.g. charges, enemy boss type.\n"
        "8. Check explain_stat for the main DPS stat and for Life/EHP; iterate with what_if and compare_items.\n"
        "9. Run build_audit and fix every entry under fix, then build_info, export_build and present the code with a short "
        "explanation."
    )


@server.prompt()
def review_build(focus: str = "overall") -> str:
    """Audit the currently loaded build for weaknesses and improvements."""
    return (
        f"Review the current build with focus on: {focus}.\n"
        "Use build_info, list_skills, list_items(detail=true), allocated_passives and search_config(only_set=true).\n"
        "Check: resistances and chaos res, life/ES pool and EHP, max hits, spell suppression/block, ailment immunity, "
        "reservation, attribute requirements, accuracy (attacks), unsupported mods flagged by PoB, and warnings.\n"
        "Use explain_stat to justify each finding, rank_passives (mode remove) for wasted points and "
        "rank_passives (mode add) for upgrades. Prove each recommendation with what_if before suggesting it."
    )


def main() -> None:
    """Run the server over stdio."""
    engines.start()
    server.run("stdio")


__all__ = ["server", "main", "TOOLSETS"]
