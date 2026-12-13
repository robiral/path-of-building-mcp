"""Imports a real public build link end to end. Opt-in: set POB_MCP_LIVE_TESTS=1 (needs network access)."""

from __future__ import annotations

import json
import os

import anyio
import pytest
from mcp import Client

from conftest import requires_pob
from pob_mcp.server import server

PUBLIC_BUILD = os.environ.get("POB_MCP_LIVE_BUILD_URL", "https://pobb.in/VL3KG24bH7Cm")

pytestmark = [
    pytest.mark.engine,
    pytest.mark.network,
    requires_pob,
    pytest.mark.skipif(os.environ.get("POB_MCP_LIVE_TESTS") != "1", reason="set POB_MCP_LIVE_TESTS=1 to run network tests"),
]


async def call(client, tool, **args):
    result = await client.call_tool(tool, args)
    text = result.content[0].text
    assert not result.is_error, f"{tool} failed: {text}"
    return json.loads(text)


def test_public_build_link_imports_and_explains():
    async def scenario():
        async with Client(server) as client:
            info = await call(client, "load_build", source=PUBLIC_BUILD)
            assert info["importedFrom"] == "pobb.in"
            assert info["passivePoints"]["used"] > 80 and info["mainSkill"]
            combined = await call(client, "explain_stat", stat="CombinedDPS")
            assert combined["value"] > 0 and combined["sections"]
            coverage = await call(client, "unsupported_mechanics", scope="build", limit=300)
            assert coverage["counts"]["passive"]["lines"] > 50
            assert all(f["line"] for f in coverage["findings"])
            sections = await call(client, "calc_sections")
            assert len(sections["sections"]) >= 10

    anyio.run(scenario)
