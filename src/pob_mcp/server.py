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
def create_build(goal: str, budget: str = "league start", league: str = "current") -> str:
    """Plan and assemble a complete build, from leveling to endgame, within a budget."""
    return (
        f"Create a Path of Exile build for this goal: {goal}. Budget: {budget}. League/patch: {league}.\n"
        "Read guide('archetypes'), guide('progression'), guide('economy') and guide('endgame') first, and "
        "guide('workflow') for tool use. Verify every claim with PoB's numbers:\n"
        "1. Interpret the goal: ascendancy, damage archetype, budget tier, content target, trade or SSF. State the "
        "assumptions you make for anything the goal leaves out.\n"
        "2. Shortlist 2-4 skills that fit the ascendancy and archetype and compare them as guide('archetypes') "
        "describes (DPS, feel, league-start viability, cost); pick one and say why.\n"
        "3. Endgame version at level 90: new_build; main skill with rank_supports; auras, curse, guard and movement "
        "groups within reservation; passives with rank_passives and search_passives; ascendancy nodes; gear inside "
        "the budget (equip_unique, craft_rare with realistic tiers); realistic set_config.\n"
        "4. Compare with guide('endgame') targets for the content the budget reaches: fix defensive floors "
        "(resistances, life/ES, max hits, ailments) before adding damage; iterate with what_if and compare_items.\n"
        "5. Earlier stages from guide('progression'): leveling (acts), early maps and any budget steps; snapshot and "
        "export_build each stage and write the plan into notes.\n"
        "6. Run build_audit until nothing is under fix. Present: the share code per stage, the estimated cost per "
        "stage, how it plays (clear, single target, buttons), what PoB does not model, and the next upgrades past "
        "the budget."
    )


@server.prompt()
def improve_build(focus: str = "", budget: str = "", content: str = "") -> str:
    """Improve the currently loaded build; asks what kind of improvement is wanted when no focus is given."""
    given = (
        f"Focus: {focus or 'not given'}. Budget: {budget or 'not given'}. Content target: {content or 'not given'}.\n"
    )
    if focus.strip():
        start = (
            "The focus is given: confirm only the missing details that change the answer (budget for gear changes, "
            "content target), then follow the matching recipe in guide('improve').\n"
        )
    else:
        start = (
            "The focus is not given. Inspect the build first (build_info, build_audit, list_skills, full_dps, "
            "search_config(only_set=true)), then ask the user ONE question with the menu from guide('improve'): "
            "damage, survivability, passive tree only, item upgrades, gems and links, fix problems, cheaper or "
            "league-start or leveling version, playstyle, balanced review. Put what you found next to the matching "
            "options, propose a default, and ask for budget, trade or SSF, content target and constraints with "
            "defaults. Wait for the answer before changing the build.\n"
        )
    return (
        "Improve the Path of Exile build currently loaded in Path of Building.\n"
        + given
        + "If no build is loaded (no skills and no items), ask for a share code, URL or saved build and load_build it.\n"
        + start
        + "Read guide('improve') and follow it: snapshot first, fix unrealistic config, prove every change with "
        "what_if, report the DPS and the EHP/defence change of each proposal, keep resistances capped, and price "
        "gear with guide('economy'). Finish with a table of changes, compare_snapshot, build_audit and export_build."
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
