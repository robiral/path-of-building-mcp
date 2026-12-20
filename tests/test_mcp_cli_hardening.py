"""CLI hardening (setup, doctor, selftest, log level) and the MCP surface: argument validation, save names,
resource errors, character import, cross-references from guides and prompts, and smaller tools."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import anyio
import pytest
from mcp.server.mcpserver.exceptions import ResourceError, ToolError, UnexpectedResourceError
from price_fakes import NINJA_ROUTES, FakeHTTP

from conftest import requires_pob
from pob_mcp import __main__ as cli
from pob_mcp import app, engine as engine_module, knowledge, paths, prices, toolset_build, toolset_calc_data, toolset_prices
from pob_mcp import server as server_module
from pob_mcp.engine import PobError
from pob_mcp.paths import KNOWLEDGE_DIR
from pob_mcp.prices_ninja import LEAGUE_ENV
from test_server import call, call_error, session

PROMPT_ARGS = {
    "create_build": [{"goal": "league starter"}],
    "minmax_build": [{}, {"ascendancy": "Elementalist", "skill": "Arc"}],
    "improve_build": [{}, {"focus": "damage", "budget": "10 divines"}],
    "review_build": [{}],
}
CALL = re.compile(r"\b([a-z][a-z0-9_]*)\(([^()]*)\)")
WHAT_IF_OP = re.compile(r"""tool\s*:\s*\\?['"](\w+)\\?['"]\s*,\s*args\s*:\s*\{([^{}]*)\}""")
SNAKE = re.compile(r"\b([a-z][a-z0-9]*(?:_[a-z0-9]+)+)\b")
GUIDE_TOPIC = re.compile(r"""\bguide\(\s*\\?['"]([\w-]+)""")


def engine_test(fn):
    return pytest.mark.engine(requires_pob(fn))


def _surface():
    async def main():
        tools = {t.name: set(t.input_schema.get("properties", {})) for t in await server_module.server.list_tools()}
        texts = {}
        for name, variants in PROMPT_ARGS.items():
            for i, args in enumerate(variants):
                result = await server_module.server.get_prompt(name, args)
                texts[f"prompt {name}#{i}"] = "\n".join(m.content.text for m in result.messages)
        return tools, texts

    tools, texts = anyio.run(main)
    texts["INSTRUCTIONS"] = server_module.server.instructions
    texts.update({f"guide {p.name}": p.read_text(encoding="utf-8") for p in sorted(KNOWLEDGE_DIR.glob("*.md"))})
    return tools, texts


def test_guides_instructions_and_prompts_only_reference_real_tools_and_arguments():
    tools, texts = _surface()
    assert server_module.server.instructions == app.INSTRUCTIONS
    assert {p.name for p in anyio.run(server_module.server.list_prompts)} == set(PROMPT_ARGS)
    all_params = set().union(*tools.values())
    topics = {t["topic"] for t in knowledge.topics()}
    problems = []
    for source, text in texts.items():
        problems += [f"{source}: unknown tool or argument '{w}'" for w in SNAKE.findall(text) if w not in tools and w not in all_params]
        for tool, inner in CALL.findall(text):
            bad = set(re.findall(r"\b([A-Za-z_]\w*)\s*=", inner)) - tools.get(tool, set()) if tool in tools else set()
            problems += [f"{source}: {tool}() has no argument '{kw}'" for kw in sorted(bad)]
        for tool, body in WHAT_IF_OP.findall(text):
            keys = [part.split(":")[0].strip() for part in re.sub(r"\[[^\]]*\]", "", body).split(",") if part.strip()]
            if tool not in toolset_calc_data.WHAT_IF_TOOLS:
                problems.append(f"{source}: what_if cannot run '{tool}'")
            problems += [f"{source}: what_if {tool} has no argument '{k}'" for k in keys if k not in tools.get(tool, set())]
        problems += [f"{source}: no guide topic '{t}'" for t in GUIDE_TOPIC.findall(text) if t not in topics]
    assert not problems, "\n".join(problems)
    for source in ("prompt improve_build#0", "prompt improve_build#1", "prompt review_build#0"):
        assert all(name in texts[source] for name in ("league_info", "price_check", "trade_search", "price_build", "guide('economy')"))


