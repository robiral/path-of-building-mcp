"""Offline controls for passive verification and the limited PoEDB wording exceptions."""

import pytest
from lupa import luajit21
from test_engine_verification import NODE_ALONE
from test_live_poedb import _matches_node


@pytest.mark.parametrize(("name", "missing", "extra"), [
    ("Mixed Munitions", [], ["Mycelial Growth"]),
    ("Ramako, Sun's Light", [], ["Enemy Monsters within 6 metres have no Fire Resistance against",
                               "Damage over Time while you are Stationary"]),
    ("Fury of Nature", ["Non-Damaging Elemental Ailments you inflict spread to nearby enemies within 2 metres"],
     ["Non-Damaging Elemental Ailments you inflict spread to other enemies within 2 metres"]),
])
def test_known_differences_require_a_page_and_specific_text(name, missing, extra):
    assert _matches_node(name, [(missing, extra)])
    assert not _matches_node(name, [])
    assert not _matches_node(name, [(missing, extra + ["Gain 17 Life"])])
    assert not _matches_node(name, [(missing + ["Gain 17 Life"], extra)])


def test_node_probe_detects_disappearing_numeric_output():
    lua = luajit21.LuaRuntime()
    lua.execute("""
        local node = { id = 1 }
        POBMCP = { util = {
            build = function() return { spec = { allocNodes = {} } } end,
            findNode = function() return node end, recalc = function() end,
            env = function()
                local output = node.alloc and { Life = 2, Mana = 5 } or { Life = 1, Speed = 0 }
                return { player = { output = output } }
            end
        } }
    """)
    assert lua.execute(NODE_ALONE % '"fixture"') == "Life,Mana,Speed"
