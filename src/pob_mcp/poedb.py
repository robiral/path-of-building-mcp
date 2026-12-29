"""poedb.tw lookups: title search via the site's autocomplete index and page-to-text extraction."""

from __future__ import annotations

import json
import re
import threading
import time
from html.parser import HTMLParser
from urllib.parse import quote

from . import net

BASE = "https://poedb.tw/us/"
CDN = "https://cdn.poedb.tw/"
INDEX_TTL = 24 * 3600
CATEGORY_LIMIT = 80
HEADING_LIMIT = 80

_SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "form", "button", "select", "iframe", "head"}
_BLOCK = {
    "p", "div", "br", "li", "ul", "ol", "tr", "table", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6",
    "dd", "dt", "blockquote", "hr", "tbody", "thead",
}
_SKIP_IDS = re.compile(r"(banner|consent|echarts|ads?\b|nitropay)", re.I)


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.stack: list[tuple[str, bool]] = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        skip = tag in _SKIP or bool(_SKIP_IDS.search(attr.get("id") or ""))
        if tag in ("br", "hr", "img", "input", "meta", "link"):
            if tag in ("br", "hr") and not self.skip_depth:
                self.parts.append("\n")
            return
        self.stack.append((tag, skip))
        if skip:
            self.skip_depth += 1
        if self.skip_depth:
            return
        if tag in ("td", "th"):
            self.parts.append(" | ")
        elif tag in _BLOCK:
            self.parts.append("\n")
        if tag in ("h1", "h2", "h3", "h4"):
            self.parts.append("#" * int(tag[1]) + " ")
        elif tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag):
        open_tags = [open_tag for open_tag, _ in self.stack]
        while tag in open_tags and self.stack:
            open_tag, skip = self.stack.pop()
            if skip:
                self.skip_depth -= 1
            if open_tag == tag:
                break
        if not self.skip_depth and tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def text(self) -> str:
        raw = "".join(self.parts)
        lines = []
        for line in raw.splitlines():
            cleaned = re.sub(r"[ \t ]+", " ", line).strip()
            cleaned = re.sub(r"^(\| )+", "", cleaned)
            if cleaned and cleaned != "|":
                lines.append(cleaned)
        deduped: list[str] = []
        for line in lines:
            if not deduped or deduped[-1] != line:
                deduped.append(line)
        return "\n".join(deduped)


def html_to_text(html: str) -> str:
    """Convert a poedb HTML page into readable plain text (navigation, scripts and ads removed)."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    return parser.text()


class PoeDB:
    """Cached client for poedb.tw (search index refreshed daily)."""

    def __init__(self) -> None:
        self._index: list[dict] | None = None
        self._index_time = 0.0
        self._pages: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()
        self._pages_lock = threading.Lock()

    def _fetch_text(self, url: str, max_bytes: int = net.DEFAULT_MAX_BYTES) -> str:
        return net.fetch(url, net.POEDB_HOSTS, max_bytes=max_bytes).decode("utf-8", "replace")

    def _load_index(self) -> list[dict]:
        with self._lock:
            if self._index is not None and time.time() - self._index_time < INDEX_TTL:
                return self._index
            home = self._fetch_text(BASE)
            match = re.search(r"https://cdn\.poedb\.tw/js/poedb_header\.[0-9a-f]+\.js", home)
            if not match:
                raise net.NetError("Could not locate poedb's search index (site layout changed)")
            script = self._fetch_text(match.group(0))
            name = re.search(r"'autocomplete_us\.json'\s*:\s*'([\w.]+)'", script)
            if not name:
                raise net.NetError("Could not locate poedb's search index file")
            data = json.loads(self._fetch_text(CDN + "json/" + name.group(1), 16 * 1024 * 1024))
            self._index = [entry for entry in data if isinstance(entry, dict) and entry.get("value")]
            self._index_time = time.time()
            return self._index

    def search(self, query: str, kind: str | None = None, limit: int = 15) -> list[dict]:
        """Rank poedb pages whose title contains every word of ``query``; ``kind`` filters the category label.

        An empty ``query`` lists the pages of ``kind``. With no hits the single result carries ``noResults`` and the
        index's category labels, so the next search can pick a valid ``kind``.
        """
        words = [w for w in (query or "").lower().split() if w]
        if not words and not kind:
            return []
        index = self._load_index()
        scored = []
        for entry in index:
            label = str(entry.get("label", "")).strip()
            low = label.lower()
            desc = str(entry.get("desc", ""))
            if kind and kind.lower() not in desc.lower():
                continue
            if all(w in low for w in words):
                exact = bool(words) and low == query.lower().strip()
                starts = bool(words) and low.startswith(words[0])
                scored.append((0 if exact else 1 if starts else 2, len(label), label, desc, str(entry["value"])))
        if not scored:
            categories = sorted({str(entry.get("desc", "")).strip() for entry in index} - {""})
            hint = f"No poedb page title matches '{query}'" + (f" in category '{kind}'" if kind else "")
            return [{"title": None, "category": None, "page": None, "url": None, "noResults": True,
                     "hint": hint + "; try fewer words or one of these categories.", "categories": categories[:CATEGORY_LIMIT]}]
        scored.sort()
        return [
            {"title": label, "category": desc, "page": value, "url": BASE + quote(value, safe="/_-.()'")}
            for _, _, label, desc, value in scored[:limit]
        ]

    def page(self, page: str, offset: int = 0, max_chars: int = 12000, find: str | None = None) -> dict:
        """Fetch a poedb page (slug like 'Arc' or a full poedb URL) as plain text, paged by characters."""
        slug = page.strip()
        if slug.startswith("https://"):
            net.check_url(slug, net.POEDB_HOSTS)
            url = slug
        else:
            slug = slug.strip("/").replace(" ", "_")
            if slug.startswith("us/"):
                slug = slug[3:]
            url = BASE + quote(slug, safe="/_-.()'?=&")
        with self._pages_lock:
            cached = self._pages.get(url)
        if cached and time.time() - cached[0] < 3600:
            text = cached[1]
        else:
            text = html_to_text(self._fetch_text(url))
            with self._pages_lock:
                self._pages[url] = (time.time(), text)
                while len(self._pages) > 64:
                    self._pages.pop(next(iter(self._pages)))
        if find:
            match = re.search(re.escape(find), text, re.IGNORECASE)
            if match is None:
                headings = [line for line in text.splitlines() if line.startswith("#")][:HEADING_LIMIT]
                note = f"'{find}' is not on this page. Its headings:\n" + "\n".join(headings) if headings else f"'{find}' is not on this page."
                return {"url": url, "found": False, "totalChars": len(text), "headings": headings, "text": note}
            context = min(200, max(0, max_chars - len(find)))
            start = max(0, match.start() - context)
            line = text.rfind("\n", 0, start) + 1
            offset = line if match.end() - line <= max_chars else start
        chunk = text[offset : offset + max_chars]
        end = offset + len(chunk)
        return {
            "url": url,
            "offset": offset,
            "totalChars": len(text),
            "nextOffset": end if end < len(text) else None,
            "text": chunk,
        }
