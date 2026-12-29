"""Regression checks for nested operations, compressed imports, source translation and paging."""

import base64

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from test_luasyntax import run

from pob_mcp import codes, server, toolset_calc_data
from pob_mcp.poedb import PoeDB


@pytest.mark.parametrize("args", [False, [], 0, "", None])
def test_supplied_operation_args_must_be_an_object(args):
    with pytest.raises(ToolError, match="Operation 2.*must be an object"):
        toolset_calc_data._what_if_operation(2, {"tool": "reset_tree", "args": args})


def test_nested_arguments_use_the_registered_schema():
    convert = toolset_calc_data._what_if_operation
    flask = {"tool": "set_flask_active", "args": {"slot": "Flask 1", "active": "false"}}
    direct = server.server._tool_manager.get_tool("set_flask_active").fn_metadata.validate_arguments(flask["args"])
    assert convert(1, flask)["args"] == direct and direct["active"] is False
    config = {"tool": "set_config", "args": {"values": {"usePowerCharges": None}}}
    assert convert(2, config)["args"] == config["args"]
    with pytest.raises(ToolError, match="Operation 3.*set_character"):
        convert(3, {"tool": "set_character", "args": {"className": "Witch", "level": 101}})
    with pytest.raises(ToolError, match="Operation 4.*set_flask_active"):
        convert(4, {"tool": "set_flask_active", "args": {"active": True}})


def test_missing_zlib_trailer_rejected_even_if_xml_survives():
    xml = "<PathOfBuilding><Build/></PathOfBuilding>"
    code = codes.encode(xml)
    assert codes.decode(code.rstrip("=")) == xml
    data = base64.urlsafe_b64decode(code)
    for count in (1, 4, 12):
        with pytest.raises(codes.CodeError, match="incomplete"):
            codes.decode(base64.b64encode(data[:-count]).decode())


def test_page_jump_keeps_a_fitting_hit_and_contiguous_offsets(monkeypatch):
    client = PoeDB()
    text = "\u0130" * 750 + "Marker" + "y" * 600
    monkeypatch.setattr(client, "_fetch_text", lambda url: f"<p>{text}</p>")
    page = client.page("fixture", find="marker", max_chars=500)
    assert "Marker" in page["text"]
    assert page["nextOffset"] == page["offset"] + 500
    assert page["text"] + client.page("fixture", offset=page["nextOffset"])["text"] == text[page["offset"]:]


@pytest.mark.parametrize("access", [b"t?.n", b"t?['n']", b"t?.:value()", b"t?.v?.n"])
def test_compound_assignment_groups_safe_access_and_fallback(access):
    assert run(b"local t=nil local a=1 a += " + access + b" or 2 return a") == 3
    assert run(b"local t={n=3} local a=2 a *= t?.n + 1 return a") == 8
