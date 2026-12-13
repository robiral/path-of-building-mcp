#!/usr/bin/env python3
"""PreToolUse/BeforeTool hook guard preventing workers from editing locked paths."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

try:
    from . import _guard_shell as gs
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import _guard_shell as gs

PATH_KEYS = ("file_path", "path", "Path", "TargetFile", "target_file", "notebook_path")
PATCH_KEYS = ("patch", "diff", "unified_diff", "Patch")
CMD_KEYS = ("command", "CommandLine", "cmd", "script")
READ_ONLY_TOOLS = frozenset((
    "read", "glob", "grep", "ls", "read_file", "view_file", "list_dir",
    "find_by_name", "grep_search", "read_terminal", "search_web",
    "webfetch", "websearch", "structuredoutput", "agent", "askuserquestion", "skill",
))
SHELL_TOOLS = frozenset(("bash", "powershell", "pwsh", "run_command", "shell", "run_shell_command"))
OWNED_ALLOW_PREFIXES = (".rehab-tmp/", "agents.local.md")


def _parse_env_paths(var_name: str) -> list[str]:
    raw = os.environ.get(var_name, "").strip()
    if not raw:
        return []
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return []
        if not isinstance(parsed, list):
            return []
        items = [str(p).strip() for p in parsed if isinstance(p, str) and str(p).strip()]
    else:
        items = [p.strip() for p in raw.split(",") if p.strip()]
    return [k for p in items if (k := gs.norm_key(p))]


def _repo_root() -> Path:
    if (env_raw := gs.strip_win_extended(os.environ.get("CLAUDE_PROJECT_DIR", "").strip())):
        if sys.platform == "win32" and len(env_raw) >= 3 and env_raw[0] == "/" and env_raw[1].isalpha() and env_raw[2] == "/":
            env_raw = f"{env_raw[1]}:{env_raw[2:]}"
        if (env_root := Path(env_raw).resolve()).is_dir():
            return env_root
    cwd, git_root = Path.cwd().resolve(), None
    try:
        proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        if proc.returncode == 0 and proc.stdout.strip():
            git_root = Path(gs.strip_win_extended(proc.stdout.strip())).resolve()
    except OSError:
        pass
    if git_root is not None and (git_root / ".rehab-lint.json").is_file():
        return git_root
    script_root = Path(__file__).resolve().parents[2]
    if (script_root / ".rehab-lint.json").is_file() and (cwd == script_root or cwd.is_relative_to(script_root)):
        return script_root
    return git_root or cwd


def _emit_block(reason: str, why: str, fix: str, gemini_mode: bool) -> int:
    full = f"[RW-GUARD] {reason}\nWHY: {why}\nFIX: {fix}"
    if gemini_mode:
        print(json.dumps({"decision": "deny", "reason": full}))
        return 0
    print(full, file=sys.stderr)
    return 2


def _load_protected_prefixes(root: Path, gemini_mode: bool) -> list[str] | None:
    if (raw_env := os.environ.get("REHAB_PROTECTED_PATHS", "").strip()):
        items = [p.strip() for p in raw_env.split(",") if p.strip()]
    elif os.environ.get("REHAB_ROLE", "").strip().lower() == "lead":
        return []
    else:
        cfg_file = root / ".rehab-lint.json"
        if not cfg_file.is_file():
            return []
        try:
            cfg = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            _emit_block(f"Failed to read protected_paths from {cfg_file} -- {exc}.", "Guard fails closed when config cannot be parsed.", "Fix .rehab-lint.json syntax.", gemini_mode)
            return None
        raw_items = cfg.get("protected_paths", []) if isinstance(cfg, dict) else None
        if not isinstance(raw_items, list) or not all(isinstance(x, str) for x in raw_items):
            _emit_block(f"Invalid 'protected_paths' in {cfg_file} -- expected list[str].", "Guard fails closed on malformed protection rules.", "Set 'protected_paths' to list[str].", gemini_mode)
            return None
        items = [p.strip() for p in raw_items if p.strip()]
    return [k for p in items if (k := gs.norm_key(p))]


def _extract_payload_targets(payload: dict[str, object]) -> tuple[str, list[str], list[str]]:
    sources: list[dict[str, object]] = [payload]
    for sub_key in ("tool_input",):
        if isinstance(ti := payload.get(sub_key), dict):
            sources.insert(0, ti)
    if isinstance(tc := payload.get("toolCall"), dict) and isinstance(tc_args := tc.get("args"), dict):
        sources.insert(0, tc_args)
    tc_dict = tc if isinstance(tc, dict) else {}
    tool_name = str(payload.get("tool_name") or payload.get("tool") or tc_dict.get("name") or "").lower()
    targets, commands = [], []
    for src in sources:
        for k in PATH_KEYS:
            if isinstance(v := src.get(k), str) and v.strip():
                targets.append(v)
        if isinstance(edits := src.get("edits"), list):
            for ed in edits:
                if isinstance(ed, dict):
                    for k in ("file_path", "path", "Path"):
                        if isinstance(v := ed.get(k), str) and v.strip():
                            targets.append(v)
        for k in PATCH_KEYS:
            if isinstance(v := src.get(k), str) and v:
                targets.extend(gs.extract_diff_targets(v))
        if ("patch" in tool_name or "diff" in tool_name) and isinstance(v := src.get("input"), str):
            targets.extend(gs.extract_diff_targets(v))
        for k in CMD_KEYS:
            if isinstance(v := src.get(k), str) and v.strip():
                commands.append(v)
    return tool_name, targets, commands


def main() -> int:
    parser = argparse.ArgumentParser(description="Protected-path worker guard for Claude PreToolUse and Gemini BeforeTool.")
    parser.add_argument("--gemini-hook", action="store_true", help="Emit Gemini CLI BeforeTool JSON deny/allow payload on stdout")
    args = parser.parse_args()

    raw_in = sys.stdin.read()
    try:
        payload = json.loads(raw_in)
    except json.JSONDecodeError as exc:
        return _emit_block(f"Malformed JSON hook payload -- {exc}.", "Guard fails closed whenever payload cannot be parsed.", "Pass valid hook JSON.", args.gemini_hook)

    if not isinstance(payload, dict):
        return _emit_block(f"Hook payload must be a JSON object -- got {type(payload).__name__}.", "Guard fails closed on non-object hook payloads.", "Pass a valid JSON object.", args.gemini_hook)

    gemini_mode = args.gemini_hook or payload.get("hook_event_name") == "BeforeTool"
    root = _repo_root()
    prefixes = _load_protected_prefixes(root, gemini_mode)
    if prefixes is None:
        return 0 if gemini_mode else 2
    lead_overrides = set(_parse_env_paths("REHAB_LEAD_OVERRIDE_PATHS"))
    owned_files = _parse_env_paths("REHAB_WORKER_OWNED_FILES")
    if lead_overrides:
        prefixes = [p for p in prefixes if p not in lead_overrides]
    if not prefixes and not owned_files:
        if gemini_mode:
            print(json.dumps({"decision": "allow"}))
        return 0

    if "tool_input" in payload and payload["tool_input"] is not None and not isinstance(payload["tool_input"], dict):
        return _emit_block("Hook 'tool_input' must be a JSON object.", "Guard fails closed on unexpected tool_input schema.", "Pass object 'tool_input'.", gemini_mode)

    cwd = Path.cwd().resolve()
    root_keys = tuple(dict.fromkeys((gs.norm_key(str(root)), gs.norm_key(os.path.realpath(str(root))))))
    tool_name, targets, commands = _extract_payload_targets(payload)
    check_owned = bool(owned_files) and tool_name not in READ_ONLY_TOOLS and tool_name not in SHELL_TOOLS
    for target in targets:
        rels = gs.candidate_rels(target, root, cwd, root_keys)
        if check_owned and target.strip() != "/dev/null":
            if not rels:
                return _emit_block(
                    f"Blocked write outside repository to '{target}' -- not in owned_files.",
                    "Worker writes are strictly confined to task owned_files.",
                    "Edit assigned owned_files only, or request a plan revision.",
                    gemini_mode,
                )
            in_owned = any(
                any(r == p.rstrip("/") or r.startswith(p) for p in OWNED_ALLOW_PREFIXES) or bool(gs.matches_protected(r, owned_files))
                for r in rels
            )
            if not in_owned:
                return _emit_block(
                    f"Blocked write to unowned path '{rels[0]}' -- allowed: {', '.join(owned_files)}.",
                    "Worker writes are strictly confined to task owned_files.",
                    "Edit assigned owned_files only, or request a plan revision.",
                    gemini_mode,
                )
        if tool_name in READ_ONLY_TOOLS:
            continue
        for rel in rels:
            if rel in lead_overrides:
                continue
            if (matched := gs.matches_protected(rel, prefixes)):
                return _emit_block(
                    f"Blocked write to protected path '{rel}' -- matched '{matched}'.",
                    "Protected specs, acceptance tests, and canonical context files are read-only for workers.",
                    "Edit assigned implementation files instead, or escalate a genuine spec defect to the Lead.",
                    gemini_mode,
                )
    for cmd in commands:
        if (hit := gs.check_shell_command(cmd, prefixes, root, cwd, root_keys, lead_overrides=lead_overrides)):
            return _emit_block(
                f"Blocked shell mutation targeting protected path '{hit[0]}' -- matched '{hit[1]}'.",
                "Shell commands cannot modify protected specs, acceptance tests, or harness config.",
                "Restrict shell writes to assigned implementation files or escalate to the Lead.",
                gemini_mode,
            )
    if gemini_mode:
        print(json.dumps({"decision": "allow"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
