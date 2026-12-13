#!/usr/bin/env python3
"""Cross-harness deterministic worker ownership & protected-path diff gate."""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from pathlib import Path

try:
    from . import _guard_shell as gs
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import _guard_shell as gs

IGNORED_PREFIXES = (".rehab-tmp/", "agents.local.md", "tools/rehab/__pycache__/")


def _git_status_entries(repo: Path) -> list[tuple[str, str]]:
    proc = subprocess.run(
        ["git", "-c", "core.quotepath=false", "status", "--porcelain=v1", "-uall"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git status failed: {proc.stderr.strip()}")
    entries: list[tuple[str, str]] = []
    for raw in proc.stdout.splitlines():
        if len(raw) < 4:
            continue
        code = raw[:2]
        rest = raw[3:]
        if " -> " in rest and ("R" in code or "C" in code):
            old_p, new_p = rest.split(" -> ", 1)
            entries.append((code, old_p.strip().strip('"')))
            entries.append((code, new_p.strip().strip('"')))
        else:
            entries.append((code, rest.strip().strip('"')))
    return entries


def _load_protected(repo: Path) -> list[str]:
    cfg_path = repo / ".rehab-lint.json"
    if not cfg_path.is_file():
        return []
    data = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    raw = data.get("protected_paths", []) if isinstance(data, dict) else []
    return [k for p in raw if isinstance(p, str) and (k := gs.norm_key(p))]


def _matches_owned(rel_norm: str, owned_norms: list[str], allow_globs: list[str]) -> bool:
    for ow in owned_norms:
        if any(c in ow for c in "*?["):
            if fnmatch.fnmatch(rel_norm, ow):
                return True
        elif rel_norm == ow or rel_norm.startswith(ow + "/"):
            return True
    return any(fnmatch.fnmatch(rel_norm, gs.norm_key(g)) for g in allow_globs)


def _revert_path(repo: Path, code: str, raw_rel: str) -> None:
    rel_clean = raw_rel.replace("\\", "/")
    if rel_clean.startswith(".git/") or rel_clean.startswith(".archive/"):
        return
    if code == "??":
        target = (repo / rel_clean).resolve()
        if target.is_relative_to(repo.resolve()) and target.exists():
            if target.is_dir():
                import shutil

                shutil.rmtree(target)
            else:
                target.unlink()
        return
    subprocess.run(["git", "reset", "HEAD", "--", rel_clean], cwd=str(repo), capture_output=True, check=False)
    res = subprocess.run(["git", "checkout", "HEAD", "--", rel_clean], cwd=str(repo), capture_output=True, check=False)
    if res.returncode != 0:
        target = (repo / rel_clean).resolve()
        if target.is_relative_to(repo.resolve()) and target.is_file():
            target.unlink()


def verify_scope(
    repo: Path,
    owned: list[str],
    allow_globs: list[str],
    allow_protected: bool,
    revert_unauthorized: bool,
) -> dict[str, object]:
    """Check git working tree changes strictly against owned paths and protected_paths."""
    entries = _git_status_entries(repo)
    protected = _load_protected(repo)
    owned_norms = [k for p in owned if (k := gs.norm_key(p))]
    authorized: list[str] = []
    unauthorized: list[dict[str, str]] = []
    reverted: list[str] = []

    for code, raw_rel in entries:
        rel_norm = gs.norm_key(raw_rel)
        if any(rel_norm == ig.rstrip("/") or rel_norm.startswith(ig) for ig in IGNORED_PREFIXES):
            continue
        prot_hit = gs.matches_protected(rel_norm, protected) if (protected and not allow_protected) else None
        if prot_hit:
            unauthorized.append({"path": raw_rel, "reason": f"protected:{prot_hit}", "status": code})
            if revert_unauthorized:
                _revert_path(repo, code, raw_rel)
                reverted.append(raw_rel)
            continue
        if not _matches_owned(rel_norm, owned_norms, allow_globs):
            unauthorized.append({"path": raw_rel, "reason": "unowned", "status": code})
            if revert_unauthorized:
                _revert_path(repo, code, raw_rel)
                reverted.append(raw_rel)
            continue
        authorized.append(raw_rel)

    return {
        "ok": len(unauthorized) == 0,
        "authorized": sorted(dict.fromkeys(authorized)),
        "unauthorized": unauthorized,
        "reverted": sorted(dict.fromkeys(reverted)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify worker modified ONLY owned files and zero protected paths.")
    parser.add_argument("--repo", default=".", help="Target repository root")
    parser.add_argument("--owned", nargs="*", default=[], help="Explicit owned file paths or directory prefixes")
    parser.add_argument("--allow-globs", nargs="*", default=[], help="Additional allowed glob patterns")
    parser.add_argument("--allow-protected", action="store_true", help="Allow edits to protected_paths (Lead-only)")
    parser.add_argument("--revert-unauthorized", action="store_true", help="Revert unauthorized or protected edits")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        res = verify_scope(repo, args.owned, args.allow_globs, args.allow_protected, args.revert_unauthorized)
    except Exception as exc:
        print(f"verify_worker_scope: ERROR -- {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        auth = res["authorized"] if isinstance(res["authorized"], list) else []
        unauth = res["unauthorized"] if isinstance(res["unauthorized"], list) else []
        if res["ok"]:
            print(f"verify_worker_scope: PASS ({len(auth)} owned file(s) clean)")
        else:
            for item in unauth:
                if isinstance(item, dict):
                    print(f"[SCOPE-VIOLATION] {item['path']} ({item['status']}) -- {item['reason']}", file=sys.stderr)
            print(f"verify_worker_scope: FAIL ({len(unauth)} unauthorized file(s))", file=sys.stderr)
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
