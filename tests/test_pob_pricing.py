"""Offline coverage of build omissions, named gear, item headers and repeated search requests."""

import asyncio
import json

import pytest
from test_prices_v2 import KAOM, _trade

from pob_mcp import prices, toolset_prices


def test_repeated_partial_names_preserve_distinct_variants():
    ninja = _trade()[0].ninja
    once = ninja.lookup("a", "Covens", limit=3)
    assert len(once["a"]) == 3
    assert ninja.lookup(["a", "a"], "Covens", limit=3) == once


def test_named_magic_header_keeps_the_base_and_real_mods():
    named = prices.parse_item_text("Rarity: Magic\nFrost\nVaal Regalia\nItem Level: 84\n+90 to maximum Life")
    assert (named["name"], named["base"]) == ("Frost", "Vaal Regalia")
    single = prices.parse_item_text("Rarity: Magic\nVaal Regalia of Life\n+90 to maximum Life\nCorrupted")
    assert single["base"] is None and single["mods"] == named["mods"]
    for separator in ("--------", "Item Level: 84", "Implicits: 0"):
        single = prices.parse_item_text(f"Rarity: Magic\nVaal Regalia of Life\n{separator}\n+90 to maximum Life")
        assert single["base"] is None
        assert named["mods"] == single["mods"] == [("explicit", "+90 to maximum Life")]


@pytest.mark.parametrize(("broken", "kind"), [("tree_allocated", "tattoo"), ("build_item_set_read", "item_set")])
def test_requested_section_failure_prevents_complete(monkeypatch, broken, kind):
    _trade(monkeypatch=monkeypatch)

    async def read(method, **kwargs):
        if method == broken:
            raise ValueError("unavailable")
        if method == "items_list":
            return {"equipped": [{"slot": "Body Armour", "item": KAOM}]}
        return {}

    monkeypatch.setattr(toolset_prices, "run", read)
    result = json.loads(asyncio.run(toolset_prices.price_build(league="Covens", item_set="Guardian")))
    assert result["total"]["chaos"] == 80 and "unavailable" in result["warning"]
    assert result["complete"] is False
    assert result["coverage"]["excludedKinds"] == [kind]


def test_named_loadouts_price_their_own_overrides_and_preserve_sides(monkeypatch):
    _trade(monkeypatch=monkeypatch)

    async def read(method, name):
        assert method == "build_loadout_read"
        overrides = {"1": {"tattoo": "Tattoo of the Ramako Scout"}} if name == "A" else ["Runegraft of the Warp"]
        return {"loadout": name, "items": [{**KAOM, "slot": "Body Armour"}],
                "sideItems": [{**KAOM, "slot": "Weapon 1 Swap"}], "overrides": overrides}

    monkeypatch.setattr(toolset_prices, "run", read)
    for name, value in (("A", 85), ("B", 100)):
        result = json.loads(asyncio.run(toolset_prices.price_build(league="Covens", loadout=name)))
        assert result["loadout"] == name and result["complete"]
        assert result["total"]["chaos"] == value
        assert result["excludedSlots"]["total"]["chaos"] == 80
