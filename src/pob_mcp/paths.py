"""Locations of the Path of Building source tree, cache data and build files."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

POB_REPO = "https://github.com/PathOfBuildingCommunity/PathOfBuilding.git"
POB_TESTED_REF = "v2.69.1"
PACKAGE_DIR = Path(__file__).resolve().parent
LUA_DIR = PACKAGE_DIR / "lua"
KNOWLEDGE_DIR = PACKAGE_DIR / "knowledge"


def home_dir() -> Path:
    """Per-user data directory (``POB_MCP_HOME`` or ``~/.pob-mcp``)."""
    return Path(os.environ.get("POB_MCP_HOME") or Path.home() / ".pob-mcp")


def _is_pob_root(path: Path) -> bool:
    return (path / "src" / "Launch.lua").is_file() and (path / "runtime" / "lua").is_dir()


def candidate_roots() -> list[Path]:
    """Places searched for a PoB checkout, most specific first."""
    roots = []
    if os.environ.get("POB_PATH"):
        roots.append(Path(os.environ["POB_PATH"]))
    roots.append(PACKAGE_DIR.parents[1] / "vendor" / "PathOfBuilding")
    roots.append(home_dir() / "PathOfBuilding")
    return roots


def is_installed_copy(path: Path) -> bool:
    """True for a desktop PoB installation, which must not be driven directly (it self-updates and owns user settings)."""
    return (path / "installed.cfg").exists() or (path / "src" / "installed.cfg").exists()


def find_pob_root() -> Path | None:
    """Return the first directory that looks like a PoB Community source checkout."""
    for root in candidate_roots():
        if _is_pob_root(root) and not is_installed_copy(root):
            return root.resolve()
    return None


def clone_pob(dest: Path | None = None, ref: str = POB_TESTED_REF) -> Path:
    """Shallow-clone PoB Community at ``ref`` (a tag or branch) into ``dest`` (default ``~/.pob-mcp/PathOfBuilding``)."""
    dest = dest or home_dir() / "PathOfBuilding"
    if _is_pob_root(dest):
        subprocess.run(["git", "-C", str(dest), "fetch", "--depth", "1", "origin", ref], check=True)
        subprocess.run(["git", "-C", str(dest), "checkout", "--detach", "FETCH_HEAD"], check=True)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--depth", "1", "--branch", ref, POB_REPO, str(dest)], check=True)
    return dest


def user_dir() -> Path:
    """Writable directory handed to PoB as its user path."""
    path = home_dir() / "user"
    path.mkdir(parents=True, exist_ok=True)
    return path


def builds_dir() -> Path:
    """Folder for saved builds: ``POB_BUILDS_DIR``, the desktop PoB folder if present, else the MCP home."""
    if os.environ.get("POB_BUILDS_DIR"):
        path = Path(os.environ["POB_BUILDS_DIR"])
    else:
        documents = Path.home() / "Documents" / "Path of Building" / "Builds"
        path = documents if documents.is_dir() else home_dir() / "builds"
    path.mkdir(parents=True, exist_ok=True)
    return path
