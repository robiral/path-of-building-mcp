"""Extended static rules: import cycles, CI workflow policy, hygiene paths, skills, and game binary/GPL checks."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

try:
    from . import _code_lexer as lx
except ImportError:
    import _code_lexer as lx

EXTRA_RULES: dict[str, tuple[str, str]] = {
    "ARCH-003": (
        "Circular imports between modules prevent isolated testing and create brittle initialization order.",
        "Extract shared contracts into a lower layer or invert one direction via an interface/protocol.",
    ),
    "GAME-005": (
        "Shipping directories must never contain raw ML weight checkpoints or copyleft GPL/AGPL headers.",
        "Convert checkpoints to SafeTensors outside shipping dirs and replace or isolate copyleft files.",
    ),
    "CI-001": (
        "Workflows without concurrency cancellation waste runner capacity on superseded commits.",
        "Add top-level `concurrency: { group: <workflow>-${{ github.ref }}, cancel-in-progress: true }`.",
    ),
    "CI-002": (
        "Running push CI on staging or feature branches duplicates PR runs and wastes runner budget.",
        "Use `push: { branches: [\"main\"] }` paired with `pull_request: { branches: [\"main\", \"staging\"] }`.",
    ),
    "CI-003": (
        "CI artifacts without short retention accumulate storage costs across repeated runs.",
        "Add `retention-days: 3` under `actions/upload-artifact` `with:` options.",
    ),
    "CI-004": (
        "Hardcoding `ubuntu-latest` bypasses dynamic self-hosted runner routing.",
        "Use `runs-on: ${{ fromJSON(vars.CI_LINUX_RUNNER || '\"ubuntu-slim\"') }}` (or `\"ubuntu-latest\"` for heavy builds).",
    ),
    "HYG-001": (
        "Committed personal workstation paths break portability across machines and leak local directory structure.",
        "Replace absolute user/workspace paths with repo-relative paths, env vars, or `AGENTS.local.md`.",
    ),
    "SKILL-001": (
        "Skill files larger than 24 KB are silently truncated at load time by agent harnesses.",
        "Split oversized references into `references/*.md` loaded on demand so `SKILL.md` stays <= 24 KB.",
    ),
}

WEIGHT_EXTS = frozenset((".pt", ".pth", ".pkl", ".ckpt"))
GPL_HEADER_RE = re.compile(
    r"(?:SPDX-License-Identifier:\s*(?:AGPL|GPL)-|GNU\s+(?:Affero\s+)?General\s+Public\s+License)",
    re.IGNORECASE,
)
PLACEHOLDER_USERS = frozenset((
    "alice", "bob", "user", "username", "example", "test", "yourname", "name", "dev", "someone", "foo",
))
PERSONAL_PATH_RE = re.compile(
    r"(?:[A-Za-z]:[/\\]Users[/\\]([A-Za-z0-9_.-][^/\\\s\"'`<>]*)|"
    r"/Us" r"ers/([A-Za-z0-9_.-][^/\s\"'`<>]*)|"
    r"G:[/\\]T3(?:Projects|Worktrees)[/\\])",
    re.IGNORECASE,
)
SKILL_MD_RE = re.compile(r"(?:^|/)(?:\.agents/)?skills/[^/]+/SKILL\.md$", re.IGNORECASE)
WORKFLOW_RE = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$", re.IGNORECASE)
CI_PUSH_BAD_RE = re.compile(
    r"(?:\bstaging\b|feat/|fix/|gemini/|['\"]\*\*['\"]|(?:^|[\s,\[]+)\*\*(?:[\s,\]]+|$))",
    re.IGNORECASE,
)
HYG_EXTS = frozenset((".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".py", ".ts", ".tsx", ".js", ".mjs", ".cs", ".rs"))


GAME_CFG_EXTS = frozenset([".json", ".yaml", ".yml", ".toml", ".env"])
GAME_TEXT_RULES = (
    ("GAME-001", re.compile(r"\bgltf" r"pack\b[^\n]*[.]vrm\b", re.IGNORECASE), "gltf" "pack invoked on a .vrm avatar file"),
    ("GAME-002", re.compile(r"\bgltf" r"pack\b[^\n]*(?:-cz\b|-ce\s+khr\b|-tw\b)", re.IGNORECASE), "Unity glTFast 6.2 incompatible gltf" "pack flag detected (-cz, -ce khr, or -tw)"),
    ("GAME-004", re.compile(r"api\.cloud\." r"scenario\.com|gamedev-" r"scenario-api", re.IGNORECASE), "Paid Scenario API endpoint/plugin referenced without allow_paid_scenario_api approval"),
)


def check_game_file(
    rel: str, text: str, raw_lines: list[str], code_lines: list[str], is_game: bool, is_cfg_game: bool, unity_on: bool, allow_paid: bool, sup: dict[int, set[str]], make_fn
) -> list:
    """Run GAME-001..GAME-004 checks on game scripts, shaders, workflows, and configs."""
    if not (is_game or is_cfg_game):
        return []
    out = []
    for ln, cln in enumerate(code_lines, start=1):
        for rule_id, rx, prob in GAME_TEXT_RULES:
            if (rule_id != "GAME-004" and not is_game) or (rule_id == "GAME-002" and not unity_on) or (rule_id == "GAME-004" and allow_paid):
                continue
            if rx.search(cln) and not lx.is_suppressed(sup, ln, rule_id):
                out.append(make_fn(rule_id, rel, ln, prob, f"{rule_id}|{rel}|{_sha12(cln.strip())}"))
    if Path(rel).suffix.lower() == ".py":
        for ln, desc in lx.find_unsafe_python_loads(text):
            if not lx.is_suppressed(sup, ln, "GAME-003"):
                snippet = raw_lines[ln - 1].strip() if 0 < ln <= len(raw_lines) else desc
                out.append(make_fn("GAME-003", rel, ln, desc, f"GAME-003|{rel}|{_sha12(snippet)}"))
    return out


def _sha12(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _inline_suppressed(lines: list[str], line_no: int, rule: str, sup: dict[int, set[str]]) -> bool:
    if lx.is_suppressed(sup, line_no, rule):
        return True
    for ln_idx in (line_no - 1, line_no - 2):
        if 0 <= ln_idx < len(lines) and (m := lx.SUPPRESS_RE.search(lines[ln_idx])):
            rules = {r.strip().upper() for r in m.group(1).split(",") if r.strip()}
            if rule.upper() in rules or "ALL" in rules or "*" in rules:
                return True
    return False


def check_binary_weights_and_licenses(
    rel: str, text: str | None, in_ship: bool, game_prod: bool, sup: dict[int, set[str]], make_fn
) -> list:
    """Flag raw ML weight checkpoints and GPL/AGPL headers inside shipping directories."""
    if not (game_prod and in_ship):
        return []
    out = []
    ext = Path(rel).suffix.lower()
    if ext in WEIGHT_EXTS and not lx.is_suppressed(sup, 1, "GAME-005"):
        out.append(make_fn("GAME-005", rel, 1, f"Binary ML checkpoint '{ext}' inside shipping directory", f"GAME-005|{rel}|bin:{ext}"))
    if text:
        head_lines = text.splitlines()[:40]
        head = "\n".join(head_lines)
        if (m := GPL_HEADER_RE.search(head)):
            ln = head[: m.start()].count("\n") + 1
            if not _inline_suppressed(head_lines, ln, "GAME-005", sup):
                out.append(make_fn("GAME-005", rel, ln, f"Copyleft license marker inside shipping file: {m.group(0)}", f"GAME-005|{rel}|gpl"))
    return out


def check_ci_workflow(rel: str, text: str, sup: dict[int, set[str]], make_fn) -> list:
    """Validate GitHub Actions workflows for concurrency, branch triggers, runner vars, and artifact retention."""
    if not WORKFLOW_RE.match(rel):
        return []
    lines = text.splitlines()
    out = []
    if not any(re.match(r"^concurrency\s*:", ln) for ln in lines) and not _inline_suppressed(lines, 1, "CI-001", sup):
        out.append(make_fn("CI-001", rel, 1, "Workflow missing top-level `concurrency:` cancellation block", f"CI-001|{rel}|no_concurrency"))

    in_on, in_push, push_indent = False, False, 0
    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        code_part = re.split(r"\s+#", stripped, maxsplit=1)[0].strip()
        if indent == 0:
            in_on = bool(re.match(r"^on\s*:", code_part))
            in_push = False
            continue
        if in_on and re.match(r"^push\s*:", code_part):
            in_push, push_indent = True, indent
            if CI_PUSH_BAD_RE.search(code_part) and not _inline_suppressed(lines, idx, "CI-002", sup):
                out.append(make_fn("CI-002", rel, idx, "Workflow `push:` trigger targets staging or feature branch", f"CI-002|{rel}|push_branch"))
            continue
        if in_push and indent <= push_indent and re.match(r"^[A-Za-z_][\w-]*\s*:", code_part):
            in_push = False
        if in_push and CI_PUSH_BAD_RE.search(code_part) and not _inline_suppressed(lines, idx, "CI-002", sup):
            out.append(make_fn("CI-002", rel, idx, f"Workflow `push:` trigger includes non-main branch ({code_part[:60]})", f"CI-002|{rel}|push_branch"))

        if re.match(r"^(?:-\s+)?runs-on:\s*['\"]?ubuntu-latest['\"]?\s*$", code_part) and not _inline_suppressed(lines, idx, "CI-004", sup):
            out.append(make_fn("CI-004", rel, idx, "Hardcoded `runs-on: ubuntu-latest` bypasses `vars.CI_LINUX_RUNNER`", f"CI-004|{rel}|hardcoded_runner"))

        if "actions/upload-artifact" in code_part and not _inline_suppressed(lines, idx, "CI-003", sup):
            has_ret = False
            for nxt in lines[idx : min(len(lines), idx + 15)]:
                ns = nxt.strip()
                if not ns or ns.startswith("#"):
                    continue
                if (len(nxt) - len(nxt.lstrip(" "))) <= indent and ns.startswith("- "):
                    break
                if re.match(r"^retention-days\s*:", ns):
                    has_ret = True
                    break
            if not has_ret:
                out.append(make_fn("CI-003", rel, idx, "`actions/upload-artifact` missing `retention-days: 3`", f"CI-003|{rel}|retention:{idx}"))
    return out


def check_personal_paths(rel: str, text: str, sup: dict[int, set[str]], make_fn) -> list:
    """Detect committed personal workstation paths in source, config, and docs."""
    rel_low = rel.lower()
    if rel_low == "agents.local.md" or rel_low.startswith("tools/rehab/"):
        return []
    if Path(rel).suffix.lower() not in HYG_EXTS and Path(rel).name not in ("AGENTS.md", "GEMINI.md", "CLAUDE.md"):
        return []
    lines = text.splitlines()
    out = []
    for idx, ln in enumerate(lines, start=1):
        for m in PERSONAL_PATH_RE.finditer(ln):
            user = (m.group(1) or m.group(2) or "").lower()
            if user and user in PLACEHOLDER_USERS:
                continue
            if not _inline_suppressed(lines, idx, "HYG-001", sup):
                out.append(make_fn("HYG-001", rel, idx, f"Personal workstation path committed: {m.group(0)}", f"HYG-001|{rel}|{_sha12(m.group(0).lower())}"))
                break
    return out


def check_skill_sizes(root: Path, files: list[Path], max_skill_bytes: int, make_fn) -> list:
    """Flag SKILL.md files exceeding max_skill_bytes (silent truncation ceiling)."""
    if max_skill_bytes <= 0:
        return []
    out = []
    for p in files:
        rel = lx.normalize_rel(p.relative_to(root).as_posix())
        if not SKILL_MD_RE.match(rel):
            continue
        try:
            size = p.stat().st_size
        except OSError:
            continue
        if size > max_skill_bytes:
            txt = lx.read_text_safe(p) or ""
            head_lines = txt.splitlines()[:3]
            if any(lx.SUPPRESS_RE.search(ln) and "SKILL-001" in ln.upper() for ln in head_lines):
                continue
            out.append(make_fn("SKILL-001", rel, 1, f"{rel} is {size} bytes (limit: {max_skill_bytes} B)", f"SKILL-001|{rel}|max_skill_bytes"))
    return out


def resolve_repo_import(rel: str, target: str, kind: str, ext: str, repo_files: set[str]) -> str | None:
    """Resolve a repo-local import string to a known repository relative file path."""
    if kind == "rel":
        cand = lx.resolve_rel_import(rel, target, ext)
    elif ext == ".py" and kind == "mod":
        cand = target.replace(".", "/")
    elif ext in lx.JS_EXTS and target.startswith("@/"):
        cand = "src/" + target[2:]
    else:
        return None
    if cand in repo_files:
        return cand
    exts: tuple[str, ...] = (ext,) if ext else ()
    if ext in lx.JS_EXTS:
        exts = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
    elif ext == ".py":
        exts = (".py", ".pyi")
    for e in exts:
        if (cand + e) in repo_files:
            return cand + e
        if (cand + "/index" + e) in repo_files:
            return cand + "/index" + e
        if ext == ".py" and (cand + "/__init__" + e) in repo_files:
            return cand + "/__init__" + e
    return None


def check_import_cycles(edges: dict[str, set[str]], line_map: dict[tuple[str, str], int], sup_by_file: dict[str, dict[int, set[str]]], make_fn) -> list:
    """Detect circular import strongly-connected components using iterative Tarjan SCC."""
    index_counter, indices, lowlink, stack, on_stack, sccs = 0, {}, {}, [], set(), []
    for start in sorted(edges):
        if start in indices:
            continue
        call_stack: list[tuple[str, list[str], int]] = [(start, sorted(edges.get(start, ())), 0)]
        indices[start] = lowlink[start] = index_counter
        index_counter += 1
        stack.append(start)
        on_stack.add(start)
        while call_stack:
            v, nbrs, ni = call_stack[-1]
            if ni < len(nbrs):
                call_stack[-1] = (v, nbrs, ni + 1)
                w = nbrs[ni]
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, sorted(edges.get(w, ())), 0))
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], indices[w])
            else:
                call_stack.pop()
                if lowlink[v] == indices[v]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on_stack.remove(w)
                        comp.append(w)
                        if w == v:
                            break
                    if len(comp) >= 2:
                        sccs.append(sorted(comp))
                if call_stack:
                    parent = call_stack[-1][0]
                    lowlink[parent] = min(lowlink[parent], lowlink[v])
    out = []
    for comp in sorted(sccs):
        src = comp[0]
        nxt = next((n for n in sorted(edges.get(src, ())) if n in comp), comp[1])
        ln = line_map.get((src, nxt), 1)
        if not lx.is_suppressed(sup_by_file.get(src, {}), ln, "ARCH-003"):
            cycle_str = " <-> ".join(comp[:4]) + (" -> ..." if len(comp) > 4 else "")
            out.append(make_fn("ARCH-003", src, ln, f"Circular import cycle detected: {cycle_str}", f"ARCH-003|{src}|{_sha12(','.join(comp))}"))
    return out
