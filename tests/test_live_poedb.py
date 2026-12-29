"""PoB's passive text matches poedb for every keystone, notable, ascendancy node and mastery effect.

Opt-in: POB_MCP_LIVE_TESTS=1. Reads poedb's list pages (Keystone, Notable, one per ascendancy and bloodline, one per
mastery type) and compares each node's stat lines in both directions.
"""

from __future__ import annotations

import collections
import os
import re
import time

import pytest

pytestmark = [
    pytest.mark.engine,
    pytest.mark.network,
    pytest.mark.skipif(os.environ.get("POB_MCP_LIVE_TESTS") != "1", reason="set POB_MCP_LIVE_TESTS=1 to run network tests"),
]

MARKERS = ("Oils:", "Ascendancy:", "Bloodline:")
SKIP = re.compile(r"^(\(|Oils:|Ascendancy:|Bloodline:|Character:|Radius:|Quantity:)")
END = re.compile(r"^(#+ )?(Edit|ID|Tags|Community Wiki|Wikis Content.*)$")
SECTION_END = re.compile(r"^(Cluster|Timeless) Jewel (Keystone|Notable) /\d+$")
PHRASING = [(r"\ban additional\b", "1 additional"), (r"\beach second\b", "every 1 second"), (r"\bgrant level \d+ ", "grant ")]
# WHY: poedb lists only the trigger line of this mastery effect; PoB's tree data also has the granted-skill line.
KNOWN_POEDB_OMISSIONS = {("Mine Mastery", "Grants Level 1 Detonate Mines")}
_FURY = "Non-Damaging Elemental Ailments you inflict spread to nearby enemies within 2 metres"
_RAMAKO_EXTRA = "Enemy Monsters within 6 metres have no Fire Resistance against Damage over Time while you are Stationary"


def _words(text: str) -> str:
    """Lowercase words with plural 's' dropped and equivalent phrasings unified."""
    words = re.sub(r"[^a-z0-9%+\-. ]+", " ", text.lower().replace("’", "'")).split()
    words = [word[:-3] + "y" if len(word) > 4 and word.endswith("ies") else word for word in words]
    out = " ".join(word[:-1] if len(word) > 3 and word.endswith("s") else word for word in words)
    for pattern, replacement in PHRASING:
        out = re.sub(pattern, replacement, out)
    return out


def _covers(lines: list[str], other: list[str]) -> list[str]:
    """Lines not found in the other side's text; joining tolerates the two sides wrapping long lines differently."""
    joined = " " + " ".join(map(_words, other)) + " "
    return [line for line in lines if " " + _words(line) + " " not in joined]


def _matches_node(name: str, outcomes: list[tuple[list[str], list[str]]]) -> bool:
    for missing, extra in outcomes:
        if not missing and not extra:
            return True
        if name == "Mixed Munitions" and not missing and extra == ["Mycelial Growth"]:
            return True
        if name == "Ramako, Sun's Light" and not missing and _words(" ".join(extra)) == _words(_RAMAKO_EXTRA):
            return True
        if name == "Fury of Nature" and _words(" ".join(missing)) == _words(_FURY):
            if _words(" ".join(extra)) == _words(_FURY.replace("nearby", "other")):
                return True
    return False


def _blocks(text: str, known: set[str]) -> list[tuple[str, list[str]]]:
    lines = text.split("\n")
    out: list[tuple[str, list[str]]] = []
    current: list[str] | None = None
    for i, line in enumerate(lines):
        if SECTION_END.match(line):
            break
        following = lines[i + 1] if i + 1 < len(lines) else ""
        if line in known or following.startswith(MARKERS):
            current = []
            out.append((line, current))
        elif END.match(line):
            current = None
        elif current is not None and line.strip() and not SKIP.match(line):
            current.append(line)
    return out


def _stat_lines(stats: list[str]) -> list[str]:
    return [line for stat in stats for line in stat.split("\n") if line.strip()]


