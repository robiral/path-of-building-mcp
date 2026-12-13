"""Command line: ``pob-mcp [serve|setup|doctor|selftest]``."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import __version__, paths


def _setup(args: argparse.Namespace) -> int:
    dest = Path(args.dest).expanduser() if args.dest else None
    root = paths.clone_pob(dest, args.ref)
    print(f"Path of Building {args.ref} ready at {root}", file=sys.stderr)
    if dest and not paths.find_pob_root():
        print(f"Set POB_PATH={root} so the server can find it.", file=sys.stderr)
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
    try:
        import lupa.luajit21  # noqa: F401

        info["luajit"] = True
    except ImportError as exc:
        info["luajit"] = f"unavailable: {exc}"
    print(json.dumps(info, indent=2))
    return 0 if root else 1


def _selftest(_args: argparse.Namespace) -> int:
    from .engine import PobEngine

    engine = PobEngine()
    engine.wait_ready()
    engine.call("build_new", className="Witch", ascendancy="Elementalist", level=90)
    engine.call("skills_add_group", gems=["Arc", "Lightning Penetration", "Added Lightning Damage"], setMain=True)
    engine.call("tree_allocate", nodes=["Arcanist's Dominion"])
    info = engine.call("build_info")
    print(json.dumps({"bootSeconds": round(engine.boot_seconds or 0, 2), "mainSkill": info.get("mainSkill"), "sidebar": info.get("sidebar", [])[:8]}, indent=2))
    engine.shutdown()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pob-mcp", description="Path of Building MCP server")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--log-level", default="WARNING")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("serve", help="Run the MCP server over stdio (default)")
    setup = sub.add_parser("setup", help="Download Path of Building Community source")
    setup.add_argument("--ref", default=paths.POB_TESTED_REF, help="Git tag or branch (default: tested version)")
    setup.add_argument("--dest", help="Target directory (default: ~/.pob-mcp/PathOfBuilding)")
    sub.add_parser("doctor", help="Show where PoB and data folders were found")
    sub.add_parser("selftest", help="Boot the engine and calculate a sample build")
    args = parser.parse_args(argv)
    logging.basicConfig(level=args.log_level.upper(), stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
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