def test_what_if_tools_are_registered_with_their_parameters():
    for tool in toolset_calc_data.WHAT_IF_TOOLS:
        assert toolset_calc_data.what_if_params(tool), tool
    assert "nodes" in toolset_calc_data.what_if_params("allocate_passives")


@pytest.mark.parametrize("op", [
    {"tool": "allocate_passives", "args": {"nodez": ["Arcane Potency"]}},
    {"tool": "add_skill_group", "args": {"gems": ["Arc"], "setMian": True}},
    {"tool": "equip_unique", "args": {"name": "Kaom's Heart", "extraMods": "x"}},
])
def test_what_if_rejects_unknown_arguments_before_touching_the_engine(op):
    with pytest.raises(ToolError, match=r"has no argument .*Allowed: ") as err:
        toolset_calc_data._what_if_operation(1, op)
    assert repr(next(iter(op["args"].keys() - {"gems", "name"}))) in str(err.value)


def test_what_if_accepts_snake_and_camel_case_arguments():
    snake = toolset_calc_data._what_if_operation(1, {"tool": "add_skill_group", "args": {"gems": ["Arc"], "set_main": True}})
    camel = toolset_calc_data._what_if_operation(1, {"tool": "add_skill_group", "args": {"gems": ["Arc"], "setMain": True}})
    assert snake == camel == {"method": "skills_add_group", "args": {"gems": ["Arc"], "setMain": True}}
    unique = toolset_calc_data._what_if_operation(2, {"tool": "equip_unique", "args": {"name": "X", "extra_mods": "y"}})
    assert unique["args"] == {"name": "X", "text": "y"}


@pytest.mark.parametrize("name", ["CON", "con.txt", "Nul", "folder/PRN", "AUX.xml", "COM1", "lpt9.build", "COM\u00b9",
                                  ".hidden", "trailing.", "a/ b", "a /b", "a/b.", "../escape", "a/./b"])
def test_save_names_reject_device_names_and_edge_dots_or_spaces(name):
    with pytest.raises(ToolError, match="Windows device name"):
        toolset_build._saved_path(name)


@pytest.mark.parametrize("name", ["My Build", "folder/Arc v1.2", "CONSOLE", "COM10", "Nuller", "con-test", "a.b/c d", " padded "])
def test_save_names_accept_ordinary_names(name):
    assert toolset_build._saved_path(name).name.endswith(".xml")


def test_build_summary_resource_reports_engine_failure_as_resource_error(monkeypatch):
    async def broken(method, **_args):
        raise ToolError("Path of Building engine unavailable: boom")

    monkeypatch.setattr(server_module, "run_text", broken)
    with pytest.raises(ResourceError, match="engine unavailable: boom") as err:
        anyio.run(server_module.server.read_resource, "pob://build/summary")
    assert not isinstance(err.value, UnexpectedResourceError)


