"""Build lifecycle tools: create, load, export, save, character settings, history and snapshots."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from . import codes, net, paths
from .app import run, run_text, server, to_text, user_error

_SAFE_NAME = re.compile(r"^[\w .,'()\[\]+-]{1,120}$")
_DEVICE_NAMES = frozenset({"CON", "PRN", "AUX", "NUL"} | {f"{port}{n}" for port in ("COM", "LPT") for n in "123456789\u00b9\u00b2\u00b3"})


def _safe_segment(part: str) -> bool:
    """True for a folder or file name that is portable: allowed characters, no leading or trailing dot or space,
    and not a Windows device name (CON, NUL, COM1, LPT1 ... with or without an extension)."""
    if not _SAFE_NAME.match(part) or part[0] in ". " or part[-1] in ". ":
        return False
    return part.split(".")[0].rstrip().upper() not in _DEVICE_NAMES


def _saved_path(name: str) -> Path:
    root = paths.builds_dir().resolve()
    clean = name.strip().removesuffix(".xml")
    if not all(_safe_segment(part) for part in clean.split("/")):
        raise ToolError(
            "Build names may only contain letters, digits, spaces and . , ' ( ) [ ] + - _ (use / for sub-folders); "
            "a name cannot start or end with '.' or a space, or be a Windows device name such as CON, NUL, COM1 or LPT1"
        )
    target = (root / f"{clean}.xml").resolve()
    if root not in target.parents:
        raise ToolError("Build path escapes the builds folder")
    return target


def _code_from_download(body: bytes) -> str:
    text = body.decode("utf-8", "replace").strip()
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            for value in payload.values():
                if isinstance(value, str) and len(value) > 40:
                    return value.strip()
    return text


async def _xml_from_source(source: str) -> tuple[str, str | None]:
    text = source.strip()
    if codes.looks_like_xml(text):
        return text, None
    if codes.looks_like_url(text):
        resolved = await run("data_resolve_build_url", url=text)
        try:
            body = await asyncio.to_thread(net.fetch, resolved["downloadUrl"], net.BUILD_SITE_HOSTS)
            payload = _code_from_download(body)
            xml = payload if codes.looks_like_xml(payload) else codes.decode(payload)
        except Exception as exc:  # noqa: BLE001 - reported to the model
            raise user_error(exc) from exc
        return xml, resolved["site"]
    try:
        return codes.decode(text), None
    except codes.CodeError as exc:
        raise ToolError(f"{exc}. Pass a build code, a build-site URL, raw XML, or use saved_build.") from exc


@server.tool()
async def new_build(
    class_name: Annotated[str, Field(description="Scion, Marauder, Ranger, Witch, Duelist, Templar or Shadow")],
    ascendancy: Annotated[str | None, Field(description="Ascendancy name, e.g. 'Elementalist', 'Juggernaut'")] = None,
    level: Annotated[int, Field(ge=1, le=100, description="Character level")] = 90,
    name: Annotated[str | None, Field(description="Build name")] = None,
    bandit: Annotated[str | None, Field(description="None (kill all: +1 passive point), Alira (+15% ele res), Kraityn (8% movement speed) or Oak (+40 life)")] = None,
) -> str:
    """Start a fresh build (replaces the current one; undo restores it). Returns build_info."""
    return await run_text("build_new", className=class_name, ascendancy=ascendancy, level=level, name=name, bandit=bandit)


@server.tool()
async def build_info() -> str:
    """Summary of the current build: class, level, points used/available, main skill, PoB sidebar stats and warnings."""
    return await run_text("build_info")


@server.tool()
async def build_audit() -> str:
    """What the build still lacks, as 'fix' (must change: PoB warnings, uncapped elemental resistances, unspent or
    overspent points, empty gear slots, rares that could not exist) and 'consider' (negative
    chaos resistance, empty off-hand, flask and jewel slots, free sockets in the main skill's item, stat lines PoB
    does not calculate), each with the tool
    to use. 'finished' is true when nothing needs fixing. Run it before presenting a build.
    Gear fixes may need modify_item (anoint, quality, sockets, eldritch and corrupted implicits), jewel_sockets for
    free sockets, set_tattoo for tattoos and runegrafts, minion_item_set for Animate Guardian gear, and party_buffs
    when party auras or curses are part of the plan."""
    return await run_text("build_audit")


@server.tool()
async def list_classes() -> str:
    """All classes with their ascendancies (and bloodline/secondary ascendancies where the tree has them)."""
    return await run_text("build_list_classes")


@server.tool()
async def load_build(
    source: Annotated[str | None, Field(description="PoB build code, raw XML, or a pobb.in / pob.codes / poe.ninja / maxroll / pastebin / rentry / poedb URL")] = None,
    saved_build: Annotated[str | None, Field(description="Name of a build saved in the PoB builds folder (see list_saved_builds)")] = None,
    name: Annotated[str | None, Field(description="Name to give the loaded build")] = None,
) -> str:
    """Load an existing build so it can be inspected or modified. Returns build_info."""
    if bool(source) == bool(saved_build):
        raise ToolError("Pass exactly one of 'source' or 'saved_build'")
    site = None
    if saved_build:
        target = _saved_path(saved_build)
        if not target.is_file():
            raise ToolError(f"No saved build named '{saved_build}'")
        xml = target.read_text(encoding="utf-8", errors="replace")
        name = name or target.stem
    else:
        xml, site = await _xml_from_source(source or "")
    info = await run("build_load_xml", xml=xml, name=name)
    if site:
        info["importedFrom"] = site
    return to_text(info)


@server.tool()
async def export_build(
    include_xml: Annotated[bool, Field(description="Also return the raw XML")] = False,
    export_party_buffs: Annotated[bool, Field(description="Embed this build's auras and curses as party buffs in the code, for a party member to load with party_buffs")] = False,
) -> str:
    """Export the current build as a PoB share code (paste into Path of Building: Import/Export Build)."""
    result = await run("build_export", exportPartyBuffs=export_party_buffs or None)
    out: dict[str, Any] = {"name": result.get("name"), "code": codes.encode(result["xml"])}
    if include_xml:
        out["xml"] = result["xml"]
    return to_text(out)


@server.tool()
async def save_build(
    name: Annotated[str, Field(description="File name (without .xml); '/' allowed for sub-folders")],
    overwrite: Annotated[bool, Field(description="Replace an existing file with the same name")] = False,
) -> str:
    """Save the current build as XML into the Path of Building builds folder so the desktop app can open it."""
    target = _saved_path(name)
    if target.exists() and not overwrite:
        raise ToolError(f"'{target.name}' already exists; pass overwrite=true to replace it")
    result = await run("build_export")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(result["xml"], encoding="utf-8")
    return to_text({"saved": str(target)})


@server.tool()
async def list_saved_builds(
    query: Annotated[str | None, Field(description="Filter by words in the file name")] = None,
) -> str:
    """List builds saved in the Path of Building builds folder."""
    root = paths.builds_dir().resolve()
    words = (query or "").lower().split()
    names = []
    for file in sorted(root.rglob("*.xml")):
        rel = file.relative_to(root).with_suffix("").as_posix()
        if all(w in rel.lower() for w in words):
            names.append(rel)
    return to_text({"folder": str(root), "count": len(names), "builds": names[:200]})


@server.tool()
async def set_character(
    class_name: Annotated[str | None, Field(description="Change class (resets the tree if incompatible)")] = None,
    ascendancy: Annotated[str | None, Field(description="Ascendancy name, or 'None'")] = None,
    secondary_ascendancy: Annotated[str | None, Field(description="Bloodline / secondary ascendancy where supported")] = None,
    level: Annotated[int | None, Field(ge=1, le=100)] = None,
    bandit: Annotated[str | None, Field(description="None, Alira, Kraityn or Oak (case-insensitive)")] = None,
    pantheon_major: Annotated[str | None, Field(description="Major god: None, TheBrineKing, Arakaali, Solaris, Lunaris; labels such as 'Soul of Lunaris', 'Brine King' or 'lunaris' also work")] = None,
    pantheon_minor: Annotated[str | None, Field(description="Minor god: None, Abberath, Gruthkul, Yugul, Shakari, Tukohama, Ralakesh, Garukhan, Ryslatha; labels such as 'Soul of Shakari' also work")] = None,
    reset_tree: Annotated[bool, Field(description="Clear allocated passives")] = False,
) -> str:
    """Change class, ascendancy, level, bandit or pantheon. Unknown bandit or god names fail with the valid list. Returns the stat changes."""
    return await run_text(
        "build_set_character",
        className=class_name,
        ascendancy=ascendancy,
        secondaryAscendancy=secondary_ascendancy,
        level=level,
        bandit=bandit,
        pantheonMajorGod=pantheon_major,
        pantheonMinorGod=pantheon_minor,
        resetTree=reset_tree or None,
    )


@server.tool()
async def undo(steps: Annotated[int, Field(ge=1, le=40)] = 1) -> str:
    """Revert the last change(s) made through this server (up to 40 steps are kept)."""
    return await run_text("build_undo", steps=steps)


@server.tool()
async def history() -> str:
    """List the undo stack (most recent first)."""
    return await run_text("build_history")


@server.tool()
async def snapshot(name: Annotated[str | None, Field(description="Snapshot name")] = None) -> str:
    """Save an in-memory snapshot of the build to compare against or restore later."""
    return await run_text("build_snapshot", name=name)


@server.tool()
async def restore_snapshot(name: str) -> str:
    """Restore a snapshot taken with the snapshot tool (undoable)."""
    return await run_text("build_restore", name=name)


@server.tool()
async def compare_snapshot(
    name: Annotated[str, Field(description="Snapshot to compare from")],
    other: Annotated[str | None, Field(description="Second snapshot; defaults to the current build")] = None,
    limit: Annotated[int, Field(ge=1, le=300)] = 80,
) -> str:
    """Stat-by-stat differences between a snapshot and the current build (or another snapshot)."""
    return await run_text("build_compare", name=name, other=other, limit=limit)


@server.tool()
async def loadouts(
    passive_tree: Annotated[int | None, Field(description="Activate passive tree #")] = None,
    item_set: Annotated[int | None, Field(description="Activate item set #")] = None,
    skill_set: Annotated[int | None, Field(description="Activate skill set #")] = None,
    config_set: Annotated[int | None, Field(description="Activate config set #")] = None,
) -> str:
    """List passive trees, item sets, skill sets and config sets; pass ids to switch the active ones.
    For named PoB Loadouts (create, copy, rename, delete) use manage_loadouts."""
    if all(v is None for v in (passive_tree, item_set, skill_set, config_set)):
        return await run_text("build_loadouts")
    return await run_text("build_set_loadout", passiveTree=passive_tree, itemSet=item_set, skillSet=skill_set, configSet=config_set)


_LOADOUT_ARGS = {"switch": ("name",), "rename": ("name", "new_name"), "delete": ("name",), "create": ("name",)}


@server.tool()
async def manage_loadouts(
    action: Annotated[Literal["list", "create", "switch", "rename", "delete"], Field(description="What to do")] = "list",
    name: Annotated[str | None, Field(description="Loadout to create, switch to, rename or delete (as listed)")] = None,
    copy_from: Annotated[str | None, Field(description="create: loadout to copy; defaults to the active loadout")] = None,
    new_name: Annotated[str | None, Field(description="rename: the new name")] = None,
    blank: Annotated[bool, Field(description="create: start from PoB's fresh loadout (new Scion tree at the latest version, no items or skills) instead of a copy")] = False,
) -> str:
    """PoB Loadouts, as in the desktop app's Loadouts dropdown: each loadout is a passive tree, item set, skill set and
    config set sharing one name (e.g. 'Act 1', 'Act 2', 'Endgame'). 'create' copies the active loadout (or copy_from)
    and switches to it; blank=true creates an empty one. Level, bandit and pantheon are shared by all loadouts.
    Loadouts are saved in the build code. The 'loadouts' tool lists and switches the raw sets by number instead."""
    given = {"name": name, "new_name": new_name}
    missing = [arg for arg in _LOADOUT_ARGS.get(action, ()) if not given[arg]]
    if missing:
        raise ToolError(f"action='{action}' needs {' and '.join(missing)}")
    if action == "create":
        if blank and copy_from:
            raise ToolError("Pass either copy_from or blank=true, not both")
        return await run_text("build_loadout_new", name=name, copyFrom=copy_from, blank=blank or None)
    if action == "switch":
        return await run_text("build_loadout_switch", name=name)
    if action == "rename":
        return await run_text("build_loadout_rename", name=name, newName=new_name)
    if action == "delete":
        return await run_text("build_loadout_delete", name=name)
    return await run_text("build_loadout_list")


@server.tool()
async def notes(
    text: Annotated[str | None, Field(description="New notes text; omit to read")] = None,
    append: Annotated[bool, Field(description="Add the text on a new line after the existing notes instead of replacing them")] = False,
) -> str:
    """Read, replace or append to the build's Notes tab."""
    return await run_text("build_notes", text=text, append=append or None)


