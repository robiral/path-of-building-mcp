import pytest
from lupa import luajit21

from pob_mcp.luasyntax import downlevel

HELPERS = b"""
function __pobmcp_sn(v, k) if v == nil then return nil end return v[k] end
function __pobmcp_snm(v, name, ...) if v == nil then return nil end return v[name](v, ...) end
"""


def run(src: bytes):
    lua = luajit21.LuaRuntime(encoding=None)
    lua.execute(HELPERS)
    out = downlevel(src)
    return lua.execute(out if out is not None else src)


@pytest.mark.parametrize(
    ("src", "expected"),
    [
        (b"local x = 5\nx -= 2 + 1\nreturn x", 2),
        (b"local x = 2\nx *= 1 + 2\nreturn x", 6),
        (b"local s = 'a'\ns ..= 'b' .. 'c'\nreturn s", b"abc"),
        (b"local t = {n = 1}\nt.n += 4\nreturn t.n", 5),
        (b"local t = {{v = 1}}\nt[1].v += 10 return t[1].v", 11),
        (b"local x = 1 if true then x += 1 end return x", 2),
        (b"local x = 10\nx /= 2\nx %= 3\nreturn x", 2),
        (b"local x = 2\nx ^= 3\nreturn x", 8),
        (b"local t = nil\nreturn t?.a", None),
        (b"local t = {a = {b = 7}}\nreturn t?.a?.b", 7),
        (b"local t = {a = nil}\nreturn t?.a?.b", None),
        (b"local s = nil\nreturn (s or 'HeLLo')?.:lower()", b"hello"),
        (b"local s = nil\nreturn s?.:lower()", None),
        (b"local t = {k = 3}\nreturn t?['k']", 3),
        (b"local t = {f = function(self, a, b) return a + b end}\nreturn t?:f(1, 2)", 3),
        (b"local x = 1\nx += (function() local y = 2 if y then return y end end)()\nreturn x", 3),
        (b"local x = 0\nfor i = 1, 3 do x += i end\nreturn x", 6),
        (b"local x = 1\nx += #'abc' * 2\nreturn x", 7),
    ],
)
def test_downlevel_semantics(src, expected):
    assert run(src) == expected


def test_strings_and_comments_untouched():
    src = b"local p = 'a?.b x += 1' -- y += 2\n--[[ z ..= 3 ]]\nreturn p"
    assert downlevel(src) is None or run(src) == b"a?.b x += 1"


def test_plain_source_returns_none():
    assert downlevel(b"local x = 1\nreturn x") is None
