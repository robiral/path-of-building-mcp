"""Shell command splitting and protected-path mutation detection helpers."""

from __future__ import annotations

import contextlib
import fnmatch
import os
import posixpath
import re
import shlex
import urllib.parse
from pathlib import Path

LEADING_DOT_SLASH_RE = re.compile(r"^(?:\./)+")
APPLY_PATCH_RE = re.compile(r"^\*\*\*\s+(?:Update|Add|Delete|Move to)\s+File:\s*(.+?)\s*$", re.MULTILINE)
GIT_RENAME_RE = re.compile(r"^(?:rename|copy)\s+(?:from|to)\s+(.+?)\s*$", re.MULTILINE)
REDIR_OP_RE = re.compile(r"(?:(?<![-=<>])>{1,2}(?!&)|\btee\b)", re.IGNORECASE)
ENV_SPOOF_RE = re.compile(
    r"\b(?:REHAB_ROLE|REHAB_LEAD_OVERRIDE_PATHS|REHAB_PROTECTED_PATHS|REHAB_WORKER_OWNED_FILES)\b",
    re.IGNORECASE,
)
REDIR_DEST_RE = re.compile(r"""(?<![-=<>])>{1,2}\|?(?!&)\s*(?:"([^"]+)"|'([^']+)'|([^\s;&|<>()]+))""")
TEE_DEST_RE = re.compile(r"\btee\b([^;&|><\n]*)", re.IGNORECASE)
CD_OP_RE = re.compile(
    r"""(?:^|[;&|(\n])\s*(?:cd|Set-Location|Push-Location|sl|pushd)\b(?:\s+(?:-[A-Za-z]+|/[dD]))*\s+(?:"([^"]+)"|'([^']+)'|([^\s;&|<>()]+))""",
    re.IGNORECASE,
)
CMD_PREFIX_RE = re.compile(r"^(?:(?:sudo|command|env(?:\s+[A-Za-z_]\w*=\S+)*|[A-Za-z_]\w*=\S+|&\s+|call\s+)\s+)*", re.IGNORECASE)
HEAD_WRITE_CMDS = frozenset((
    "mv", "cp", "rm", "ri", "del", "mi", "cpi", "rni", "ni", "sc", "ac", "clc", "patch", "dd", "ln", "tee",
    "truncate", "install", "rsync", "remove-item", "set-content", "add-content", "out-file", "clear-content",
    "move-item", "copy-item", "rename-item", "new-item", "iwr", "irm", "wget", "invoke-webrequest", "invoke-restmethod",
))
HEAD_DESTRUCTIVE_CMDS = frozenset(("rm", "ri", "del", "mv", "mi", "rni", "remove-item", "move-item", "rename-item"))
HEAD_ROOT_WIPE_CMDS = frozenset(("rm", "ri", "del", "remove-item"))
SED_INPLACE_RE = re.compile(r"^sed\b[^\n]*\s(?:-[A-Za-z]*i\S*|--in-place(?:=\S*)?)", re.IGNORECASE)
PERL_RUBY_INPLACE_RE = re.compile(r"^(?:perl|ruby)\b[^\n]*\s-[A-Za-z]*i\S*", re.IGNORECASE)
AWK_INPLACE_RE = re.compile(r"^(?:g?awk)\b[^\n]*\s-i\s+inplace\b", re.IGNORECASE)
CURL_OUT_RE = re.compile(r"^curl(?:\.exe)?\b[^\n]*\s(?:-o|--output)(?:\s+|=)(?:\"([^\"]+)\"|'([^']+)'|(\S+))", re.IGNORECASE)
CURL_REMOTE_RE = re.compile(r"^curl(?:\.exe)?\b[^\n]*(?:\s-[A-Za-z]*O\b|\s--remote-name\b)", re.IGNORECASE)
PY_WRITE_RE = re.compile(r"^(?:python(?:3(?:\.\d+)?)?|py)(?:\.exe)?\b[^\n]*(?:\s-[A-Za-z]*c\b|\s-(?:\s|$)|\s<<)", re.IGNORECASE)
NODE_EVAL_RE = re.compile(r"^node(?:\.exe)?\b[^\n]*(?:\s-[A-Za-z]*e\b|\s--eval\b)", re.IGNORECASE)
PWSH_ENCODED_RE = re.compile(
    r"^(?:pwsh|powershell)(?:\.exe)?\b[^\n]*\s-(?:e|ec|en|enc|enco|encod|encode|encoded|encodedc|encodedco|encodedcom|encodedcomm|encodedcomma|encodedcomman|encodedcommand)\b",
    re.IGNORECASE,
)
REHAB_BOOTSTRAP_FORCE_RE = re.compile(r"new_project_bootstrap\.py\b[^\n]*\s--force\b", re.IGNORECASE)
REHAB_WRITE_FLAG_RE = re.compile(r"(?:--write-baseline|--out-dir)(?:\s+|=)(?:\"([^\"]+)\"|'([^']+)'|(\S+))", re.IGNORECASE)
REHAB_RATCHET_RE = re.compile(r"--ratchet-baseline\b", re.IGNORECASE)
REHAB_BL_ARG_RE = re.compile(r"--baseline(?:\s+|=)(?:\"([^\"]+)\"|'([^']+)'|(\S+))", re.IGNORECASE)
DOTNET_FILE_WRITE_RE = re.compile(r"\[(?:System\.)?IO\.File\]::(?!Read|Exists|Get)", re.IGNORECASE)
GIT_PREFIX = r"^git(?:\.exe)?(?:\s+(?:-C\s+(?:\"[^\"]+\"|'[^']+'|\S+)|-c\s+\S+|--git-dir(?:=\S+|\s+\S+)|--work-tree(?:=\S+|\s+\S+)))*\s+"
GIT_WRITE_RE = re.compile(GIT_PREFIX + r"(?:checkout|switch|restore|rm|mv|apply|stash|reset|clean|cherry-pick|merge|rebase|revert|am|pull|commit|push|add)\b", re.IGNORECASE)
GIT_DESTRUCTIVE_RE = re.compile(GIT_PREFIX + r"(?:checkout|switch|restore|rm|mv|stash|reset\b[^\n]*\s--hard|clean|cherry-pick|merge|rebase|revert|am|pull)\b", re.IGNORECASE)
GIT_ROOT_WIPE_RE = re.compile(GIT_PREFIX + r"(?:checkout|switch|restore|rm|reset\b[^\n]*\s--hard|clean|cherry-pick|merge|rebase|revert|am|pull)\b", re.IGNORECASE)
GIT_GLOBAL_WRITE_RE = re.compile(
    GIT_PREFIX + r"(?:reset\b[^\n]*\s--hard\b|stash\b(?:\s+(?:push|save|drop|pop|apply|clear))?(?:\s|$)|cherry-pick\b|merge\b|rebase\b|revert\b|am\b|pull\b|add\b[^\n]*(?:\s-A\b|\s--all\b|\s\.(?:\s|$)|/\*))",
    re.IGNORECASE,
)
GIT_CLEAN_RE = re.compile(GIT_PREFIX + r"clean\b([^\n]*)", re.IGNORECASE)
GIT_CD_RE = re.compile(r"\s-C\s+(?:\"([^\"]+)\"|'([^']+)'|([^\s;&|<>()]+))")
PATCH_CMD_RE = re.compile(r"^(?:git(?:\.exe)?\s+apply|patch)\b", re.IGNORECASE)
SHELL_SPLIT_RE = re.compile(r"""[\s;|&><(),'"`=]+""")
HEREDOC_OP_RE = re.compile(r"(?<!<)<<(-?)\s*(?:'([^']+)'|\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_.-]*))")
ALLOW_PY_MOD_RE = re.compile(r"^(?:python(?:3(?:\.\d+)?)?|py)(?:\.exe)?\s+-m\s+(?:pytest|unittest|py_compile|compileall|json\.tool|ruff|mypy|pyright)\b", re.IGNORECASE)
ALLOW_PY_SCRIPT_RE = re.compile(r"^(?:python(?:3(?:\.\d+)?)?|py)(?:\.exe)?\s+(?:\S+[/\\])?(?:anti_slop_lint|repo_rehab_scan|guard_protected_paths|verify_worker_scope|check_repository|model_efficiency)\.py\b", re.IGNORECASE)
READONLY_FLAGS = frozenset(("--version", "-v", "--help", "-h"))


