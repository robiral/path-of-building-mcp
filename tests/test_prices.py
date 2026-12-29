"""Offline tests for live prices: net boundary, rate limiter and poe.ninja lookups."""

from __future__ import annotations

import email.message
import urllib.error

import pytest
from price_fakes import NINJA_ROUTES, FakeClock, FakeHTTP

from pob_mcp import net, prices
from pob_mcp.prices_ninja import LEAGUE_ENV


class _Response:
    def __init__(self, body: bytes, headers: dict[str, str]):
        self.body = body
        self.headers = email.message.Message()
        for key, value in headers.items():
            self.headers[key] = value

    def read(self, _n: int) -> bytes:
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def _opener(monkeypatch, outcome) -> list:
    seen: list = []

    class Opener:
        def open(self, req, timeout=None):
            seen.append(req)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

    monkeypatch.setattr(net.urllib.request, "build_opener", lambda *handlers: Opener())
    return seen


def test_request_returns_headers_and_sends_no_credentials(monkeypatch):
    seen = _opener(monkeypatch, _Response(b"{}", {"X-Rate-Limit-Rules": "Ip"}))
    body, headers = net.request("https://www.pathofexile.com/api/trade/search/Covens", net.TRADE_HOSTS, data=b"{}")
    assert body == b"{}" and headers == {"x-rate-limit-rules": "Ip"}
    sent = {key.lower(): value for key, value in seen[0].header_items()}
    assert seen[0].get_method() == "POST" and sent["content-type"] == "application/json"
    assert sent["user-agent"].startswith("pob-mcp/") and "robiral/path-of-building-mcp" in sent["user-agent"]
    assert "cookie" not in sent and "authorization" not in sent


def test_http_429_raises_rate_limited(monkeypatch):
    headers = email.message.Message()
    headers["Retry-After"] = "7"
    _opener(monkeypatch, urllib.error.HTTPError("https://www.pathofexile.com/api/trade/fetch/x", 429, "Too Many", headers, None))
    with pytest.raises(net.RateLimited) as caught:
        net.request("https://www.pathofexile.com/api/trade/fetch/x", net.TRADE_HOSTS)
    assert caught.value.retry_after == 7.0 and isinstance(caught.value, net.NetError)


@pytest.mark.parametrize(
    "url,allowed",
    [
        ("https://www.pathofexile.com/api/trade/fetch/abc", net.TRADE_HOSTS),
        ("https://www.pathofexile.com/login", net.TRADE_HOSTS),
        ("https://poe.ninja/api/trade/search/Covens", net.NINJA_HOSTS),
        ("https://evil.example/api/trade/search/Covens", net.TRADE_HOSTS),
        ("https://poe.ninja/poe1/api/economy/exchange/current/overview", net.NINJA_HOSTS),
    ],
)
def test_post_refused_outside_trade_search(monkeypatch, url, allowed):
    seen = _opener(monkeypatch, _Response(b"{}", {}))
    with pytest.raises(net.NetError, match="not on the allow-list|outside|POST is only allowed"):
        net.request(url, allowed, data=b"{}")
    assert seen == []


@pytest.mark.parametrize(
    "url,allowed,prefix",
    [
        ("https://www.pathofexile.com/my-account", net.TRADE_HOSTS, None),
        ("https://www.pathofexile.com/api/trade/../../my-account", net.TRADE_HOSTS, net.TRADE_PREFIX),
        ("https://poe.ninja/pob/abc", net.NINJA_HOSTS, net.NINJA_PREFIX),
        ("https://www.pathofexile.com/api/trade/data/stats", net.TRADE_HOSTS, net.POST_PREFIX),
    ],
)
def test_get_refused_outside_path_prefix(monkeypatch, url, allowed, prefix):
    seen = _opener(monkeypatch, _Response(b"{}", {}))
    with pytest.raises(net.NetError, match="outside"):
        net.request(url, allowed, path_prefix=prefix)
    assert seen == []


def test_redirect_keeps_path_prefix():
    handler = net._AllowListRedirect(net.NINJA_HOSTS, net.NINJA_PREFIX)
    with pytest.raises(net.NetError):
        handler.redirect_request(None, None, 302, "Found", {}, "https://poe.ninja/pob/abc")


def test_rate_limiter_waits_for_the_window():
    clock = FakeClock()
    limiter = prices.RateLimiter(clock=clock, sleep=clock.sleep)
    for _ in range(5):
        limiter.acquire("search", max_wait=0)
    assert limiter.wait_time("search") == pytest.approx(10)
    clock.now += 4
    assert limiter.wait_time("search") == pytest.approx(6)
    with pytest.raises(net.RateLimited) as caught:
        limiter.acquire("search", max_wait=1)
    assert caught.value.retry_after == pytest.approx(6)
    limiter.acquire("search", max_wait=10)
    assert clock.slept == [pytest.approx(6)]


