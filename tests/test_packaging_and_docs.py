"""Offline checks that packaging metadata and the wiki agree with the server's real surface."""

from __future__ import annotations

import asyncio
import importlib.util
import re
import sys
from pathlib import Path

import pytest

import pob_mcp
from pob_mcp import knowledge
from pob_mcp import server as pob_server

if sys.version_info >= (3, 11):
    import tomllib
else:
    tomllib = pytest.importorskip("tomli")

REPO = Path(__file__).resolve().parents[1]
WIKI = REPO / "wiki"
HOME = WIKI / "Home.md"
TOOLS_PAGE = WIKI / "MCP-Tools-and-Workflows.md"


@pytest.fixture(scope="module")
def pyproject() -> dict:
    return tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def surface() -> dict:
    tools = asyncio.run(pob_server.server.list_tools())
    prompts = asyncio.run(pob_server.server.list_prompts())
    return {
        "tools": {t.name for t in tools},
        "prompts": {p.name for p in prompts},
        "guides": {t["topic"] for t in knowledge.topics()},
        "toolsets": len(pob_server.TOOLSETS),
    }


def _counts(text: str) -> dict[str, int]:
    found = {}
    for key, pattern in (
        ("tools", r"(\d+) MCP tools"),
        ("toolsets", r"across (\d+) toolsets"),
        ("guides", r"(\d+) (?:bundled )?guides|(\d+) `pob://guides"),
    ):
        match = re.search(pattern, text)
        if match:
            found[key] = int(next(g for g in match.groups() if g))
    return found


@pytest.mark.parametrize("page", [HOME, TOOLS_PAGE], ids=lambda p: p.name)
def test_wiki_counts_match_server(page, surface):
    text = page.read_text(encoding="utf-8")
    counts = _counts(text)
    assert counts.get("tools") == len(surface["tools"])
    assert counts.get("toolsets") == surface["toolsets"]
    assert counts.get("guides") == len(surface["guides"])
    for prompt in surface["prompts"]:
        assert f"`{prompt}`" in text, f"{page.name} does not mention prompt {prompt}"


def test_tools_page_lists_every_tool_prompt_and_guide(surface):
    text = TOOLS_PAGE.read_text(encoding="utf-8")
    documented = set(re.findall(r"`([a-z_]+)`", text))
    assert surface["tools"] - documented == set()
    assert surface["guides"] - documented == set()
    section_counts = [int(n) for n in re.findall(r"^### .*?, (\d+) tools\)$", text, re.M)]
    assert len(section_counts) == surface["toolsets"]
    assert sum(section_counts) == len(surface["tools"])
    assert re.search(r"`create_build` \| [^|]*`budget=\"league start\"`", text)


def test_version_is_single_sourced(pyproject):
    project = pyproject["project"]
    assert "version" not in project
    assert project["dynamic"] == ["version"]
    path = pyproject["tool"]["hatch"]["version"]["path"]
    declared = re.search(r'^__version__ = "([^"]+)"$', (REPO / path).read_text(encoding="utf-8"), re.M)
    assert declared and declared.group(1) == pob_mcp.__version__


def test_license_and_build_backend_metadata(pyproject):
    project = pyproject["project"]
    assert project["license"] == "MIT"
    assert project["license-files"] == ["LICENSE"]
    assert not [c for c in project["classifiers"] if c.startswith("License ::")]
    assert "hatchling>=1.27" in pyproject["build-system"]["requires"]
    assert {"Homepage", "Repository", "Documentation", "Issues", "Changelog"} <= set(project["urls"])


def test_sdist_ships_only_source_tests_and_docs(pyproject):
    include = pyproject["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]
    roots = {entry.strip("/").split("/")[0] for entry in include}
    assert roots == {"src", "tests", "README.md", "LICENSE", "CHANGELOG.md"}
    assert all(entry.startswith("/") for entry in include), "unanchored patterns also match nested folders"
    for forbidden in (".rehab", "tools", "tools/rehab", ".agents", ".github", "vendor"):
        assert not any(entry.strip("/").startswith(forbidden) for entry in include)


def test_readme_links_are_absolute():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    relative = [link for link in re.findall(r"\]\(([^)]+)\)", text) if not link.startswith(("https://", "#"))]
    assert relative == []


def _load_sync_tool():
    spec = importlib.util.spec_from_file_location("sync_github_wiki", REPO / "tools" / "sync_github_wiki.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_wiki_sync_removes_stale_pages(tmp_path):
    sync = _load_sync_tool()
    source, clone = tmp_path / "wiki", tmp_path / "clone"
    source.mkdir()
    clone.mkdir()
    (source / "Home.md").write_text("new home", encoding="utf-8")
    (source / "Kept.md").write_text("kept", encoding="utf-8")
    (clone / "Home.md").write_text("old home", encoding="utf-8")
    (clone / "Retired-Page.md").write_text("stale", encoding="utf-8")
    (clone / "logo.png").write_bytes(b"\x89PNG")

    assert sync.render_pages(source, clone) == ["Home.md", "Kept.md"]
    assert sync.remove_stale_pages(source, clone) == ["Retired-Page.md"]
    assert sorted(p.name for p in clone.iterdir()) == ["Home.md", "Kept.md", "logo.png"]
    assert (clone / "Home.md").read_text(encoding="utf-8") == "new home"


def test_push_wiki_prunes_before_staging(tmp_path, monkeypatch):
    sync = _load_sync_tool()
    source = tmp_path / "wiki"
    source.mkdir()
    (source / "Home.md").write_text("home", encoding="utf-8")
    staged: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        if cmd[:2] == ["git", "clone"]:
            clone = Path(cmd[-1])
            clone.mkdir(parents=True)
            (clone / "Retired-Page.md").write_text("stale", encoding="utf-8")
        elif "add" in cmd:
            staged.append(sorted(p.name for p in Path(cmd[2]).glob("*.md")))
        return sync.subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(sync.subprocess, "run", fake_run)
    assert sync.push_wiki(source, "https://example.invalid/repo.wiki.git", "sync") == ["Home.md"]
    assert staged == [["Home.md"]]
