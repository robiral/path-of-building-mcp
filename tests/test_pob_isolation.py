"""Test startup must isolate both write roots while preserving source discovery."""

import runpy
from pathlib import Path

from pob_mcp import paths


def test_inherited_output_directories_stay_untouched(monkeypatch, tmp_path):
    home = tmp_path / "home"
    builds = tmp_path / "builds"
    source = home / "PathOfBuilding"
    (source / "src").mkdir(parents=True)
    (source / "src/Launch.lua").touch()
    (source / "runtime/lua").mkdir(parents=True)
    builds.mkdir()
    monkeypatch.setenv("POB_MCP_HOME", str(home))
    monkeypatch.setenv("POB_BUILDS_DIR", str(builds))
    monkeypatch.setenv("POB_PATH", "")
    monkeypatch.setattr(paths, "PACKAGE_DIR", tmp_path / "package/src/pob_mcp")
    session = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
    assert paths.find_pob_root() == source
    assert paths.home_dir() == session["_HOME"]
    assert paths.builds_dir() == session["_HOME"] / "builds"
    paths.user_dir().joinpath("probe.txt").write_text("test")
    paths.builds_dir().joinpath("probe.xml").write_text("test")
    assert list(home.iterdir()) == [source]
    assert not list(builds.iterdir())
