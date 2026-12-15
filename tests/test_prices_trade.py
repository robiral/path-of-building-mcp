"""Offline tests for the trade client: stat matching, search bodies, listings, item text and rate limits."""

from __future__ import annotations

import json

import pytest
from price_fakes import FETCH, HASHES, QUERY_ID, SEARCH, SECRET_ACCOUNT, trade_with

from pob_mcp import net, prices


@pytest.mark.parametrize(
    "line,expected",
    [
        ("+92 to maximum Life", ("explicit.stat_3299347043", 92.0)),
        ("Adds 10 to 20 Physical Damage to Attacks", ("explicit.stat_3032590688", 15.0)),
        ("{crafted}+30 to Intelligence", ("crafted.stat_328541901", 30.0)),
        ("{range:0.5}{tags:life}+70 to maximum Life", ("explicit.stat_3299347043", 70.0)),
        ("+15 to maximum Life (implicit)", ("implicit.stat_3299347043", 15.0)),
        ("10% reduced Movement Speed", ("explicit.stat_2250533757", -10.0)),
        ("-12% to Fire Resistance", ("explicit.stat_3372524247", -12.0)),
        ("Your hits can't be Evaded by Blinded Enemies", None),
    ],
)
def test_match_line(line, expected):
    trade, _, _ = trade_with({})
    assert trade.match_line(line) == expected


def test_match_line_prefers_local_stats_for_weapons_and_armour():
    trade, _, _ = trade_with({})
    assert trade.match_line("Adds 5 to 9 Physical Damage", local=True) == ("explicit.stat_1940865751", 7.0)
    assert trade.match_line("Adds 5 to 9 Physical Damage") == ("explicit.stat_960081730", 7.0)


def test_search_builds_body_converts_prices_and_hides_sellers():
    trade, http, _ = trade_with({"/api/trade/search/": SEARCH, "/api/trade/fetch/": FETCH})
    result = trade.search(
        "Hardcore Covens",
        base="Vaal Regalia",
        stats=[("explicit.stat_3299347043", 80, None)],
        pseudo={"total life": 100},
        item_level_min=80,
        links_min=5,
        rarity="nonunique",
        limit=5,
    )
    post = next(call for call in http.calls if call["data"] is not None)
    assert post["url"] == "https://www.pathofexile.com/api/trade/search/Hardcore%20Covens"
    assert json.loads(post["data"]) == {
        "query": {
            "status": {"option": "online"},
            "type": "Vaal Regalia",
            "stats": [
                {
                    "type": "and",
                    "filters": [
                        {"id": "explicit.stat_3299347043", "value": {"min": 80}},
                        {"id": "pseudo.pseudo_total_life", "value": {"min": 100}},
                    ],
                }
            ],
            "filters": {
                "type_filters": {"filters": {"rarity": {"option": "nonunique"}}},
                "misc_filters": {"filters": {"ilvl": {"min": 80}}},
                "socket_filters": {"filters": {"links": {"min": 5}}},
            },
        },
        "sort": {"price": "asc"},
    }
    fetch = next(call for call in http.calls if "/fetch/" in call["url"])
    assert fetch["url"] == f"https://www.pathofexile.com/api/trade/fetch/{HASHES[0]},{HASHES[1]}?query={QUERY_ID}"
    assert result["url"] == f"https://www.pathofexile.com/trade/search/Hardcore%20Covens/{QUERY_ID}"
    first, second = result["listings"]
    assert first["chaos"] == 400.0 and first["divine"] == 2.0 and first["name"] == "Gloom Veil"
    assert second["chaos"] == 30.0 and second["divine"] == 0.15 and second["name"] is None
    assert first["mods"] == ["+20 to maximum Life (implicit)", "+92 to maximum Life", "+30 to Intelligence (crafted)"]
    assert first["itemText"].split("\n") == [
        "Rarity: RARE",
        "Gloom Veil",
        "Vaal Regalia",
        "Quality: 20",
        "Sockets: B-B G",
        "Item Level: 84",
        "Implicits: 1",
        "+20 to maximum Life",
        "+92 to maximum Life",
        "{crafted}+30 to Intelligence",
        "Corrupted",
    ]
    assert second["itemText"].startswith("Rarity: NORMAL\nVaal Regalia\n")
    dumped = json.dumps(result)
    assert SECRET_ACCOUNT not in dumped and "SecretCharacter" not in dumped and "whisper" not in dumped


