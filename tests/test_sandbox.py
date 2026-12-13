"""The embedded Lua runtime cannot write outside its sandbox, spawn processes or reach Python internals."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from conftest import lua_exec
from pob_mcp import paths

pytestmark = pytest.mark.engine


def lua_value(engine, expression: str):
    result = lua_exec(engine, f"return {expression}")
    return result.decode() if isinstance(result, bytes) else result


def test_write_outside_sandbox_blocked(engine):
    target = (paths.find_pob_root() / "src" / "pobmcp_probe.txt").as_posix()
    assert lua_value(engine, f'io.open("{target}", "w") == nil') is True
    assert not (paths.find_pob_root() / "src" / "pobmcp_probe.txt").exists()


def test_traversal_out_of_sandbox_blocked(engine):
    escape = (paths.home_dir().resolve() / ".." / "pobmcp_escape.txt").as_posix()
    assert lua_value(engine, f'POBMCP_WRITABLE("{escape}")') is False
    assert lua_value(engine, f'io.open("{escape}", "w") == nil') is True


def test_write_inside_sandbox_allowed(engine):
    target = (paths.home_dir().resolve() / "probe.txt").as_posix()
    assert lua_value(engine, f'(function() local f = io.open("{target}", "w"); f:write("ok"); f:close(); return true end)()')
    assert (paths.home_dir() / "probe.txt").read_text() == "ok"


def test_process_and_native_escapes_disabled(engine):
    assert lua_value(engine, 'select(2, os.execute("echo hi"))') == "pob-mcp: process execution is disabled"
    assert lua_value(engine, "io.popen == nil") is True
    assert lua_value(engine, 'os.remove("C:/Windows/win.ini") == nil') is True
    assert lua_value(engine, "python == nil") is True


def test_native_modules_unavailable(engine):
    assert lua_value(engine, '(pcall(require, "ffi"))') is False
    assert lua_value(engine, "package.loadlib == nil and package.cpath == ''") is True


def test_attribute_filter_blocks_python_internals(engine):
    from lupa import LuaError

    with pytest.raises((LuaError, AttributeError)):
        lua_exec(engine, "return POBMCP_LOG.__globals__")


def test_vendor_checkout_left_clean(engine):
    engine.call("build_new", className="Witch", level=90)
    root = paths.find_pob_root()
    if not (root / ".git").exists() or not shutil.which("git"):
        pytest.skip("vendor checkout is not a git clone")
    status = subprocess.run(["git", "status", "--short"], cwd=root, capture_output=True, text=True, check=True)
    assert status.stdout.strip() == ""
