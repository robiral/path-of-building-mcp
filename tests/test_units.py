"""Offline unit tests: build codes, URL allow-list, HTML extraction, guides."""

from __future__ import annotations

import base64
import re
import zlib

import pytest

from pob_mcp import codes, knowledge, net
from pob_mcp.paths import KNOWLEDGE_DIR
from pob_mcp.poedb import html_to_text

XML = '<?xml version="1.0"?><PathOfBuilding><Build level="90"/></PathOfBuilding>'


def test_code_roundtrip():
    code = codes.encode(XML)
    assert "+" not in code and "/" not in code
    assert codes.decode(code) == XML


def test_decode_accepts_standard_base64_and_whitespace():
    raw = base64.b64encode(zlib.compress(XML.encode())).decode()
    assert codes.decode("  " + raw[:20] + "\n" + raw[20:] + " ") == XML


@pytest.mark.parametrize("bad", ["", "not a code!", "aGVsbG8gd29ybGQ="])
def test_decode_rejects_garbage(bad):
    with pytest.raises(codes.CodeError):
        codes.decode(bad)


def test_decode_rejects_non_pob_payload():
    code = base64.urlsafe_b64encode(zlib.compress(b"<html>nope</html>")).decode()
    with pytest.raises(codes.CodeError, match="not a Path of Building"):
        codes.decode(code)


def test_decode_caps_decompressed_size(monkeypatch):
    monkeypatch.setattr(codes, "MAX_XML_BYTES", 1000)
    bomb = base64.urlsafe_b64encode(zlib.compress(b"<PathOfBuilding>" + b"A" * 100_000)).decode()
    with pytest.raises(codes.CodeError, match="too large"):
        codes.decode(bomb)


@pytest.mark.parametrize(
    "text,url",
    [("https://pobb.in/abc", True), ("pobb.in/abc", True), ("pob://pobbin/x", True), (codes.encode(XML), False), (XML, False)],
)
def test_input_sniffing(text, url):
    assert codes.looks_like_url(text) is url


@pytest.mark.parametrize(
    "url",
    [
        "http://pobb.in/x",
        "https://evil.example/x",
        "https://pobb.in.evil.example/x",
        "https://user:pw@pobb.in/x",
        "https://pobb.in:8443/x",
        "file:///etc/passwd",
        "https://127.0.0.1/x",
    ],
)
def test_allow_list_rejects(url):
    with pytest.raises(net.NetError):
        net.check_url(url, net.BUILD_SITE_HOSTS)


def test_allow_list_accepts():
    assert net.check_url("https://pobb.in/pob/abc", net.BUILD_SITE_HOSTS)
    assert net.check_url("https://cdn.poedb.tw/json/x.json", net.POEDB_HOSTS)


def test_html_to_text_strips_chrome_and_flattens_tables():
    html = (
        "<html><head><title>x</title><script>var a=1;</script></head><body><nav>Menu</nav>"
        "<div id='topbanner970'>AD</div><h1>Arc</h1><p>Deals <b>6</b> damage</p>"
        "<table><tr><th>Level</th><th>Mana</th></tr><tr><td>1</td><td>10</td></tr></table>"
        "<footer>foot</footer></body></html>"
    )
    text = html_to_text(html)
    assert "# Arc" in text
    assert "Deals 6 damage" in text
    assert "Level | Mana" in text and "1 | 10" in text
    for junk in ("var a", "Menu", "AD", "foot"):
        assert junk not in text


def test_guides_exist_and_reject_traversal():
    topics = {t["topic"] for t in knowledge.topics()}
    assert {"workflow", "damage", "defences", "ailments", "buffs", "items", "skills", "config", "modifiers", "tree"} <= topics
    assert {"archetypes", "progression", "economy", "endgame", "improve"} <= topics
    assert knowledge.read("damage").startswith("# ")
    for bad in ("../pyproject", "..\\x", "DAMAGE/../../x", "a b"):
        assert knowledge.read(bad) is None


def test_guide_cross_references_name_existing_topics():
    topics = {t["topic"] for t in knowledge.topics()}
    texts = [p.read_text(encoding="utf-8") for p in sorted(KNOWLEDGE_DIR.glob("*.md"))]
    texts.append((KNOWLEDGE_DIR.parent / "server.py").read_text(encoding="utf-8"))
    refs = set()
    for text in texts:
        refs.update(re.findall(r"guide\('([a-z-]+)'\)", text))
        refs.update(re.findall(r"guides? `([a-z-]+)`", text))
    assert {"improve", "economy", "endgame", "progression", "archetypes"} <= refs
    assert refs - topics == set()