def test_search_rejects_bad_inputs():
    trade, _, _ = trade_with({"/api/trade/search/": {**SEARCH, "id": "../../my-account"}})
    with pytest.raises(net.NetError):
        trade.search("Covens", base="Vaal Regalia")
    with pytest.raises(ValueError):
        trade.search("Covens", pseudo={"luck": 5})
    with pytest.raises(ValueError):
        trade.search("Covens", rarity="legendary")
    with pytest.raises(ValueError):
        trade.search("Covens", stats=[("explicit.stat_1\"}", 1, None)])


def test_trade_429_penalizes_and_refuses_until_the_wait_passes():
    limited = net.RateLimited("slow down", 60.0, {"x-rate-limit-rules": "Ip", "x-rate-limit-ip": "5:10:60", "x-rate-limit-ip-state": "6:10:60"})
    trade, http, clock = trade_with({"/api/trade/search/": limited})
    with pytest.raises(net.RateLimited) as caught:
        trade.search("Covens", base="Vaal Regalia")
    assert caught.value.retry_after == pytest.approx(60)
    posts = [call for call in http.calls if call["data"] is not None]
    assert len(posts) == 1
    with pytest.raises(net.RateLimited):
        trade.search("Covens", base="Vaal Regalia")
    assert len([call for call in http.calls if call["data"] is not None]) == 1
    clock.now += 61
    assert trade.limiter.wait_time("search") == 0


def test_trade_headers_update_the_limiter():
    headers = {"X-Rate-Limit-Rules": "Ip", "X-Rate-Limit-Ip": "1:10:60", "X-Rate-Limit-Ip-State": "1:10:0"}
    trade, _, _ = trade_with({"/api/trade/search/": (SEARCH, headers), "/api/trade/fetch/": FETCH})
    trade.search("Covens", base="Vaal Regalia")
    assert trade.limiter.wait_time("search") == pytest.approx(10)


POB_TEXT = """Rarity: RARE
Doom Shell
Vaal Regalia
Quality: 20
Sockets: B-B-B
LevelReq: 68
Item Level: 84
Implicits: 1
+15 to maximum Life
{range:0.5}+92 to maximum Life
{crafted}+30 to Intelligence
Your hits can't be Evaded by Blinded Enemies
Corrupted"""


def test_search_item_text_matches_mods_with_tolerance():
    trade, http, _ = trade_with({"/api/trade/search/": SEARCH, "/api/trade/fetch/": FETCH})
    result = trade.search_item_text("Covens", POB_TEXT, tolerance=0.1)
    query = json.loads(next(call for call in http.calls if call["data"] is not None)["data"])["query"]
    assert query["type"] == "Vaal Regalia" and "name" not in query
    assert query["filters"]["type_filters"]["filters"]["rarity"]["option"] == "nonunique"
    assert query["stats"][0]["filters"] == [
        {"id": "implicit.stat_3299347043", "value": {"min": 13}},
        {"id": "explicit.stat_3299347043", "value": {"min": 82}},
        {"id": "crafted.stat_328541901", "value": {"min": 27}},
    ]
    assert result["unmatched"] == ["Your hits can't be Evaded by Blinded Enemies"]
    assert len(result["listings"]) == 2


def test_parse_item_text_in_game_format():
    text = "Item Class: Rings\nRarity: Unique\nBerek's Grip\nTwo-Stone Ring\n--------\nRequirements:\nLevel: 20\n--------\nItem Level: 80\n--------\n+12% to Fire Resistance (implicit)\n--------\nAdds 1 to 50 Lightning Damage to Spells and Attacks"
    parsed = prices.parse_item_text(text)
    assert parsed["rarity"] == "UNIQUE" and parsed["name"] == "Berek's Grip" and parsed["base"] == "Two-Stone Ring"
    assert parsed["local"] is False
    assert parsed["mods"] == [("explicit", "+12% to Fire Resistance (implicit)"), ("explicit", "Adds 1 to 50 Lightning Damage to Spells and Attacks")]
    assert prices.parse_item_text(POB_TEXT)["local"] is True


def test_pseudo_ids_resolve_friendly_names():
    assert prices.pseudo_id("total elemental resistance") == "pseudo.pseudo_total_elemental_resistance"
    assert prices.pseudo_id("all_attributes") == "pseudo.pseudo_total_all_attributes"
    assert prices.pseudo_id("pseudo.pseudo_total_life") == "pseudo.pseudo_total_life"