def strip_win_extended(raw: str) -> str:
    return ("\\\\" + raw[8:]) if raw.startswith("\\\\?\\UNC\\") else (raw[4:] if raw.startswith("\\\\?\\") else raw)


def norm_key(raw: str) -> str:
    import sys

    cleaned = strip_win_extended(raw.strip()).replace("\\", "/")
    if sys.platform in ("win32", "darwin"):
        cleaned = cleaned.lower()
    return LEADING_DOT_SLASH_RE.sub("", cleaned).rstrip("/")


def matches_protected(rel: str, prefixes: list[str], check_parent: bool = False, check_root: bool = False, check_glob: bool = False) -> str | None:
    if check_root and rel == "" and prefixes:
        return prefixes[0]
    for pref in prefixes:
        if any(c in pref for c in "*?["):
            if fnmatch.fnmatch(rel, pref) or fnmatch.fnmatch(rel, pref.rstrip("/") + "/*"):
                return pref
            continue
        if rel == pref or rel.startswith(pref + "/"):
            return pref
        if check_parent and rel and pref.startswith(rel + "/"):
            return pref
    if check_glob and any(c in rel for c in "*?["):
        lit = re.split(r"[*?\[]", rel, maxsplit=1)[0]
        segs = rel.split("/")
        wc_idx = next((i for i, s in enumerate(segs) if any(c in s for c in "*?[")), 0)
        wc_head = "/".join(segs[: wc_idx + 1])
        for pref in prefixes:
            if fnmatch.fnmatch(pref, rel) or fnmatch.fnmatch(pref, wc_head) or fnmatch.fnmatch(pref, wc_head + "/*") or (lit and (lit.rstrip("/") == pref or lit.startswith(pref + "/"))) or (lit and ("/" in lit or lit.endswith("/")) and pref.startswith(lit)):
                return pref
    return None


