"""League awareness: resolving league wording, the POB_MCP_LEAGUE override and PoB's modelled patch."""

from __future__ import annotations

import pytest
from price_fakes import NINJA_ROUTES, FakeHTTP

from conftest import pob_available
from pob_mcp import gameinfo, paths, prices
from pob_mcp.prices_ninja import LEAGUE_ENV
from pob_mcp.toolset_prices import league_report


@pytest.fixture()
def ninja(monkeypatch):
    monkeypatch.delenv(LEAGUE_ENV, raising=False)
    return prices.Ninja(request=FakeHTTP(NINJA_ROUTES))


def test_trade_leagues_are_pc_only_and_challenge_is_softcore(ninja):
    assert ninja.trade_leagues() == ["Hardcore Covens", "Ruthless Covens", "Covens", "Standard"]
    assert ninja.challenge_league() == "Covens"


@pytest.mark.parametrize(
    ("wording", "league"),
    [(None, "Covens"), ("current", "Covens"), ("covens", "Covens"), ("Covens of Umbra", "Covens"),
     ("hc", "Hardcore Covens"), ("STANDARD", "Standard"), ("ruthless covens", "Ruthless Covens")],
)
def test_resolve_league_wordings(ninja, wording, league):
    assert ninja.resolve_league(wording) == league


def test_resolve_league_refuses_ssf_and_unknown_leagues(ninja):
    with pytest.raises(ValueError, match="Solo Self-Found"):
        ninja.resolve_league("SSF Covens")
    with pytest.raises(ValueError, match="Trade leagues right now: Hardcore Covens"):
        ninja.resolve_league("Mirage")


def test_league_override_from_environment(ninja, monkeypatch):
    monkeypatch.setenv(LEAGUE_ENV, "standard")
    assert ninja.current_league() == "Standard" and ninja.resolve_league(None) == "Standard"
    monkeypatch.setenv(LEAGUE_ENV, "Settlers")
    with pytest.raises(ValueError, match="Unknown league 'Settlers'"):
        ninja.current_league()


def _pob_tree(tmp_path, header):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "GameVersions.lua").write_text(
        'treeVersionList = { "3_29", "3_30_ruthless", "3_30" }\n', encoding="utf-8"
    )
    (tmp_path / "changelog.txt").write_text(
        f"VERSION[2.69.1][2026/12/06]\n\n--- Fixed Crashes ---\n* x\n\nVERSION[2.68.0][2026/11/17]\n\n"
        f"--- {header} ---\n--- New to Path of Building ---\n",
        encoding="utf-8",
    )
    return tmp_path


def test_pob_game_version_reads_patch_and_league(tmp_path):
    info = gameinfo.pob_game_version(_pob_tree(tmp_path, "Covens of Umbra"))
    assert info == {"pobVersion": "2.69.1", "pobReleased": "2026-12-06", "patch": "3.30", "league": "Covens of Umbra"}


def test_pob_game_version_reads_patch_numbered_header(tmp_path):
    assert gameinfo.pob_game_version(_pob_tree(tmp_path, "3.29 - Allflame"))["league"] == "Allflame"


@pytest.mark.skipif(not pob_available(), reason="Path of Building source not found")
def test_vendored_pob_models_its_latest_patch():
    info = gameinfo.pob_game_version(paths.find_pob_root())
    assert info["patch"] and info["league"] and info["pobVersion"]


def test_league_report_warns_only_when_pob_models_another_league(ninja):
    same = league_report(ninja, {"patch": "3.30", "league": "Covens of Umbra"})
    assert same["currentLeague"] == "Covens" and same["warnings"] == []
    assert same["tradeUrl"].endswith("/trade/search/Covens")
    old = league_report(ninja, {"patch": "3.29", "league": "Allflame"})
    assert len(old["warnings"]) == 1 and "'Covens'" in old["warnings"][0] and "3.29" in old["warnings"][0]