def test_rate_limiter_adopts_server_rules_state_and_penalty():
    clock = FakeClock()
    limiter = prices.RateLimiter(clock=clock, sleep=clock.sleep)
    limiter.update("fetch", "2:5:60", "2:5:0")
    assert limiter.wait_time("fetch") == pytest.approx(5)
    limiter.update("fetch", "2:5:60", "0:5:30")
    assert limiter.wait_time("fetch") == pytest.approx(30)
    with pytest.raises(net.RateLimited):
        limiter.acquire("fetch", max_wait=10)
    limiter.penalize("search", 45)
    assert limiter.wait_time("search") == pytest.approx(45)


def test_ninja_current_league_skips_hardcore_ruthless_and_other_realms(monkeypatch):
    monkeypatch.delenv(LEAGUE_ENV, raising=False)
    http = FakeHTTP(NINJA_ROUTES)
    assert prices.Ninja(request=http).current_league() == "Covens"
    assert prices.Ninja(request=FakeHTTP({"/api/trade/data/leagues": {"result": [{"id": "Standard", "realm": "pc"}]}})).current_league() == "Standard"


def test_ninja_rates_and_missing_currency():
    rates = prices.Ninja(request=FakeHTTP(NINJA_ROUTES)).rates("Covens")
    assert rates["chaosPerDivine"] == 200.0
    assert rates["chaos"]["chaos"] == 1.0 and rates["chaos"]["exalted"] == 10.0 and rates["chaos"]["divine orb"] == 200.0
    assert prices.to_chaos(3, "divine", rates) == 600.0
    assert prices.to_chaos(3, "mirror", rates) is None


def test_ninja_lookup_gem_filters_and_divine_conversion():
    ninja = prices.Ninja(request=FakeHTTP(NINJA_ROUTES))
    rows = ninja.lookup(["arc"], "Covens", gem_level=20, corrupted=False)["arc"]
    assert [row["variant"] for row in rows] == ["20/20"]
    assert rows[0]["divine"] == 0.5 and rows[0]["lowConfidence"] is True and rows[0]["type"] == "SkillGem"
    rows = ninja.lookup(["Arc"], "Covens", gem_level=20)["Arc"]
    assert [row["variant"] for row in rows] == ["20/20", "20/20c"]
    assert [row["variant"] for row in ninja.lookup("Arc", "Covens", gem_quality=0)["Arc"]] == ["1"]


def test_ninja_lookup_links_filter():
    ninja = prices.Ninja(request=FakeHTTP(NINJA_ROUTES))
    assert [row["chaos"] for row in ninja.lookup(["Voltaxic Rift"], "Covens", links=6)["Voltaxic Rift"]] == [300]
    assert [row["chaos"] for row in ninja.lookup(["Voltaxic Rift"], "Covens", links=0)["Voltaxic Rift"]] == [20]


def test_ninja_gem_filters_leave_non_gems_in_a_mixed_lookup():
    ninja = prices.Ninja(request=FakeHTTP(NINJA_ROUTES))
    found = ninja.lookup(["Kaom's Heart", "Arc"], "Covens", gem_level=20, gem_quality=20)
    assert [row["chaos"] for row in found["Kaom's Heart"]] == [80]
    assert {row["variant"] for row in found["Arc"]} == {"20/20", "20/20c"}


def test_ninja_lookup_stops_at_first_exact_type_and_caches():
    http = FakeHTTP(NINJA_ROUTES)
    ninja = prices.Ninja(request=http)
    result = ninja.lookup(["Kaom's Heart"], "Covens")
    assert result["Kaom's Heart"][0]["chaos"] == 80 and result["Kaom's Heart"][0]["divine"] == 0.4
    assert not any("SkillGem" in call["url"] for call in http.calls)
    count = len(http.calls)
    ninja.lookup(["Kaom's Heart"], "Covens")
    assert len(http.calls) == count


def test_ninja_lookup_substring_exchange_and_unknown_type():
    ninja = prices.Ninja(request=FakeHTTP(NINJA_ROUTES))
    assert ninja.lookup(["Divine Orb"], "Covens")["Divine Orb"] == [{"name": "Divine Orb", "type": "Currency", "chaos": 200.0, "divine": 1.0}]
    names = [row["name"] for row in ninja.lookup(["arcane"], "Covens", item_type="skillgem")["arcane"]]
    assert names == ["Arcane Surge Support"]
    with pytest.raises(ValueError):
        ninja.lookup(["x"], "Covens", item_type="Nope")