def _to_repo_rel(abs_path: str, root_keys: tuple[str, ...]) -> str | None:
    cand = norm_key(os.path.normpath(strip_win_extended(abs_path)))
    for rk in root_keys:
        if cand == rk:
            return ""
        if cand.startswith(rk + "/"):
            return cand[len(rk) + 1 :]
    return None


def candidate_rels(raw_target: str, root: Path, cwd: Path, root_keys: tuple[str, ...], extra_bases: list[Path] | None = None) -> list[str]:
    t = strip_win_extended(raw_target.strip().strip("'\""))
    if not t or t == "/dev/null":
        return []
    out, seen = [], set()
    t_os = t.replace("/", os.sep)
    paths = [t_os] if os.path.isabs(t_os) else [os.path.join(str(b), t_os) for b in dict.fromkeys([cwd, root, *(extra_bases or ())])]
    for raw in paths:
        for fn in (os.path.normpath, os.path.realpath):
            try:
                val = _to_repo_rel(fn(raw), root_keys)
            except OSError:
                continue
            if val is not None and val not in seen:
                seen.add(val)
                out.append(val)
    return out


def extract_diff_targets(patch_text: str) -> list[str]:
    def _clean(raw: str, strip_prefix: str) -> str:
        p = raw.split("\t", 1)[0].strip().strip('"').replace("\\", "/")
        return p[len(strip_prefix) :] if p.startswith(strip_prefix) else p

    targets = [m.group(1).strip() for m in APPLY_PATCH_RE.finditer(patch_text)]
    targets.extend(m.group(1).strip() for m in GIT_RENAME_RE.finditer(patch_text))
    pending_minus: str | None = None
    for line in patch_text.splitlines():
        if line.startswith("--- "):
            p = _clean(line[4:], "a/")
            pending_minus = None if p == "/dev/null" else p
        elif line.startswith("+++ "):
            p = _clean(line[4:], "b/")
            if p == "/dev/null":
                if pending_minus:
                    targets.append(pending_minus)
            else:
                targets.append(p)
                if pending_minus and pending_minus != p:
                    targets.append(pending_minus)
            pending_minus = None
        elif line.startswith(("diff --git ", "@@ ")):
            pending_minus = None
    return targets


