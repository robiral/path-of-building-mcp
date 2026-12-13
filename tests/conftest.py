"""Shared fixtures: one booted PoB engine per test session, sandboxed to a temporary home."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_HOME = Path(tempfile.mkdtemp(prefix="pob-mcp-test-"))
os.environ.setdefault("POB_MCP_HOME", str(_HOME))
os.environ.setdefault("POB_BUILDS_DIR", str(_HOME / "builds"))

from pob_mcp import paths  # noqa: E402


def pob_available() -> bool:
    return paths.find_pob_root() is not None


requires_pob = pytest.mark.skipif(not pob_available(), reason="Path of Building source not found (run pob-mcp setup)")


@pytest.fixture(scope="session")
def engine():
    if not pob_available():
        pytest.skip("Path of Building source not found")
    from pob_mcp.engine import PobEngine

    eng = PobEngine()
    eng.wait_ready()
    yield eng
    eng.shutdown()


@pytest.fixture()
def witch(engine):
    """A fresh level 90 Elementalist with Arc as the main skill."""
    engine.call("build_new", className="Witch", ascendancy="Elementalist", level=90)
    engine.call("skills_add_group", gems=["Arc", "Lightning Penetration", "Added Lightning Damage"], setMain=True)
    return engine


def lua_exec(engine, code: str):
    """Run raw Lua on the engine thread (test-only; the server never exposes this)."""
    return engine._executor.submit(engine._lua.execute, code.encode()).result()
