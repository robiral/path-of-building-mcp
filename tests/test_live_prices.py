"""Live price sources answer in the formats prices.py expects.

Opt-in: POB_MCP_LIVE_TESTS=1. One poe.ninja lookup, the trade stats list and one anonymous trade search.
"""

from __future__ import annotations

import os

import pytest

pytestmark = [
    pytest.mark.network,
    pytest.mark.skipif(os.environ.get("POB_MCP_LIVE_TESTS") != "1", reason="set POB_MCP_LIVE_TESTS=1 to run network tests"),
]


@pytest.fixture(scope="module")
def clients():
    from pob_mcp.prices import Ninja, Trade

    ninja = Ninja()
    return ninja, Trade(ninja=ninja), ninja.current_league()


def test_ninja_prices_a_unique(clients):
    ninja, _, league = clients
    rows = ninja.lookup(["Kaom's Heart"], league)["Kaom's Heart"]
    assert rows and rows[0]["chaos"] > 0 and rows[0]["type"] == "UniqueArmour"
    assert ninja.rates(league)["chaosPerDivine"] > 1


def test_pseudo_ids_exist_in_the_stats_list(clients):
    from pob_mcp.prices import PSEUDO

    _, trade, _ = clients
    pseudo = set(trade.stats_index()["pseudo"].values())
    assert set(PSEUDO.values()) <= pseudo
    assert trade.match_line("+92 to maximum Life") == ("explicit.stat_3299347043", 92.0)


def test_trade_search_finds_listings(clients):
    _, trade, league = clients
    result = trade.search(league, base="Vaal Regalia", pseudo={"life": 70}, limit=3)
    assert result["total"] >= 1 and result["listings"]
    listing = result["listings"][0]
    assert listing["base"] == "Vaal Regalia" and listing["itemText"].startswith("Rarity: ")
    assert listing["chaos"] is None or listing["chaos"] > 0
