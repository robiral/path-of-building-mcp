"""Offline acceptance tests for gzip bodies, transient retries and poedb search and page fallbacks."""

from __future__ import annotations

import email.message
import gzip
import io
import time
import urllib.error

import pytest

from pob_mcp import net
from pob_mcp.poedb import PoeDB

NINJA_URL = "https://poe.ninja/poe1/api/economy/x"
SEARCH_URL = "https://www.pathofexile.com/api/trade/search/Covens"


class _Stream:
    def __init__(self, body: bytes, headers: dict[str, str]):
        self.stream = io.BytesIO(body)
        self.headers = email.message.Message()
        for key, value in headers.items():
            self.headers[key] = value

    def read(self, size: int = -1) -> bytes:
        return self.stream.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def _http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(NINJA_URL, code, "Bad Gateway", email.message.Message(), None)


def _opener(monkeypatch, outcomes: list) -> list:
    seen: list = []

    class Opener:
        def open(self, req, timeout=None):
            seen.append(req)
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

    monkeypatch.setattr(net.urllib.request, "build_opener", lambda *handlers: Opener())
    monkeypatch.setattr(net, "RETRY_DELAY", 0.0)
    return seen


def _gzipped(body: bytes) -> _Stream:
    return _Stream(gzip.compress(body), {"Content-Encoding": "gzip"})


def test_gzip_body_is_requested_and_decompressed(monkeypatch):
    seen = _opener(monkeypatch, [_gzipped(b'{"lines": []}')])
    body, headers = net.request(NINJA_URL, net.NINJA_HOSTS)
    assert body == b'{"lines": []}' and headers["content-encoding"] == "gzip"
    sent = {key.lower(): value for key, value in seen[0].header_items()}
    assert sent["accept-encoding"] == "gzip" and "cookie" not in sent


def test_gzip_bomb_stops_at_max_bytes(monkeypatch):
    _opener(monkeypatch, [_gzipped(b"\0" * 5_000_000)])
    with pytest.raises(net.NetError, match="exceeds 1000 bytes"):
        net.request(NINJA_URL, net.NINJA_HOSTS, max_bytes=1000)


@pytest.mark.parametrize("raw", [b"not gzip at all", gzip.compress(b"x" * 100)[:20]])
def test_corrupt_or_truncated_gzip_is_a_net_error(monkeypatch, raw):
    _opener(monkeypatch, [_Stream(raw, {"Content-Encoding": "gzip"})])
    with pytest.raises(net.NetError, match="gzip"):
        net.request(NINJA_URL, net.NINJA_HOSTS)


def test_plain_body_still_respects_max_bytes(monkeypatch):
    _opener(monkeypatch, [_Stream(b"x" * 50, {})])
    with pytest.raises(net.NetError, match="exceeds 10 bytes"):
        net.request(NINJA_URL, net.NINJA_HOSTS, max_bytes=10)


@pytest.mark.parametrize("code", [502, 503, 504])
def test_transient_get_failure_is_retried_once(monkeypatch, code):
    seen = _opener(monkeypatch, [_http_error(code), _Stream(b"{}", {})])
    assert net.request(NINJA_URL, net.NINJA_HOSTS)[0] == b"{}" and len(seen) == 2


def test_get_gives_up_after_one_retry_and_never_retries_other_codes(monkeypatch):
    seen = _opener(monkeypatch, [_http_error(503), _http_error(503), _Stream(b"{}", {})])
    with pytest.raises(net.NetError, match="HTTP 503"):
        net.request(NINJA_URL, net.NINJA_HOSTS)
    assert len(seen) == 2
    seen = _opener(monkeypatch, [_http_error(500), _Stream(b"{}", {})])
    with pytest.raises(net.NetError, match="HTTP 500"):
        net.request(NINJA_URL, net.NINJA_HOSTS)
    assert len(seen) == 1


def test_post_is_never_retried(monkeypatch):
    seen = _opener(monkeypatch, [_http_error(503), _Stream(b"{}", {})])
    with pytest.raises(net.NetError, match="HTTP 503"):
        net.request(SEARCH_URL, net.TRADE_HOSTS, data=b"{}")
    assert len(seen) == 1 and seen[0].get_method() == "POST"


def _db(entries: list[dict]) -> PoeDB:
    db = PoeDB()
    db._index, db._index_time = entries, time.time()
    return db


INDEX = [
    {"label": "Arc", "desc": "Gem", "value": "Arc"},
    {"label": "Arcane Surge", "desc": "Gem", "value": "Arcane_Surge"},
    {"label": "Constitution", "desc": "Passive", "value": "Constitution"},
]


def test_poedb_search_lists_a_category_without_a_query():
    hits = _db(INDEX).search("", kind="Gem")
    assert [hit["title"] for hit in hits] == ["Arc", "Arcane Surge"]
    assert _db(INDEX).search("") == []


def test_poedb_search_without_hits_lists_the_categories():
    (hint,) = _db(INDEX).search("Kaom", kind="Gem")
    assert hint["noResults"] is True and hint["categories"] == ["Gem", "Passive"] and hint["page"] is None
    assert "category 'Gem'" in hint["hint"]


def test_poedb_page_find_miss_returns_the_headings(monkeypatch):
    db = PoeDB()
    html = "<h1>Arc</h1><p>Arc chains.</p><h2>Level Effect</h2><p>x</p><h3>Quality</h3>"
    monkeypatch.setattr(db, "_fetch_text", lambda url, max_bytes=0: html)
    page = db.page("Arc_V2", find="zzz-not-there")
    assert page["found"] is False and page["headings"] == ["# Arc", "## Level Effect", "### Quality"]
    assert "Level Effect" in page["text"] and "not on this page" in page["text"]
    assert db.page("Arc_V2", find="chains")["text"].startswith("# Arc")
