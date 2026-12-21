"""The MCP surface: tool registration, argument mapping, error reporting, resources and prompts."""

from __future__ import annotations

import json

import anyio
import pytest
from mcp import Client

from conftest import requires_pob
from pob_mcp import codes
from pob_mcp.server import server

pytestmark = [pytest.mark.engine, requires_pob]

FORBIDDEN_TOOL_WORDS = ("lua", "exec", "eval", "shell", "script")


def session(scenario):
    async def main():
        async with Client(server) as client:
            return await scenario(client)

    return anyio.run(main)


async def call(client, tool, **args):
    result = await client.call_tool(tool, args)
    text = result.content[0].text if result.content else ""
    if result.is_error:
        raise AssertionError(f"{tool} failed: {text}")
    return json.loads(text) if text[:1] in "[{" else text


async def call_error(client, tool, **args) -> str:
    result = await client.call_tool(tool, args)
    assert result.is_error, f"{tool} unexpectedly succeeded"
    return result.content[0].text


def test_tool_surface():
    async def scenario(client):
        return (await client.list_tools()).tools

    tools = session(scenario)
    names = {t.name for t in tools}
    assert len(names) >= 50
    assert {"new_build", "load_build", "export_build", "allocate_passives", "equip_item", "add_skill_group",
            "set_config", "get_stats", "explain_stat", "what_if", "rank_passives", "poedb_search", "guide"} <= names
    assert {"price_check", "trade_search", "price_build", "manage_loadouts"} <= names
    assert not [n for n in names if any(word in n for word in FORBIDDEN_TOOL_WORDS)]
    assert all(t.description for t in tools)


def test_build_roundtrip_through_tools():
    async def scenario(client):
        await call(client, "new_build", class_name="Witch", ascendancy="Elementalist", level=90)
        await call(client, "add_skill_group", gems=["Arc", "Lightning Penetration"], set_main=True)
        allocated = await call(client, "allocate_passives", nodes=["Arcanist's Dominion"])
        stats = await call(client, "get_stats", stats=["TotalDPS", "Life"])
        exported = await call(client, "export_build")
        await call(client, "new_build", class_name="Marauder", level=10)
        await call(client, "load_build", source=exported["code"])
        reloaded = await call(client, "get_stats", stats=["TotalDPS", "Life"])
        return allocated, stats, exported, reloaded

    allocated, stats, exported, reloaded = session(scenario)
    assert allocated["statChanges"]
    assert "<PathOfBuilding" in codes.decode(exported["code"])
    assert reloaded["values"] == pytest.approx(stats["values"])


def test_errors_are_reported_not_raised():
    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        return (
            await call_error(client, "add_skill_group", gems=["Not A Gem"]),
            await call_error(client, "load_build", source="definitely not a build code"),
            await call_error(client, "load_build", source="https://evil.example/build"),
            await call_error(client, "what_if", operations=[{"tool": "save_build", "args": {"name": "x"}}]),
            await call_error(client, "save_build", name="../escape"),
        )

    gem, code, url, what_if, save = session(scenario)
    assert "search_gems" in gem
    assert code and url
    assert "not allowed" in what_if
    assert "escape" in save or "name" in save.lower()


def test_what_if_maps_tool_names_and_snake_case_args():
    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        await call(client, "add_skill_group", gems=["Arc"], set_main=True)
        before = await call(client, "get_stats", stats=["TotalDPS"])
        result = await call(
            client,
            "what_if",
            operations=[
                {"tool": "add_skill_group", "args": {"gems": ["Fireball"], "include_in_full_dps": True}},
                {"tool": "set_config", "args": {"values": {"usePowerCharges": True}}},
            ],
        )
        after = await call(client, "get_stats", stats=["TotalDPS"])
        return before, result, after

    before, result, after = session(scenario)
    assert result["kept"] is False and result["statChanges"]
    assert before == after


def test_guides_and_prompts():
    async def scenario(client):
        index = await client.read_resource("pob://guides")
        damage = await client.read_resource("pob://guides/damage")
        guide = await call(client, "guide", topic="ailments")
        prompts = (await client.list_prompts()).prompts
        prompt = await client.get_prompt("create_build", {"goal": "league starter"})
        ask = await client.get_prompt("improve_build", {})
        focused = await client.get_prompt("improve_build", {"focus": "survivability", "budget": "10 divines"})
        minmax = await client.get_prompt("minmax_build", {})
        fixed = await client.get_prompt("minmax_build", {"ascendancy": "Elementalist", "skill": "Arc"})
        return index, damage, guide, prompts, prompt, ask, focused, minmax, fixed

    index, damage, guide, prompts, prompt, ask, focused, minmax, fixed = session(scenario)
    topics = {t["topic"] for t in json.loads(index.contents[0].text)}
    assert {"workflow", "damage", "defences", "ailments", "items", "tree", "config", "skills", "modifiers"} <= topics
    assert {"archetypes", "progression", "economy", "endgame", "improve"} <= topics
    assert "Conversion" in damage.contents[0].text or "conversion" in damage.contents[0].text
    assert "Ignite" in json.dumps(guide)
    assert {p.name for p in prompts} == {"create_build", "improve_build", "review_build", "minmax_build"}
    assert "league starter" in prompt.messages[0].content.text
    assert "guide('progression')" in prompt.messages[0].content.text
    ask_text = ask.messages[0].content.text
    assert "ONE question" in ask_text and "survivability" in ask_text and "Wait for the answer" in ask_text
    focused_text = focused.messages[0].content.text
    assert "Focus: survivability" in focused_text and "10 divines" in focused_text
    assert "ONE question" not in focused_text
    minmax_text = minmax.messages[0].content.text
    assert "manage_loadouts(" in minmax_text and "price_build" in minmax_text
    assert "itemText" in minmax_text and "Shortlist" in minmax_text and "creator build" in minmax_text
    fixed_text = fixed.messages[0].content.text
    assert "Elementalist with Arc" in fixed_text and "Shortlist" not in fixed_text
    assert "manage_loadouts(" in prompt.messages[0].content.text
