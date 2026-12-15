"""Which game patch and league the vendored Path of Building models, read from its source tree."""

from __future__ import annotations

import re
from pathlib import Path

_TREE_LIST = re.compile(r"treeVersionList\s*=\s*\{([^}]*)\}", re.S)
_VERSION = re.compile(r"^VERSION\[([^\]]+)\]\[([^\]]+)\]", re.M)
_HEADER = re.compile(r"^--- (.+?) ---\s*$", re.M)
_SECTIONS = re.compile(r"^(New to|Fixed|User Interface|Accuracy|Other|Microtransaction)", re.I)
_PATCH_LEAGUE = re.compile(r"^(\d+\.\d+)\s*-\s*(.+)$")


def pob_game_version(root: Path) -> dict:
    """``{pobVersion, pobReleased, patch, league}`` for a PoB checkout; missing pieces are None."""
    out: dict = {"pobVersion": None, "pobReleased": None, "patch": None, "league": None}
    versions = root / "src" / "GameVersions.lua"
    if versions.is_file() and (match := _TREE_LIST.search(versions.read_text(encoding="utf-8", errors="replace"))):
        trees = [t for t in re.findall(r'"([^"]+)"', match.group(1)) if re.fullmatch(r"\d+_\d+", t)]
        if trees:
            out["patch"] = trees[-1].replace("_", ".")
    changelog = root / "changelog.txt"
    if changelog.is_file():
        text = changelog.read_text(encoding="utf-8", errors="replace")
        if match := _VERSION.search(text):
            out["pobVersion"], out["pobReleased"] = match.group(1), match.group(2).replace("/", "-")
        for header in _HEADER.findall(text):
            if _SECTIONS.match(header):
                continue
            if match := _PATCH_LEAGUE.match(header):
                out["league"] = match.group(2).strip()
                out["patch"] = out["patch"] or match.group(1)
            else:
                out["league"] = header.strip()
            break
    return out


def same_league(a: str | None, b: str | None) -> bool:
    """True when two league names refer to the same league ("Covens" and "Covens of Umbra")."""
    if not a or not b:
        return False
    x, y = a.lower().strip(), b.lower().strip()
    return x == y or x.startswith(y + " ") or y.startswith(x + " ") or x.split()[0] == y.split()[0]