def test_every_passive_matches_poedb(engine):
    from pob_mcp.poedb import PoeDB

    poedb = PoeDB()
    engine.call("build_new", className="Scion", level=90)
    nodes = {kind: engine.call("tree_search", query="", type=kind, limit=10000)["nodes"] for kind in ("keystone", "notable", "ascendancy", "mastery")}
    known = {node["name"] for kind in ("keystone", "notable") for node in nodes[kind]}
    every_name = {_words(node["name"]) for node in engine.call("tree_search", query="", includeAscendancy=True, limit=100000)["nodes"]}
    pages = ["Keystone", "Notable", *sorted({node["ascendancy"] for node in nodes["ascendancy"]})]
    pages += [result["page"] for result in poedb.search("Bloodline", kind="Bloodline", limit=50)]
    pool: dict[str, list[list[str]]] = collections.defaultdict(list)
    for page in pages:
        time.sleep(0.3)
        try:
            text = poedb.page(page, max_chars=5_000_000)["text"]
        except Exception:  # noqa: BLE001 - bloodlines PoB names differently are found through their own pages below
            continue
        for name, lines in _blocks(text, known if page in ("Keystone", "Notable") else set()):
            pool[_words(name)].append(lines)

    def own_page(name: str) -> list[list[str]]:
        time.sleep(0.3)
        hits = [r["page"] for r in poedb.search(name, limit=5) if r["title"] == name and r["category"] in ("Passive", "Wiki")]
        text = poedb.page(hits[0], max_chars=400000)["text"] if hits else ""
        return [lines for title, lines in _blocks(text, {name}) if title == name]

    checked, mismatched = collections.Counter(), []
    seen = set()
    for kind in ("keystone", "notable", "ascendancy"):
        for node in nodes[kind]:
            mine = _stat_lines(node["stats"])
            if not mine or (node["name"], tuple(mine)) in seen:
                continue
            seen.add((node["name"], tuple(mine)))
            candidates = pool.get(_words(node["name"])) or own_page(node["name"])

            def differences(theirs, mine=mine, node=node):
                # WHY: lowercase poedb lines are internal stat ids (or wraps of lines checked above); a bare node name is
                # an unmarked neighbouring entry on the list page.
                extra = [line for line in _covers(theirs, mine) if not line[0].islower() and _words(line) not in every_name]
                if extra:
                    reminder = engine.call("tree_node", node=node["id"]).get("reminderText") or []
                    extra = _covers(extra, reminder)
                return _covers(mine, theirs), extra

            outcomes = [differences(theirs) for theirs in candidates]
            if not _matches_node(node["name"], outcomes):
                mismatched.append((kind, node["name"], min(outcomes, key=lambda o: len(o[0]) + len(o[1])) if outcomes else "not on poedb"))
            checked[kind] += 1

    masteries = {node["name"]: node["id"] for node in nodes["mastery"]}
    for name, node_id in sorted(masteries.items()):
        time.sleep(0.3)
        effects: list[list[str]] = []
        for line in poedb.page(name.replace(" ", "_"), max_chars=400000)["text"].split("\n"):
            if line.startswith("- "):
                effects.append([line[2:]])
            elif END.match(line) or SKIP.match(line):
                effects.append([])
            elif effects and effects[-1] and line.strip():
                effects[-1].append(line)
        for option in engine.call("tree_node", node=node_id)["masteryOptions"]:
            mine = [line for line in _stat_lines(option["stats"]) if (name, line) not in KNOWN_POEDB_OMISSIONS]
            if not any(not _covers(mine, theirs) and not _covers(theirs, mine) for theirs in effects if theirs):
                mismatched.append(("mastery", name, mine))
            checked["mastery"] += 1

    assert checked["keystone"] >= 49 and checked["notable"] > 450 and checked["ascendancy"] > 350 and checked["mastery"] > 300, checked
    assert mismatched == [], "\n".join(map(repr, mismatched))
