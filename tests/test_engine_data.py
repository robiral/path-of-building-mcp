"""Game data lookups: uniques, bases, affixes, enchants, anoints and build-site links."""

from __future__ import annotations

import pytest

from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine


@pytest.fixture()
def blank(engine):
    engine.call("build_new", className="Witch", level=90)
    return engine


def test_search_uniques_by_name(blank):
    found = blank.call("data_search_uniques", query="Kaom's Heart", limit=3)["uniques"]
    assert found[0] == {"base": "Glorious Plate", "name": "Kaom's Heart", "type": "Body Armour"}


def test_search_uniques_by_mod_text(blank):
    names = [u["name"] for u in blank.call("data_search_uniques", query="Chaos Inoculation", searchMods=True)["uniques"]]
    assert "Impossible Escape" in names


def test_uniques_sharing_a_title_are_each_named_by_base(blank):
    found = blank.call("data_search_uniques", query="Combat Focus")["uniques"]
    names = ["Combat Focus, Cobalt Jewel", "Combat Focus, Crimson Jewel", "Combat Focus, Viridian Jewel"]
    assert [u["name"] for u in found] == names and [u["base"] for u in found] == [n.split(", ")[1] for n in names]
    choices = " \\| ".join(names)
    with pytest.raises(PobError, match=f"'combat focus' comes on 3 bases; pass the name as one of: {choices}"):
        blank.call("items_equip_unique", name="combat focus")
    socket = blank.call("tree_search", query="Basic Jewel Socket", limit=1)["nodes"][0]["id"]
    blank.call("tree_allocate", nodes=[socket])
    blank.call("items_equip_unique", name="combat focus, cobalt jewel", slot=f"Jewel {socket}")
    assert blank.call("items_get", slot=f"Jewel {socket}")["base"] == "Cobalt Jewel"
    unsupported = blank.call("data_coverage", scope="all", query="Prismatic Skills cannot choose", limit=10)["findings"]
    assert sorted((f["name"], f["line"].rsplit(" ", 1)[1]) for f in unsupported) == [
        (names[0], "Fire"), (names[1], "Cold"), (names[2], "Lightning")]
    assert [u["name"] for u in blank.call("data_search_uniques", query="Stormblood")["uniques"]] == [
        "Stormblood, Sapphire Flask", "Stormblood, Topaz Flask"]
    blank.call("items_equip_unique", name="doomfletch")
    assert blank.call("items_get", slot="Weapon 1")["name"] == "Doomfletch, Royal Bow"


def test_search_bases_sorted_by_level(blank):
    result = blank.call("data_search_bases", type="Ring", limit=50)
    assert len(result["bases"]) == min(result["count"], 50)
    levels = [b["levelRequirement"] for b in result["bases"]]
    assert result["count"] > 10 and levels == sorted(levels, reverse=True)
    assert all(b["type"] == "Ring" for b in result["bases"])


def test_search_mods_natural_have_weights(blank):
    result = blank.call("data_search_mods", base="Iron Ring", query="maximum Life", limit=50)
    assert result["itemType"] == "Ring" and result["mods"]
    assert all(m["source"] == "natural" and m["weight"] > 0 for m in result["mods"])
    assert any(m["text"].startswith("+(") and "to maximum Life" in m["text"] for m in result["mods"])


def test_search_mods_crafted_and_essence(blank):
    crafted = blank.call("data_search_mods", base="Iron Ring", source="crafted", query="Life")["mods"]
    assert crafted and all(m["source"] == "crafted" for m in crafted)
    essences = blank.call("data_search_mods", base="Iron Ring", source="essence", limit=5)["mods"]
    assert [(m["essence"], m["essenceTier"]) for m in essences] == [
        ("Essence of Horror", 8), ("Deafening Essence of Suffering", 7), ("Shrieking Essence of Suffering", 6),
        ("Screaming Essence of Suffering", 5), ("Wailing Essence of Suffering", 4),
    ]


def test_search_mods_influence_unlocks_mods(blank):
    plain = blank.call("data_search_mods", base="Iron Ring", query="Shaper")["count"]
    shaper = blank.call("data_search_mods", base="Iron Ring", query="Shaper", influences=["Shaper"])
    assert plain == 0 and shaper["count"] > 0
    assert len(shaper["mods"]) == min(shaper["count"], 60)
    assert all("influence_mod" in m["tags"] for m in shaper["mods"])


@pytest.mark.parametrize(("base", "each"), [("Iron Ring", 3), ("Cobalt Jewel", 2)])
def test_search_mods_matches_rare_affix_limit(blank, base, each):
    result = blank.call("data_search_mods", base=base, limit=1)
    assert f"limit is {each} each" in result["note"]


def test_search_mods_unknown_base(blank):
    with pytest.raises(PobError, match="search_bases"):
        blank.call("data_search_mods", base="Wooden Spoon")


def test_search_enchantments(blank):
    result = blank.call("data_search_enchantments", slot="Helmet", query="Arc")
    assert len(result["enchantments"]) == min(result["count"], 40)
    assert result["count"] > 0 and all("arc" in (e["text"] + e["group"]).lower() for e in result["enchantments"])


def test_search_anoints(blank):
    anoint = blank.call("data_search_anoints", query="Constitution")["anoints"][0]
    assert anoint["amuletText"] == "Allocates Constitution" and len(anoint["oils"]) == 3


def test_anoint_text_applies_on_amulet(blank):
    before = blank.call("calc_stats", stats=["Life"])["values"]["Life"]
    blank.call("items_equip", text="Rarity: Rare\nTest Choker\nOnyx Amulet\nAllocates Constitution")
    after = blank.call("calc_stats", stats=["Life"])["values"]["Life"]
    assert after > before


def test_build_sites_listed(blank):
    sites = blank.call("data_build_sites")["sites"]
    assert {"pobb.in", "pob.codes", "Pastebin.com"} <= {s["label"] for s in sites}
    assert all("%" not in (s.get("example") or "") for s in sites)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://pobb.in/abc123XYZ", "https://pobb.in/pob/abc123XYZ"),
        ("pastebin.com/abcd1234", "https://pastebin.com/raw/abcd1234"),
        ("http://pobb.in/abc123XYZ", "https://pobb.in/pob/abc123XYZ"),
        ("pob://pobbin/abc123XYZ", "https://pobb.in/pob/abc123XYZ"),
    ],
)
def test_resolve_build_url(blank, url, expected):
    assert blank.call("data_resolve_build_url", url=url)["downloadUrl"] == expected


def test_resolve_build_url_rejects_unknown_site(blank):
    with pytest.raises(PobError, match="Unsupported build URL"):
        blank.call("data_resolve_build_url", url="https://evil.example/abc")
