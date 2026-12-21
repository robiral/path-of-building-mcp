"""Failed mutations leave no trace, loadouts keep their items, and the Lua sandbox refuses its remaining escapes."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from conftest import lua_exec
from pob_mcp import paths

pytestmark = pytest.mark.engine

BODY = "Rarity: Rare\nHardening Coat\nVaal Regalia\nItem Level: 84\n+95 to maximum Life"
NOTABLE = "Arcanist's Dominion"


def _lua(engine, code: str):
    result = lua_exec(engine, code)
    return result.decode() if isinstance(result, bytes) else result


def _history(engine) -> int:
    return engine.call("build_info")["historyDepth"]


def _active(engine) -> str:
    return next(entry["name"] for entry in engine.call("build_loadout_list")["loadouts"] if entry["active"])


@pytest.fixture()
def staged(witch):
    """The witch with a body armour and an 'Act 1' loadout copied from the default one, which is active."""
    witch.call("items_equip", text=BODY, slot="Body Armour")
    witch.call("tree_allocate", nodes=[NOTABLE])
    witch.call("build_loadout_new", name="Act 1")
    return witch


def test_failed_mutation_restores_build_and_history(witch):
    depth = _history(witch)
    with pytest.raises(Exception, match="Unknown secondary"):
        witch.call("build_set_character", ascendancy="Necromancer", secondaryAscendancy="Nope")
    assert witch.call("build_info")["ascendancy"] == "Elementalist"
    assert _history(witch) == depth
    witch.call("build_set_character", ascendancy="Necromancer")
    assert witch.call("build_info")["ascendancy"] == "Necromancer"


def test_failed_mutation_keeps_a_full_undo_history(witch):
    for index in range(41):
        witch.call("build_notes", text=f"note {index}")
    stack = witch.call("build_history")["undoStack"]
    with pytest.raises(Exception, match="Provide at least one gem"):
        witch.call("skills_add_group", gems=[])
    assert witch.call("build_history")["undoStack"] == stack and len(stack) == 40


def test_build_replacements_keep_the_build_when_they_fail(witch):
    depth = _history(witch)
    with pytest.raises(Exception, match="Unknown class"):
        witch.call("build_new", className="Nope")
    with pytest.raises(Exception, match="Unknown ascendancy"):
        witch.call("build_new", className="Ranger", ascendancy="Nope")
    with pytest.raises(Exception):
        witch.call("build_load_xml", xml="<PathOfBuilding><Build level=")
    info = witch.call("build_info")
    assert (info["className"], info["ascendancy"], info["mainSkill"]) == ("Witch", "Elementalist", "Arc")
    assert info["historyDepth"] == depth
    with pytest.raises(Exception, match="JSON object"):
        witch.call("build_import_character", itemsJson="{not json")
    assert _history(witch) == depth


def test_what_if_restores_history_when_the_reload_fails(witch):
    depth = _history(witch)
    _lua(witch, "local U = POBMCP.util; local real = U.loadXML; U.loadXML = function() U.loadXML = real; "
         "error('pob-mcp test reload failure', 0) end")
    with pytest.raises(Exception, match="test reload failure"):
        witch.call("calc_what_if", operations=[{"method": "config_set", "args": {"values": {"usePowerCharges": True}}}])
    assert _history(witch) == depth


def test_what_if_keeps_null_only_for_config_resets(witch):
    witch.call("config_set", values={"usePowerCharges": True})
    reset_op = {"method": "config_set", "args": {"values": {"usePowerCharges": None}}}
    reset = witch.call("calc_what_if", operations=[reset_op])
    assert reset["operations"][0]["result"]["options"][0]["isSet"] is False
    witch.call("calc_what_if", keep=True, operations=[
        {"method": "skills_add_group", "args": {"gems": ["Frostbolt"], "includeInFullDPS": None}},
    ])
    assert witch.call("skills_list")["groups"][-1]["includeInFullDPS"] is False


def test_removing_an_item_keeps_it_for_other_loadouts(staged):
    removed = staged.call("items_remove", slot="Body Armour")
    assert removed["keptForOtherLoadouts"] is True
    assert {user["kind"] for user in removed["usedBy"]} == {"itemSet"}
    assert "Body Armour" not in [entry["slot"] for entry in staged.call("items_list")["equipped"]]
    staged.call("build_loadout_switch", name="Default")
    equipped = {entry["slot"]: entry["item"]["name"] for entry in staged.call("items_list")["equipped"]}
    assert equipped["Body Armour"].startswith("Hardening Coat")


def test_removing_an_item_no_loadout_uses_deletes_it(witch):
    witch.call("items_equip", text=BODY, slot="Body Armour")
    removed = witch.call("items_remove", slot="Body Armour")
    assert "keptForOtherLoadouts" not in removed
    listing = witch.call("items_list")
    assert not [item for item in listing["unequipped"] if item["name"].startswith("Hardening Coat")]


def test_loadout_read_matches_the_lists_without_switching(staged):
    staged.call("skills_add_group", gems=["Frostbolt"])
    depth, xml = _history(staged), staged.call("build_export")["xml"]
    active = staged.call("build_loadout_read")
    assert active["loadout"] == "Act 1"
    listed = [dict(entry["item"], slot=entry["slot"]) for entry in staged.call("items_list", detail=True)["equipped"]]
    assert active["items"] == listed
    assert active["skills"] == staged.call("skills_list")["groups"]
    other = staged.call("build_loadout_read", name="default")
    assert other["loadout"] == "Default"
    assert [gem["name"] for group in other["skills"] for gem in group["gems"]] == ["Arc", "Lightning Penetration",
                                                                                 "Added Lightning Damage"]
    body = next(item for item in other["items"] if item["slot"] == "Body Armour")
    assert {"name", "base", "rarity", "implicits", "explicits", "enchants", "raw"} <= set(body)
    assert all({"enabled", "gems", "displayLabel"} <= set(group) for group in other["skills"])
    assert (_history(staged), _active(staged), staged.call("build_export")["xml"]) == (depth, "Act 1", xml)
    with pytest.raises(Exception, match="Unknown loadout 'Nope'"):
        staged.call("build_loadout_read", name="Nope")


def test_deleting_down_to_linked_loadouts(staged):
    staged.call("build_loadout_new", name="Act 2")
    staged.call("tree_deallocate", nodes=[NOTABLE])
    lua_exec(staged, 'local b = POBMCP.util.build(); b:RenameLoadout("Act 1", "Act 1 {1}"); '
             'b:RenameLoadout("Act 2", "Act 2 {2}")')
    staged.call("build_loadout_switch", name="Default")
    deleted = staged.call("build_loadout_delete", name="Default")
    assert deleted["active"] == "Act 1 {1}" and _active(staged) == "Act 1 {1}"
    assert [entry["name"] for entry in deleted["loadouts"]] == ["Act 1 {1}", "Act 2 {2}"]
    assert NOTABLE in [node["name"] for node in staged.call("tree_allocated")["Notable"]]


def test_toggle_with_enabled_false_disables(witch):
    witch.call("config_custom_mods", text="+40 to maximum Life", title="Life")
    for _ in range(2):
        blocks = witch.call("config_custom_mods", mode="toggle", title="Life", enabled=False)["blocks"]
        assert next(block for block in blocks if block["title"] == "Life")["enabled"] is False


def test_spectres_come_from_the_spectre_list(witch):
    with pytest.raises(Exception, match="not found"):
        witch.call("skills_add_spectre", name="Raised Zombie")
    shared = _lua(witch, "local seen, names = {}, {}; for id, s in pairs(POBMCP.util.build().data.spectres) do "
                  "if seen[s.name] then names[#names + 1] = s.name end; seen[s.name] = id end; table.sort(names); "
                  "return names[1]")
    with pytest.raises(Exception, match="pass one of these ids"):
        witch.call("skills_add_spectre", name=shared)
    spectre_id = _lua(witch, f'for id, s in pairs(POBMCP.util.build().data.spectres) do if s.name == "{shared}" then '
                      "return id end end")
    assert spectre_id in witch.call("skills_add_spectre", name=spectre_id)["spectreList"]


def test_mastery_on_an_unreachable_node_fails(witch):
    unreachable = _lua(witch, "for id, node in pairs(POBMCP.util.build().spec.nodes) do if node.type == 'Mastery' "
                       "and not node.alloc and node.masteryEffects and node.masteryEffects[1] then node.path = nil; "
                       "return id end end")
    depth = _history(witch)
    with pytest.raises(Exception, match="cannot be connected"):
        witch.call("tree_set_mastery", node=unreachable, effect="1")
    assert _history(witch) == depth
    assert witch.call("tree_allocated")["counts"]["Mastery"] == 0


def test_coverage_skips_the_inactive_weapon_set(witch):
    wand = "Rarity: Rare\nX\nImbued Wand\nItem Level: 84\nHardening nonsense modifier line"
    witch.call("items_equip", text=wand, slot="Weapon 1 Swap")
    findings = witch.call("data_coverage", scope="build", limit=500)["findings"]
    assert not [found for found in findings if "Swap" in found["name"]]
    witch.call("items_equip", text=wand, slot="Weapon 1")
    findings = witch.call("data_coverage", scope="build", limit=500)["findings"]
    assert [found for found in findings if "Weapon 1" in found["name"]]


def test_repeat_estimates_tolerate_missing_skill_flags(witch):
    how = _lua(witch, "local U = POBMCP.util; local player, out = U.env().player, U.output(); "
               "local skill, dps = player.mainSkill, out.TotalDPS; player.mainSkill = {}; "
               "local ok, plain = pcall(U.gapEstimate, 'Mines can be Detonated an additional time', 'x', true); "
               "player.mainSkill, out.TotalDPS = { skillFlags = { mine = true } }, nil; "
               "local okMine, mine = pcall(U.gapEstimate, 'Mines can be Detonated an additional time', 'x', true); "
               "player.mainSkill, out.TotalDPS = skill, dps; "
               "return tostring(ok and plain.how) .. '|' .. tostring(okMine and mine.values.dpsWithRepeats)")
    assert how.startswith("make a mine skill") and how.endswith("|0")


def test_craft_check_search_is_capped(engine):
    engine.call("build_new", className="Witch", level=90)
    text = "Rarity: Rare\nX\nVaal Regalia\nItem Level: 84\n+95 to maximum Life\n+40% to Fire Resistance"
    assert "truncated" not in engine.call("items_equip", text=text, slot="Body Armour")["craftCheck"]
    try:
        lua_exec(engine, "POBMCP.util.craftSearchSteps = 1")
        check = engine.call("items_equip", text=text, slot="Body Armour")["craftCheck"]
    finally:
        lua_exec(engine, "POBMCP.util.craftSearchSteps = 50000")
    assert check["truncated"] is True and "legal" in check


def test_unnamed_snapshots_skip_taken_names(witch):
    count = len(witch.call("build_snapshot", name="hardening probe")["snapshots"])
    witch.call("build_snapshot", name=f"snapshot {count + 2}")
    assert witch.call("build_snapshot")["saved"] == f"snapshot {count + 3}"


def test_relative_data_dirs_resolve_before_boot(monkeypatch, tmp_path):
    from pob_mcp.engine import PobEngine

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("POB_MCP_HOME", "rel-home")
    monkeypatch.setenv("POB_BUILDS_DIR", "rel-builds")
    monkeypatch.setattr(PobEngine, "_boot", lambda self: None)
    eng = PobEngine(pob_root=Path("pob"))
    eng.wait_ready()
    eng.shutdown()
    base = tmp_path.resolve()
    assert (eng.home, eng.user, eng.builds) == (base / "rel-home", base / "rel-home" / "user", base / "rel-builds")
    assert eng.pob_root == base / "pob"
    assert os.environ["POB_MCP_HOME"] == str(base / "rel-home")


def _bare_host(src: str, runtime: str, sandbox: str):
    """host.lua's sandbox in a bare LuaJIT state, stopped where it would start booting PoB."""
    from lupa.luajit21 import LuaError, LuaRuntime

    lua = LuaRuntime(encoding=None, register_eval=False, register_builtins=False)
    g = lua.globals()
    dirs = {"SRC": src, "RUNTIME": runtime, "USER": sandbox + "/user", "SANDBOX": sandbox,
            "SHIM": (paths.LUA_DIR / "utf8_shim.lua").as_posix()}
    for name, value in dirs.items():
        g[f"POBMCP_{name}".encode()] = value.encode()
    g[b"POBMCP_LOADSRC"] = lambda path: b"error('pob-mcp test stop', 0)"
    with pytest.raises(LuaError, match="test stop"):
        lua.execute((paths.LUA_DIR / "host.lua").read_bytes())
    return lua