CharacterJson = str | dict[str, Any] | None


def _json_object(value: str | dict[str, Any], label: str) -> dict[str, Any]:
    if isinstance(value, dict):
        data: Any = value
    else:
        try:
            data = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ToolError(f"{label} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ToolError(f"{label} must be a JSON object")
    inner = data.get("character")
    if isinstance(inner, dict) and ("equipment" in inner or "passives" in inner):
        return inner
    return data


def _character_data(items: dict[str, Any] | None, passives: dict[str, Any] | None, build: dict[str, Any]) -> tuple[dict | None, dict | None]:
    """Reshape character-window responses into the OAuth character object PoB's importer reads
    (``equipment``, ``passives``, ``jewels``, ``class``, ``league``, ``level``); OAuth objects pass through."""
    ascendancy = build.get("ascendancy")
    character = {"class": ascendancy if ascendancy and ascendancy != "None" else build.get("className"),
                 "league": "", "level": build.get("level")}
    character.update({k: v for k, v in ((items or {}).get("character") or {}).items() if v is not None})
    items_data = passives_data = None
    if items is not None:
        if "equipment" in items:
            items_data = {**character, **items}
        elif isinstance(items.get("items"), list):
            items_data = {**character, "equipment": items["items"], "guardian": items.get("guardian")}
        else:
            raise ToolError("items_json needs 'items' (character-window/get-items) or 'equipment' (OAuth character)")
    if passives is not None:
        if "passives" in passives:
            passives_data = {**character, **passives}
        elif isinstance(passives.get("hashes"), list):
            tree = {"hashes_ex": [], "mastery_effects": {}, **passives}
            passives_data = {**character, "passives": tree, "jewels": passives.get("items") or []}
        else:
            raise ToolError("passives_json needs 'hashes' (character-window/get-passive-skills) or 'passives' (OAuth character)")
        if isinstance(passives_data.get("passives"), dict):
            passives_data["passives"] = _keep_quest_choices(passives_data["passives"], build)
    return items_data, passives_data


QUEST_CHOICES = (("bandit_choice", "bandit"), ("pantheon_major", "pantheonMajorGod"), ("pantheon_minor", "pantheonMinorGod"))


def _keep_quest_choices(tree: dict[str, Any], build: dict[str, Any]) -> dict[str, Any]:
    """The passive data with the build's bandit and pantheon filled in where the JSON omits them, as PoB's own
    account import does (character-window responses carry no quest choices)."""
    kept = {key: build.get(field) for key, field in QUEST_CHOICES if tree.get(key) is None and build.get(field)}
    return {**tree, **kept}


@server.tool()
async def import_character_json(
    items_json: Annotated[CharacterJson, Field(description="JSON from pathofexile.com/character-window/get-items (text or object)")] = None,
    passives_json: Annotated[CharacterJson, Field(description="JSON from pathofexile.com/character-window/get-passive-skills (text or object)")] = None,
) -> str:
    """Import a live character's items, gems and passive tree from the official character-window JSON (or the OAuth
    character object). Without items_json the tree is read for the current build's class and level."""
    if not items_json and not passives_json:
        raise ToolError("Provide items_json and/or passives_json")
    items = _json_object(items_json, "items_json") if items_json else None
    passives = _json_object(passives_json, "passives_json") if passives_json else None
    build = await run("build_info")
    items_data, passives_data = _character_data(items, passives, build)
    return await run_text(
        "build_import_character",
        itemsJson=json.dumps(items_data) if items_data else None,
        passivesJson=json.dumps(passives_data) if passives_data else None,
    )
