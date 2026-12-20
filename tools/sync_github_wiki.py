from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def normalize_wiki_url(repo_root: Path, explicit: str | None) -> str:
    if explicit:
        return explicit.rstrip("/")
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=True,
    )
    url = proc.stdout.strip()
    ssh = re.match(r"^(?:ssh://)?git@([^:/]+)[:/](.+?)(?:\.git)?/?$", url)
    if ssh:
        url = f"https://{ssh.group(1)}/{ssh.group(2)}"
    url = re.sub(r"\.git/?$", "", url).rstrip("/")
    return f"{url}.wiki.git"


def render_pages(wiki_dir: Path, out_dir: Path) -> list[str]:
    if not wiki_dir.is_dir():
        raise FileNotFoundError(f"Missing wiki directory: {wiki_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for src in sorted(wiki_dir.glob("*.md")):
        shutil.copy2(src, out_dir / src.name)
        written.append(src.name)
    return written


def remove_stale_pages(wiki_dir: Path, out_dir: Path) -> list[str]:
    """Delete ``*.md`` pages in ``out_dir`` that no longer exist in ``wiki_dir``; return their names."""
    keep = {src.name for src in wiki_dir.glob("*.md")}
    removed: list[str] = []
    for page in sorted(out_dir.glob("*.md")):
        if page.name not in keep:
            page.unlink()
            removed.append(page.name)
    return removed


def push_wiki(wiki_dir: Path, wiki_url: str, message: str) -> list[str]:
    with tempfile.TemporaryDirectory(prefix="gh-wiki-") as tmp:
        clone_dir = Path(tmp) / "wiki"
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        subprocess.run(
            ["git", "clone", "--depth", "1", wiki_url, str(clone_dir)],
            env=env,
            check=True,
        )
        pages = render_pages(wiki_dir, clone_dir)
        remove_stale_pages(wiki_dir, clone_dir)
        subprocess.run(["git", "-C", str(clone_dir), "add", "-A"], env=env, check=True)
        status = subprocess.run(
            ["git", "-C", str(clone_dir), "status", "--porcelain"],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        ).stdout.strip()
        if status:
            subprocess.run(
                ["git", "-C", str(clone_dir), "commit", "-m", message],
                env=env,
                check=True,
            )
            subprocess.run(["git", "-C", str(clone_dir), "push", "origin", "HEAD"], env=env, check=True)
        return pages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render or push wiki/*.md to the repository GitHub Wiki.")
    parser.add_argument("--wiki-dir", type=Path, default=REPO_ROOT / "wiki")
    parser.add_argument("--wiki-url", help="Explicit .wiki.git remote URL")
    parser.add_argument("--out", type=Path, help="Render pages to a local directory without pushing")
    parser.add_argument("--push", action="store_true", help="Clone the GitHub wiki repo and push updates")
    parser.add_argument("--message", default="Sync wiki pages from repository wiki/", help="Commit message when pushing")
    args = parser.parse_args(argv)

    if args.out:
        pages = render_pages(args.wiki_dir, args.out)
        sys.stdout.write(f"Rendered {len(pages)} pages to {args.out}: {', '.join(pages)}\n")
        return 0
    if args.push:
        url = normalize_wiki_url(REPO_ROOT, args.wiki_url)
        pages = push_wiki(args.wiki_dir, url, args.message)
        sys.stdout.write(f"Synced {len(pages)} pages to {url}: {', '.join(pages)}\n")
        return 0
    pages = sorted(p.name for p in args.wiki_dir.glob("*.md"))
    sys.stdout.write(f"Dry-run: {len(pages)} wiki pages ready: {', '.join(pages)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
