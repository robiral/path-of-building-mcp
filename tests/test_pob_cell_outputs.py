"""Exercise the Calcs formula fallback and its independent numeric check."""

import pytest
from lupa import luajit21

from pob_mcp.paths import LUA_DIR


@pytest.mark.parametrize(("format_", "line", "matches"), [
    ("{output:MainHand.Hit}", "MainHand.Hit = 17", True),
    ("{output:MainHand.Zero}", "MainHand.Zero = 0", True),
    ("{output:MainHand.Flag}", "MainHand.Flag = 0", None),
    ("{1:output:MainHand.Flag}", "MainHand.Flag = 0", True),
    ("{output:MainHand.Missing}", "MainHand.Missing = 0", None),
    ("{2:output:MainHand.Zero.Child}", "MainHand.Zero.Child = 0", True),
    ("{output:MainHand.A:1} {output:MainHand.Hit}", "MainHand.Hit = 17", False),
])
def test_cell_output_display_and_matching(format_, line, matches):
    lua = luajit21.LuaRuntime()
    api = LUA_DIR / "api"
    lua.globals().POBMCP = lua.table(util=lua.execute((api / "util.lua").read_bytes()))
    sections = lua.execute((api / "sections.lua").read_bytes())
    lua.execute((api / "verify.lua").read_bytes())
    lua.execute("""
        local U = POBMCP.util
        local actor = {output = {MainHand = {Hit = 17, Zero = 0, Flag = false, ["A:1"] = 42}}, modDB = {}}
        local row = {label = "Hit", {format = ...}}
        local tab = {calcsEnv = {player = actor}, CheckFlag = function() return true end,
            controls = {breakdown = {SetBreakdownData = function() end}},
            sectionList = {{id = "Damage", subSection = {{label = "Damage", data = {row}}}}}}
        U.build = function() return {calcsTab = tab} end
        U.explainStat = function() end
        U.serializeSections = function() return {} end
        formatCalcStr = function() return "formatted by PoB" end
    """, format_)
    cell = sections.calc_sections(lua.table(row="Hit", column=1))
    assert cell.value == "formatted by PoB"
    lines = cell.sections[1].lines
    assert len(lines) == 2 and lines[2] == line
    assert (cell.check and cell.check.matches) is matches
