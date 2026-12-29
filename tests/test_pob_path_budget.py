"""Evaluate a two-step path with the deadline on either side of its calculation."""

import pytest
from lupa import luajit21

from pob_mcp.paths import LUA_DIR


@pytest.mark.parametrize("ascendancy", [False, True])
def test_multi_step_scores_are_calculated_or_omitted(ascendancy):
    lua = luajit21.LuaRuntime()
    lua.execute("""
        local node = { id = 1, pathDist = 2, modKey = "life", dn = "Life" }
        node.path = { node, {} }
        local spec = { nodes = { node }, curAscendClassName = "Asc" }
        local tab = { mainEnv = { grantedPassives = {} } }
        function tab:GetMiscCalculator()
            return function(args)
                local gain = 0
                for _ in pairs(args.addNodes) do gain = gain + 10 end
                return gain
            end, 0
        end
        local function id(x) return x end
        POBMCP = { util = {
            build = function() return { spec = spec, calcsTab = tab } end,
            matches = function() return true end, allocationPath = function(n) return n.path end,
            ascendancyName = function(n) return n.ascendancyName end, clean = id, round = id
        } }
        data = { powerStatList = { GetFromOutput = id } }
        function run(m, ascendancy, late)
            node.ascendancyName = ascendancy and "Asc" or nil
            local time = 0
            os.clock = function() time = time + 1 return time end
            return m.calc_rank_passives({ stat = "Life", timeLimitSeconds = late and 2 or 20 })
        end
    """)
    methods = lua.table()
    lua.execute((LUA_DIR / "api/power.lua").read_text(encoding="utf-8"))(methods)
    run = lua.globals().run
    row = run(methods, ascendancy, False).results[1]
    assert (row.gain, row.pathGain, row.perPoint) == (10, 20, 10)
    expired = run(methods, ascendancy, True)
    assert expired.truncated and len(expired.results) == 0
