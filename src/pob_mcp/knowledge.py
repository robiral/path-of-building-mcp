"""Bundled mechanics guides (Markdown files in ``knowledge/``)."""

from __future__ import annotations

import re

from .paths import KNOWLEDGE_DIR

_TOPIC = re.compile(r"^[a-z0-9-]+$")


def topics() -> list[dict[str, str]]:
    """List guide topics with their titles."""
    out = []
    for file in sorted(KNOWLEDGE_DIR.glob("*.md")):
        first = file.read_text(encoding="utf-8").splitlines()[0] if file.stat().st_size else file.stem
        out.append({"topic": file.stem, "title": first.lstrip("# ").strip()})
    return out


def read(topic: str) -> str | None:
    """Return a guide's Markdown, or None for an unknown topic."""
    name = topic.strip().lower().removesuffix(".md")
    if not _TOPIC.match(name):
        return None
    file = KNOWLEDGE_DIR / f"{name}.md"
    return file.read_text(encoding="utf-8") if file.is_file() else None
