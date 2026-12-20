"""Path of Building MCP server: registers all tools, guide resources and prompts."""

from __future__ import annotations

from mcp.server.mcpserver.exceptions import ResourceError, ToolError

from . import (
    knowledge,
    toolset_build,
    toolset_calc_data,
    toolset_items_extra,
    toolset_prices,
    toolset_rank,
    toolset_skills_config,
    toolset_tree_items,
)
from .app import engines, run_text, server

TOOLSETS = (toolset_build, toolset_tree_items, toolset_items_extra, toolset_skills_config, toolset_calc_data, toolset_rank, toolset_prices)
LIVE_PRICING = (
    "Price gear live: league_info first for the league (and any warning that PoB models an older patch), then "
    "price_check for uniques, gems and currency, trade_search for rares and price_build for the build's total; use "
    "the price bands in guide('economy') only when live prices are unavailable."
)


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
    try:
        return await run_text("build_info")
    except ToolError as exc:
        raise ResourceError(str(exc)) from exc


def _choice_step(ascendancy: str, skill: str, minmax: bool) -> str:
    if not minmax:
        return (
            "2. Shortlist 2-4 skills that fit the ascendancy and archetype and compare them as guide('archetypes') "
            "describes (DPS, feel, league-start viability, cost); pick one and say why.\n"
        )
    if ascendancy.strip() and skill.strip():
        return f"2. The pair is fixed: {ascendancy} with {skill}. Skip the shortlist and go straight to the numbers.\n"
    return (
        "2. Shortlist 3-5 ascendancy + skill pairs that fit what is fixed (guide('archetypes')) and shoot them out "
        "with PoB numbers: give each candidate the same quick endgame core (new_build, main skill with rank_supports, "
        "key passives from rank_passives, budget-neutral gear) and compare full_dps, EHP, max hits and league-start "
        "cost in one table; pick the winner and say why.\n"
    )


def _build_prompt(goal: str, budget: str, league: str, minmax: bool, ascendancy: str = "", skill: str = "") -> str:
    verb = "Minmax" if minmax else "Create"
    return (
        f"{verb} a Path of Exile build for this goal: {goal}. Budget: {budget}. League/patch: {league}.\n"
        "Read guide('archetypes'), guide('progression'), guide('economy') and guide('endgame') first, and "
        "guide('workflow') for tool use. Derive every choice from PoB's own numbers (rank_supports, rank_passives, "
        "what_if, compare_items), not from an imported creator build; comparing with one afterwards is fine.\n"
        "0. Call league_info: use its currentLeague for every price (or the league the user names), and pass a "
        "warning about PoB modelling an older patch on to the user.\n"
        "1. Interpret the goal: ascendancy, damage archetype, budget tier, content target, trade or SSF. State the "
        "assumptions you make for anything the goal leaves out. For trigger, minion/spectre/Animate Guardian, or "
        "conversion/crit builds also read guide('triggers'), guide('minions') or guide('scaling'), and read "
        "guide('covens') for 3.30 Bloodlines, Viscera and Exceptional supports.\n"
        + _choice_step(ascendancy, skill, minmax)
        + "3. Endgame version at level 90: new_build; main skill with rank_supports; auras, curse, guard and movement "
        "groups within reservation; passives with rank_passives and search_passives; ascendancy nodes; gear inside "
        "the budget (equip_unique, craft_rare with realistic tiers — see guide('gear') for flasks, clusters, jewels, "
        "anoints and rare tiers); realistic set_config.\n"
        "4. Compare with guide('endgame') targets for the content the budget reaches and check guide('layering') "
        "for physical-taken-as, ailments, reservation, cost sustain and utility sockets: fix defensive floors "
        "(resistances, life/ES, max hits, ailments) before adding damage; iterate with what_if and compare_items.\n"
        "5. Stage the build as PoB loadouts in one build (guide('progression')): from the endgame loadout run "
        'manage_loadouts(action="create", name=..., copy_from=...) for "Act 1-3 (1-33)", "Act 4-10 (33-68)", '
        '"Early maps (68-80)" and "Endgame (budget)"; switch to each and give it a tree within the points of that '
        "level, gems its level requirement allows, gear a player has by then and config for that content. Level is "
        "shared by all loadouts: set_character(level=N) before judging a stage and restore the final level before "
        "export.\n"
        "6. Price live: price_check for uniques, gems, currency and Viscera; trade_search for rares (mods, pseudo "
        "totals or item text); price_build(loadout=...) for each stage's total. Rank trade listings by stat gain per "
        "chaos: pass each listing's itemText to what_if([{tool:\"equip_item\", args:{text: itemText, slot}}]) or "
        "compare_items. Use the price bands in guide('economy') only when live prices are unavailable.\n"
        "7. Spend the budget by (DPS % + EHP %) gain per chaos, best ratio first, while keeping the defensive floors "
        "from guide('endgame'); re-price after each purchase and stop when the next upgrade exceeds what is left.\n"
        "8. Run build_audit until nothing is under fix. Present: the share code (all loadouts in one build), the "
        "cost per stage with the league and pricedAt date, how it plays (clear, single target, buttons), what PoB "
        "does not model, and the next upgrades past the budget."
    )


@server.prompt()
def create_build(goal: str, budget: str = "league start", league: str = "current") -> str:
    """Plan and assemble a complete build, from leveling to endgame, within a budget."""
    return _build_prompt(goal, budget, league, minmax=False)


@server.prompt()
def minmax_build(ascendancy: str = "", skill: str = "", budget: str = "league start", league: str = "current") -> str:
    """Minmax an ascendancy + skill from PoB's numbers: staged leveling loadouts, then the best gear for a live-priced budget."""
    goal = f"{ascendancy.strip() or 'any ascendancy'} with {skill.strip() or 'the strongest skill for it'}, as strong as the budget allows"
    return _build_prompt(goal, budget, league, minmax=True, ascendancy=ascendancy, skill=skill)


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
        "what_if, report the DPS and the EHP/defence change of each proposal and keep resistances capped.\n"
        + LIVE_PRICING
        + "\nFinish with a table of changes (with prices), compare_snapshot, build_audit and export_build."
    )


@server.prompt()
def review_build(focus: str = "overall") -> str:
    """Audit the currently loaded build for weaknesses and improvements."""
    return (
        f"Review the current build with focus on: {focus}.\n"
        "Use build_info, list_skills, list_items(detail=true), allocated_passives and search_config(only_set=true).\n"
        "Check: resistances and chaos res, life/ES pool and EHP, max hits, spell suppression/block, ailment immunity, "
        "reservation, attribute requirements, accuracy (attacks), unsupported mods flagged by PoB, and warnings "
        "(guide('layering') covers defensive and ailment gaps, guide('gear') covers flasks/clusters/jewels/anoints, "
        "and guide('covens') covers 3.30 Bloodlines and Viscera). For minion builds check get_stats(actor=\"minion\"); "
        "for triggered spells compare SkillTriggerRate with TriggerRateCap.\n"
        "Use explain_stat to justify each finding, rank_passives (mode remove) for wasted points and "
        "rank_passives (mode add) for upgrades. Prove each recommendation with what_if before suggesting it.\n"
        + LIVE_PRICING
        + " Give each gear recommendation its price and stat gain per chaos."
    )


def main() -> None:
    """Run the server over stdio."""
    engines.start()
    server.run("stdio")


__all__ = ["server", "main", "TOOLSETS"]
