"""End-to-end smoke test of the real stdio transport, as an MCP client would launch it."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import anyio
import pytest
from mcp import Client, StdioServerParameters

from conftest import requires_pob

pytestmark = [pytest.mark.engine, requires_pob]

REPO = Path(__file__).resolve().parents[1]


def test_stdio_server_builds_a_character(tmp_path):
    env = {**os.environ, "POB_MCP_HOME": str(tmp_path), "POB_BUILDS_DIR": str(tmp_path / "builds")}
    params = StdioServerParameters(command=sys.executable, args=["-m", "pob_mcp"], env=env, cwd=str(REPO))

    async def main():
        async with Client(params, read_timeout_seconds=180) as client:
            tools = {t.name for t in (await client.list_tools()).tools}
            created = await client.call_tool("new_build", {"class_name": "Ranger", "ascendancy": "Deadeye", "level": 80})
            saved = await client.call_tool("save_build", {"name": "stdio smoke"})
            return client.server_info, tools, created, saved

    info, tools, created, saved = anyio.run(main)
    assert info.name == "path-of-building"
    assert "new_build" in tools
    assert not created.is_error and json.loads(created.content[0].text)["ascendancy"] == "Deadeye"
    assert not saved.is_error and (tmp_path / "builds" / "stdio smoke.xml").is_file()


def test_stdio_session_builds_checks_the_math_and_models_ignored_lines(tmp_path):
    env = {**os.environ, "POB_MCP_HOME": str(tmp_path), "POB_BUILDS_DIR": str(tmp_path / "builds")}
    params = StdioServerParameters(command=sys.executable, args=["-m", "pob_mcp"], env=env, cwd=str(REPO))
    replies = {}

    async def main():
        async with Client(params, read_timeout_seconds=180) as client:

            async def call(key_, tool_, **args):
                result = await client.call_tool(tool_, args)
                assert not result.is_error, (tool_, result.content[0].text[:400])
                replies[key_] = json.loads(result.content[0].text)

            await call("new", "new_build", class_name="Marauder", ascendancy="Juggernaut", level=90)
            await call("weapon", "equip_unique", name="Starforge")
            await call("skill", "add_skill_group", gems=["Cyclone", "Brutality"], set_main=True)
            await call("tree", "allocate_passives", nodes=["Blacksmith's Clout"])
            await call("life", "explain_stat", stat="Life")
            await call("zombies", "add_skill_group", gems=["Raise Zombie"])
            await call("slam", "set_main_skill", group=replies["zombies"]["index"], minion_skill="Slam")
            await call("minion_cell", "calc_sections", section="HitDamage", row="MH Average Hit", column=1, actor="minion")
            await call("minion_stat", "get_stats", stats=["MainHand.AverageHit"], actor="minion")
            await call("back", "set_main_skill", group=1)
            await call("cell", "calc_sections", section="HitDamage", row="MH Total Increased", column=2)
            await call("warden", "search_passives", ascendancy="Warden", limit=50)
            await call("ignored", "unsupported_mechanics", scope="tree", query="Crush Enemies for 4 seconds")
            suggested = [option["var"] for option in replies["ignored"]["findings"][0]["model"]["config"]]
            await call("modelled", "set_config", values={"conditionEnemyCrushed": "conditionEnemyCrushed" in suggested})
            await call("export", "export_build")

    anyio.run(main)
    assert replies["new"]["ascendancy"] == "Juggernaut"
    assert replies["life"]["check"]["matches"] and replies["cell"]["check"]["matches"]
    assert replies["cell"]["check"]["by"] == "modifier totals"
    minion_hit = replies["minion_stat"]["values"]["MainHand.AverageHit"]
    assert float(replies["minion_cell"]["value"].replace(",", "")) == pytest.approx(minion_hit, rel=1e-3)
    assert replies["warden"]["count"] > 10 and {node["ascendancy"] for node in replies["warden"]["nodes"]} == {"Warden"}
    assert replies["modelled"]["statChanges"]
    assert replies["export"]["code"]
