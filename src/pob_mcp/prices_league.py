"""The league report behind league_info. No MCP imports: the poe.ninja client is passed in."""

from __future__ import annotations

import os
from urllib.parse import quote

from . import net
from .gameinfo import same_league
from .prices_ninja import LEAGUE_ENV, Ninja

LEAGUE_NOTES = (
    "Prices, trade searches and price_build use currentLeague unless a tool gets league=...",
    "Hardcore, Ruthless and Standard have separate economies; poe.ninja does not track Ruthless leagues, so price"
    " Ruthless items with trade_search.",
    "Private leagues ('Name (PL12345)') work with trade_search, without chaos conversion of other currencies.",
    "Solo Self-Found has no trade: plan gear from drops, crafting and vendor recipes (guide 'economy').",
    "Items and mechanics of a league (e.g. Viscera in Covens of Umbra) exist only in that league and"
    " Standard after it ends.",
)


def league_report(ninja: Ninja, pob: dict) -> dict:
    """What league prices default to, which leagues exist, and whether PoB's data matches the live league."""
    override = os.environ.get(LEAGUE_ENV) or None
    report: dict = {
        "currentLeague": None,
        "challengeLeague": None,
        "override": override,
        "tradeLeagues": [],
        "tradeUrl": None,
        "pob": pob,
        "notes": list(LEAGUE_NOTES),
        "warnings": [],
    }
    try:
        report["challengeLeague"] = challenge = ninja.challenge_league()
        report["currentLeague"] = ninja.current_league()
        report["tradeLeagues"] = ninja.trade_leagues()
    except net.NetError as exc:
        challenge = None
        report["currentLeague"] = override.strip() if override else None
        if override:
            report["leagueUnverified"] = True
        report["warnings"].append(
            f"The trade site is unreachable ({exc}), so the live leagues are unknown"
            + ("; POB_MCP_LEAGUE is used as given." if override else "; pass league=... to price tools.")
            + f" This Path of Building models patch {pob.get('patch')} ({pob.get('league')})."
        )
    if report["currentLeague"]:
        report["tradeUrl"] = f"https://www.pathofexile.com/trade/search/{quote(report['currentLeague'])}"
    if challenge == "Standard":
        report["warnings"].append("No challenge league is running on the trade site; prices default to Standard.")
    elif challenge and not same_league(challenge, pob.get("league")):
        report["warnings"].append(
            f"The live challenge league is '{challenge}' but this Path of Building models patch {pob.get('patch')}"
            f" ({pob.get('league')}): new skills, items, tree changes and balance from the new patch are missing."
            " Upgrade pob-mcp or run pob-mcp setup --ref <tag> (untested) and tell the user PoB's numbers may be out"
            " of date."
        )
    return report
