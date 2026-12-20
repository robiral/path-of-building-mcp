"""Command line: ``pob-mcp [serve|setup|doctor|selftest]``."""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path

from . import __version__, gameinfo, paths

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
SEARCH_ORDER = "POB_PATH, then the repository's vendor/PathOfBuilding, then ~/.pob-mcp/PathOfBuilding"


def _log_level(value: str) -> str:
    level = value.upper()
    if level not in LOG_LEVELS:
        raise argparse.ArgumentTypeError(f"invalid choice: '{value}' (choose from {', '.join(LOG_LEVELS)})")
    return level


def _setup(args: argparse.Namespace) -> int:
    dest = Path(args.dest).expanduser() if args.dest else None
    try:
        root = paths.clone_pob(dest, args.ref).resolve()
    except FileNotFoundError as exc:
        print(f"pob-mcp setup failed: cannot run {exc.filename or 'git'} ({exc.strerror}). Install Git and make sure it is on PATH.", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        command = " ".join(str(part) for part in exc.cmd)
        print(f"pob-mcp setup failed: '{command}' exited with status {exc.returncode}. Check the --ref and your network.", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"pob-mcp setup failed: {exc}", file=sys.stderr)
        return 1
    print(f"Path of Building {args.ref} ready at {root}", file=sys.stderr)
    active = paths.find_pob_root()
    if active is None:
        print(f"Set POB_PATH={root} so the server can find it.", file=sys.stderr)
    elif active != root:
        print(
            f"Warning: pob-mcp will load {active}, not {root}, because it comes first in the search order "
            f"({SEARCH_ORDER}). Set POB_PATH={root} to use the new copy, or rerun setup with --dest {active} "
            "to update the copy in use.",
            file=sys.stderr,
        )
    return 0


def _doctor(_args: argparse.Namespace) -> int:
    root = paths.find_pob_root()
    info = {
        "version": __version__,
        "pobRoot": str(root) if root else None,
        "searched": [str(p) for p in paths.candidate_roots()],
        "testedPobRef": paths.POB_TESTED_REF,
        "home": str(paths.home_dir()),
        "buildsDir": str(paths.builds_dir()),
    }
    if root:
        ref = paths.pob_ref(root)
        info["activePobRef"] = ref["ref"]
        info["activePobCommit"] = ref["commit"]
        info["activePobIsTested"] = ref["matchesTested"]
        info["pobGame"] = gameinfo.pob_game_version(root)
    try:
        import lupa.luajit21  # noqa: F401

        info["luajit"] = True
    except ImportError as exc:
        info["luajit"] = f"unavailable: {exc}"
    print(json.dumps(info, indent=2))
    return 0 if root else 1


def _selftest_failures(info: dict, values: dict) -> list[str]:
    failures = []
    if info.get("mainSkill") != "Arc":
        failures.append(f"main skill is {info.get('mainSkill')!r}, expected 'Arc'")
    if not (values.get("TotalDPS") or 0) > 0:
        failures.append(f"Hit DPS is {values.get('TotalDPS')!r}, expected a positive number")
    if not (values.get("Speed") or 0) > 0:
        failures.append(f"Cast Rate is {values.get('Speed')!r}, expected a positive number")
    return failures


def _selftest(_args: argparse.Namespace) -> int:
    from .engine import PobEngine, PobError

    try:
        engine = PobEngine()
    except PobError as exc:
        print(f"pob-mcp selftest failed: {exc}", file=sys.stderr)
        return 1
    try:
        engine.wait_ready()
        engine.call("build_new", className="Witch", ascendancy="Elementalist", level=90)
        engine.call("skills_add_group", gems=["Arc", "Lightning Penetration", "Added Lightning Damage"], setMain=True)
        engine.call("tree_allocate", nodes=["Arcanist's Dominion"])
        info = engine.call("build_info")
        values = engine.call("calc_stats", stats=["TotalDPS", "Speed"]).get("values", {})
    except Exception as exc:  # noqa: BLE001 - any engine failure fails the selftest
        print(f"pob-mcp selftest failed: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.shutdown()
    failures = _selftest_failures(info, values)
    report = {"bootSeconds": round(engine.boot_seconds or 0, 2), "mainSkill": info.get("mainSkill"),
              "hitDPS": values.get("TotalDPS"), "castRate": values.get("Speed"), "sidebar": info.get("sidebar", [])[:8],
              "ok": not failures, "failures": failures}
    print(json.dumps(report, indent=2))
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pob-mcp", description="Path of Building MCP server")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--log-level", default="WARNING", type=_log_level, metavar="{" + ",".join(LOG_LEVELS) + "}")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("serve", help="Run the MCP server over stdio (default)")
    setup = sub.add_parser("setup", help="Download Path of Building Community source")
    setup.add_argument("--ref", default=paths.POB_TESTED_REF, help="Git tag or branch (default: tested version)")
    setup.add_argument("--dest", help="Target directory (default: ~/.pob-mcp/PathOfBuilding)")
    sub.add_parser("doctor", help="Show where PoB and data folders were found")
    sub.add_parser("selftest", help="Boot the engine and calculate a sample build")
    args = parser.parse_args(argv)
    logging.basicConfig(level=args.log_level, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
    if args.command == "setup":
        return _setup(args)
    if args.command == "doctor":
        return _doctor(args)
    if args.command == "selftest":
        return _selftest(args)
    from .server import main as serve

    serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