def test_log_level_rejects_unknown_values_without_traceback(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--log-level", "LOUD", "doctor"])
    err = capsys.readouterr().err
    assert exc.value.code == 2 and "invalid choice: 'LOUD'" in err and "Traceback" not in err
    assert cli._log_level("debug") == "DEBUG"


def _setup_with(monkeypatch, tmp_path, active, clone=None):
    root = tmp_path / "new"
    monkeypatch.setattr(paths, "clone_pob", clone or (lambda dest, ref: root))
    monkeypatch.setattr(paths, "find_pob_root", lambda: active)
    return cli.main(["setup", "--dest", str(root)]), root.resolve()


def test_setup_warns_when_another_checkout_shadows_the_new_one(monkeypatch, tmp_path, capsys):
    shadow = (tmp_path / "vendor").resolve()
    code, root = _setup_with(monkeypatch, tmp_path, shadow)
    err = capsys.readouterr().err
    assert code == 0 and f"will load {shadow}, not {root}" in err and f"POB_PATH={root}" in err and "--dest" in err
    code, root = _setup_with(monkeypatch, tmp_path, (tmp_path / "new").resolve())
    assert code == 0 and "Warning" not in capsys.readouterr().err
    code, root = _setup_with(monkeypatch, tmp_path, None)
    assert code == 0 and f"Set POB_PATH={root}" in capsys.readouterr().err


@pytest.mark.parametrize(("error", "message"), [
    (FileNotFoundError(2, "No such file or directory", "git"), "cannot run git"),
    (subprocess.CalledProcessError(128, ["git", "clone", "x"]), "'git clone x' exited with status 128"),
    (PermissionError(13, "Permission denied", "dest"), "Permission denied"),
])
def test_setup_reports_git_and_filesystem_failures_cleanly(monkeypatch, tmp_path, capsys, error, message):
    def clone(dest, ref):
        raise error

    code, _ = _setup_with(monkeypatch, tmp_path, None, clone)
    err = capsys.readouterr().err
    assert code == 1 and message in err and "Traceback" not in err


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True)


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_doctor_reports_active_ref_and_modelled_game_version(monkeypatch, tmp_path, capsys):
    root = tmp_path / "pob"
    (root / "src").mkdir(parents=True)
    (root / "src" / "GameVersions.lua").write_text('treeVersionList = { "3_29", "3_30" }\n', encoding="utf-8")
    (root / "changelog.txt").write_text("VERSION[2.69.1][2026/12/06]\n\n--- Covens of Umbra ---\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "x")
    _git(root, "tag", paths.POB_TESTED_REF)
    monkeypatch.setattr(paths, "find_pob_root", lambda: root)
    assert cli.main(["doctor"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["activePobRef"] == paths.POB_TESTED_REF and info["activePobIsTested"] is True
    assert info["pobGame"]["patch"] == "3.30" and info["pobGame"]["league"] == "Covens of Umbra"
    _git(root, "commit", "-q", "--allow-empty", "-m", "y")
    assert paths.pob_ref(root)["matchesTested"] is False
    assert paths.pob_ref(tmp_path) == {"ref": None, "commit": None, "matchesTested": None}


class FakeEngine:
    boot_seconds = 0.5

    def __init__(self, values, error=None):
        self.values, self.error, self.closed = values, error, False

    def wait_ready(self):
        return None

    def call(self, method, **_args):
        if self.error and method == "tree_allocate":
            raise self.error
        if method == "build_info":
            return {"mainSkill": "Arc", "sidebar": ["Hit DPS: 3,000"]}
        return {"values": self.values} if method == "calc_stats" else {}

    def shutdown(self):
        self.closed = True


@pytest.mark.parametrize(("values", "error", "code"), [
    ({"TotalDPS": 3000.0, "Speed": 1.6}, None, 0),
    ({"TotalDPS": 0, "Speed": 1.6}, None, 1),
    ({"TotalDPS": 3000.0, "Speed": None}, None, 1),
    ({"TotalDPS": 3000.0, "Speed": 1.6}, PobError("Unknown node"), 1),
])
def test_selftest_checks_arc_numbers_and_always_shuts_down(monkeypatch, capsys, values, error, code):
    fake = FakeEngine(values, error)
    monkeypatch.setattr(engine_module, "PobEngine", lambda: fake)
    assert cli.main(["selftest"]) == code
    assert fake.closed
    if not error:
        report = json.loads(capsys.readouterr().out)
        assert report["ok"] is (code == 0) and report["mainSkill"] == "Arc"


def test_selftest_without_pob_fails_cleanly(monkeypatch, capsys):
    def missing():
        raise PobError("Path of Building source not found.")

    monkeypatch.setattr(engine_module, "PobEngine", missing)
    assert cli.main(["selftest"]) == 1
    assert "source not found" in capsys.readouterr().err


GEM = {"typeLine": "Cleave", "support": False, "socket": 0, "properties": [{"name": "Level", "values": [["20", 0]]}]}
BODY = {"inventoryId": "BodyArmour", "frameType": 2, "name": "Doom Shell", "typeLine": "Glorious Plate",
        "baseType": "Glorious Plate", "ilvl": 84, "identified": True, "explicitMods": ["+90 to maximum Life"],
        "sockets": [{"group": 0, "attr": "S", "sColour": "R"}], "socketedItems": [GEM]}


def _allocated_ids(result):
    return sorted(node["id"] for key in ("Normal", "Notable", "Keystone") for node in result[key])


@engine_test
def test_import_character_json_round_trips_tree_items_and_gems():
    async def scenario(client):
        await call(client, "new_build", class_name="Marauder", ascendancy="Juggernaut", level=90)
        await call(client, "allocate_passives", nodes=["Heart of Oak"])
        hashes = _allocated_ids(await call(client, "allocated_passives", detail=True))
        await call(client, "new_build", class_name="Witch", level=20)
        items = {"items": [BODY], "character": {"name": "W2", "class": "Juggernaut", "league": "Standard", "level": 85}}
        info = await call(client, "import_character_json", items_json=items, passives_json=json.dumps({"hashes": hashes}))
        return hashes, info, _allocated_ids(await call(client, "allocated_passives", detail=True)), await call(client, "list_items"), \
            await call(client, "list_skills"), await call_error(client, "import_character_json", items_json="{nope")

    hashes, info, imported, items, skills, bad = session(scenario)
    assert len(hashes) > 5 and imported == hashes
    assert (info["className"], info["ascendancy"], info["level"]) == ("Marauder", "Juggernaut", 85)
    assert [e["item"]["name"] for e in items["equipped"] if e["slot"] == "Body Armour"] == ["Doom Shell, Glorious Plate"]
    assert "Cleave" in json.dumps(skills)
    assert "items_json is not valid JSON" in bad


@engine_test
def test_mcp_rejects_bad_what_if_arguments_and_unsafe_save_names():
    async def scenario(client):
        await call(client, "new_build", class_name="Witch", level=90)
        return (
            await call_error(client, "what_if", operations=[{"tool": "allocate_passives", "args": {"nodez": ["Arcane Potency"]}}]),
            await call_error(client, "save_build", name="CON"),
            await call_error(client, "save_build", name="builds/trailing."),
        )

    what_if, device, dotted = session(scenario)
    assert "'nodez'" in what_if and "nodes" in what_if
    assert "Windows device name" in device and "Windows device name" in dotted


@engine_test
def test_classes_saved_builds_skill_groups_and_spectres():
    async def scenario(client):
        classes = await call(client, "list_classes")
        await call(client, "new_build", class_name="Witch", ascendancy="Necromancer", level=90, name="W2 Saved")
        await call(client, "add_skill_group", gems=["Arc"], set_main=True)
        await call(client, "add_skill_group", gems=["Raise Spectre"])
        spectre = await call(client, "add_spectre", name="Kitava's Herald")
        before = await call(client, "list_skills")
        await call(client, "remove_skill_group", index=1)
        after = await call(client, "list_skills")
        saved = await call(client, "save_build", name="w2-hardening/Arc Saved", overwrite=True)
        listed = await call(client, "list_saved_builds", query="arc saved")
        await call(client, "new_build", class_name="Marauder", level=1)
        loaded = await call(client, "load_build", saved_build="w2-hardening/Arc Saved")
        return classes, spectre, before, after, saved, listed, loaded

    classes, spectre, before, after, saved, listed, loaded = session(scenario)
    assert "Elementalist" in json.dumps(classes) and "Juggernaut" in json.dumps(classes)
    assert any("Kitava" in s for s in spectre["spectreList"])
    assert "Arc" in json.dumps(before) and "Arc" not in json.dumps(after) and "Raise Spectre" in json.dumps(after)
    assert saved["saved"].endswith("Arc Saved.xml") and "w2-hardening/Arc Saved" in listed["builds"]
    assert (loaded["className"], loaded["ascendancy"], loaded["name"]) == ("Witch", "Necromancer", "Arc Saved")


@engine_test
def test_league_info_and_poedb_page_with_network_faked(monkeypatch):
    monkeypatch.delenv(LEAGUE_ENV, raising=False)
    monkeypatch.setattr(toolset_prices, "_ninja", prices.Ninja(request=FakeHTTP(NINJA_ROUTES)))
    fetched = []

    def page_html(url, max_bytes=None):
        fetched.append(url)
        return "<html><body><h1>Arc W2</h1><p>Arc chains between enemies.</p><table><tr><td>Level</td><td>20</td></tr></table></body></html>"

    monkeypatch.setattr(toolset_calc_data._poedb, "_fetch_text", page_html)

    async def scenario(client):
        return await call(client, "league_info"), await call(client, "poedb_page", page="Arc_W2_Hardening", find="chains")

    league, page = session(scenario)
    assert league["currentLeague"] == "Covens" and "Standard" in league["tradeLeagues"]
    assert league["pob"]["pobVersion"] and isinstance(league["warnings"], list)
    assert fetched == ["https://poedb.tw/us/Arc_W2_Hardening"] and "Arc chains between enemies." in page["text"]