def _split_line_quotes(line: str) -> list[str]:
    parts, buf, quote, i, n = [], [], "", 0, len(line)
    while i < n:
        ch = line[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < n:
                i += 1
                buf.append(line[i])
            elif ch == quote:
                quote = ""
        elif ch in ("'", '"'):
            quote = ch
            buf.append(ch)
        elif ch in (";", "|") or line[i : i + 2] in ("&&", "||"):
            if (seg := "".join(buf).strip()):
                parts.append(seg)
            buf = []
            if line[i : i + 2] in ("&&", "||"):
                i += 1
        else:
            buf.append(ch)
        i += 1
    if (seg := "".join(buf).strip()):
        parts.append(seg)
    return parts


def split_statements(cmd: str) -> list[str]:
    parts, heredocs, hbuf = [], [], []
    for line in cmd.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        if heredocs:
            hbuf.append(line)
            delim, strip_tab = heredocs[0]
            cand = line.lstrip("\t").strip() if strip_tab else line.strip()
            if cand == delim:
                heredocs.pop(0)
                if not heredocs:
                    parts.append("\n".join(hbuf))
                    hbuf = []
            continue
        segs = _split_line_quotes(line)
        found_hd = [(m.group(2) or m.group(3) or m.group(4), bool(m.group(1))) for m in HEREDOC_OP_RE.finditer(line) if not (m.start() > 0 and line[m.start() - 1] == "<") and not line[m.end() :].startswith("<")]
        if found_hd and segs:
            parts.extend(segs[:-1])
            heredocs.extend(found_hd)
            hbuf = [segs[-1]]
        else:
            parts.extend(segs)
    if hbuf:
        parts.append("\n".join(hbuf))
    return parts


def shell_tokens(cmd: str) -> list[str]:
    toks: list[str] = []
    for posix_mode in (True, False):
        with contextlib.suppress(ValueError):
            toks.extend(shlex.split(cmd, posix=posix_mode))
    toks.extend(SHELL_SPLIT_RE.split(cmd))
    seen, cleaned = set(), []
    for tok in toks:
        t = tok.strip().strip("'\"")
        if t.startswith("-") and ":" in t:
            t = t.split(":", 1)[1].strip().strip("'\"")
        if not t or t.startswith("-") or t in seen:
            continue
        seen.add(t)
        cleaned.append(t)
    return cleaned


def _cmd_head(seg: str) -> tuple[str, str]:
    stripped = CMD_PREFIX_RE.sub("", seg.strip())
    first = stripped.split(None, 1)[0].strip("'\"").lower() if stripped else ""
    if "/" in first or "\\" in first:
        first = os.path.basename(first.replace("\\", "/"))
    if first.endswith(".exe"):
        first = first[:-4]
    return stripped, first


def check_shell_command(
    cmd: str,
    prefixes: list[str],
    root: Path,
    cwd: Path,
    root_keys: tuple[str, ...],
    lead_overrides: set[str] | None = None,
) -> tuple[str, str] | None:
    if ENV_SPOOF_RE.search(cmd):
        return ".", (prefixes[0] if prefixes else "REHAB_ENV")
    overrides = lead_overrides or set()
    extra_bases, cur = [], cwd
    segs = split_statements(cmd)
    for sidx, seg in enumerate(segs):
        for m in CD_OP_RE.finditer(seg):
            raw = strip_win_extended((m.group(1) or m.group(2) or m.group(3) or "").strip())
            if raw and raw != "-":
                t_os = raw.replace("/", os.sep)
                for anchor in dict.fromkeys((cur, cwd, root)):
                    cand = Path(os.path.normpath(t_os if os.path.isabs(t_os) else os.path.join(str(anchor), t_os)))
                    if cand not in extra_bases:
                        extra_bases.append(cand)
                cur = Path(os.path.normpath(t_os if os.path.isabs(t_os) else os.path.join(str(cur), t_os)))
        stripped, head = _cmd_head(seg)
        for m in GIT_CD_RE.finditer(stripped):
            gdir = (m.group(1) or m.group(2) or m.group(3) or "").replace("/", os.sep)
            cand = Path(os.path.normpath(gdir if os.path.isabs(gdir) else os.path.join(str(cur), gdir)))
            if cand not in extra_bases:
                extra_bases.append(cand)
        if PWSH_ENCODED_RE.search(stripped) or REHAB_BOOTSTRAP_FORCE_RE.search(stripped):
            return ".", prefixes[0]
        rehab_dests = [m.group(1) or m.group(2) or m.group(3) for m in REHAB_WRITE_FLAG_RE.finditer(stripped)]
        if REHAB_RATCHET_RE.search(stripped):
            rehab_dests.extend(m.group(1) or m.group(2) or m.group(3) for m in REHAB_BL_ARG_RE.finditer(stripped))
        for tok in rehab_dests + [m.group(1) or m.group(2) or m.group(3) or "" for m in CURL_OUT_RE.finditer(stripped)]:
            for rel in candidate_rels(tok, root, cwd, root_keys, extra_bases):
                if rel not in overrides and (matched := matches_protected(rel, prefixes, check_glob=True)):
                    return rel, matched
        if CURL_REMOTE_RE.search(stripped):
            for tok in shell_tokens(stripped):
                if "://" in tok or "/" in tok:
                    base = posixpath.basename(urllib.parse.urlsplit(tok).path)
                    for cand_tok in (base, tok):
                        for rel in candidate_rels(cand_tok, root, cwd, root_keys, extra_bases):
                            if rel not in overrides and (matched := matches_protected(rel, prefixes, check_glob=True)):
                                return rel, matched
        is_pipe_exec = bool(PY_WRITE_RE.search(stripped)) or bool(NODE_EVAL_RE.search(stripped)) or head in ("sh", "bash", "zsh", "pwsh", "powershell")
        is_script_run = head in ("python", "python3", "py", "node") and not (
            ALLOW_PY_MOD_RE.search(stripped) or (ALLOW_PY_SCRIPT_RE.search(stripped) and not REHAB_WRITE_FLAG_RE.search(stripped) and not REHAB_RATCHET_RE.search(stripped)) or any(f in READONLY_FLAGS for f in stripped.split()[1:2])
        )
        is_head_write = head in HEAD_WRITE_CMDS or is_pipe_exec or is_script_run or any(rx.search(stripped) for rx in (SED_INPLACE_RE, PERL_RUBY_INPLACE_RE, AWK_INPLACE_RE, DOTNET_FILE_WRITE_RE, GIT_WRITE_RE))
        if is_head_write:
            if GIT_GLOBAL_WRITE_RE.search(stripped):
                return ".", prefixes[0]
            if (cm := GIT_CLEAN_RE.search(stripped)) and not shell_tokens(re.sub(r"(?:-e|--exclude)(?:\s+\S+|=\S+)", "", cm.group(1))):
                return ".", prefixes[0]
            destructive = head in HEAD_DESTRUCTIVE_CMDS or bool(GIT_DESTRUCTIVE_RE.search(stripped))
            root_wipe = head in HEAD_ROOT_WIPE_CMDS or bool(GIT_ROOT_WIPE_RE.search(stripped))
            tokens, diff_tgts = shell_tokens(stripped), extract_diff_targets(stripped)
            if is_pipe_exec and sidx > 0:
                tokens.extend(shell_tokens(segs[sidx - 1]))
            if PATCH_CMD_RE.search(stripped):
                for tok in tokens:
                    for b in dict.fromkeys([cur, cwd, root, *extra_bases]):
                        p = Path(tok.replace("/", os.sep)) if os.path.isabs(tok) else b / tok.replace("/", os.sep)
                        try:
                            if p.is_file() and p.stat().st_size <= 262_144:
                                diff_tgts.extend(extract_diff_targets(p.read_text(encoding="utf-8", errors="ignore")))
                                break
                        except OSError:
                            continue
            for tok in [*tokens, *diff_tgts]:
                for rel in candidate_rels(tok, root, cwd, root_keys, extra_bases):
                    if rel in overrides and not root_wipe:
                        continue
                    if (matched := matches_protected(rel, prefixes, check_parent=destructive, check_root=root_wipe, check_glob=True)):
                        return rel or ".", matched
        if REDIR_OP_RE.search(seg):
            dests = [m.group(1) or m.group(2) or m.group(3) for m in REDIR_DEST_RE.finditer(seg)]
            for m in TEE_DEST_RE.finditer(seg):
                dests.extend(shell_tokens(m.group(1)))
            for tok in [d for d in dests if d]:
                for rel in candidate_rels(tok, root, cwd, root_keys, extra_bases):
                    if rel not in overrides and (matched := matches_protected(rel, prefixes, check_glob=True)):
                        return rel, matched
    return None