@pytest.fixture()
def host(tmp_path):
    """A bare host whose PoB sources sit inside the data directory, as setup installs them by default."""
    home = tmp_path / "home"
    root = (home / "PathOfBuilding").as_posix()
    return _bare_host(root + "/src", root + "/runtime", home.as_posix()), home


def _host_value(lua, expression: str):
    result = lua.execute(f"return {expression}".encode())
    return result.decode() if isinstance(result, bytes) else result


def test_host_keeps_pob_sources_read_only_inside_the_sandbox(host):
    lua, home = host
    src = (home / "PathOfBuilding" / "src").as_posix()
    runtime = (home / "PathOfBuilding" / "runtime").as_posix()
    assert _host_value(lua, f'POBMCP_WRITABLE("{home.as_posix()}/user/settings.xml")') is True
    assert _host_value(lua, f'POBMCP_WRITABLE("{src}/Settings.xml")') is False
    assert _host_value(lua, f'POBMCP_WRITABLE("{runtime}/lua/x.lua")') is False
    assert _host_value(lua, f'POBMCP_WRITABLE("{home.as_posix().upper()}/user/x")') is (os.name == "nt")


def test_host_case_folds_only_drive_letter_paths():
    lua = _bare_host("/opt/pob/src", "/opt/pob/runtime", "/Data/Home")
    assert _host_value(lua, 'POBMCP_WRITABLE("/Data/Home/user/x")') is True
    assert _host_value(lua, 'POBMCP_WRITABLE("/data/home/user/x")') is False


def test_host_blocks_remaining_escapes(host):
    lua, home = host
    target = home / "PathOfBuilding" / "src" / "probe.txt"
    target.parent.mkdir(parents=True)
    assert _host_value(lua, f'(pcall(io.output, "{target.as_posix()}"))') is False
    assert not target.exists()
    assert _host_value(lua, f'(pcall(io.input, "{target.as_posix()}"))') is False
    assert "os.exit is disabled" in _host_value(lua, "select(2, pcall(os.exit, 0))")
    assert "stdin" in _host_value(lua, "select(2, loadfile(nil))")
    assert _host_value(lua, "(pcall(dofile))") is False
    assert _host_value(lua, "load(string.dump(function() return 1 end)) == nil") is True
    assert _host_value(lua, "loadstring(string.dump(function() return 1 end)) == nil") is True
    assert _host_value(lua, 'load("return 7")()') == 7
