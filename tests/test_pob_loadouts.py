"""Engine checks for read-only named state and checkpoint identity."""

import pytest

pytestmark = pytest.mark.engine


def test_named_gear_ignores_unrelated_weapon_switch(witch):
    witch.call("items_equip", text="Rarity: Rare\nMain\nVaal Axe\n+20 to Strength", slot="Weapon 1")
    witch.call("items_equip", text="Rarity: Rare\nOther\nCorroded Blade\n+10 to Strength", slot="Weapon 1 Swap")
    witch.call("build_loadout_new", name="Other")
    witch.call("items_weapon_swap", set=2)
    before = witch.call("build_export")["xml"]
    for method in ("build_loadout_read", "build_item_set_read"):
        result = witch.call(method, name="Default")
        assert [item["slot"] for item in result["items"]] == ["Weapon 1"]
        assert [item["slot"] for item in result["sideItems"]] == ["Weapon 1 Swap"]
    assert witch.call("build_export")["xml"] == before
    swapped = witch.call("build_loadout_read", name="Other")
    assert [item["slot"] for item in swapped["items"]] == ["Weapon 1 Swap"]
    assert [item["slot"] for item in swapped["sideItems"]] == ["Weapon 1"]


def test_named_passives_use_the_selected_tree(engine):
    engine.call("build_new", className="Marauder", level=90)
    engine.call("tree_allocate", nodes=["31875"])
    engine.call("tree_set_tattoo", node="31875", tattoo="Tattoo of the Kitava Rebel")
    expected = engine.call("tree_allocated")["overrides"]
    assert engine.call("build_loadout_read", name="Default")["overrides"] == expected
    engine.call("build_loadout_new", name="Blank", blank=True)
    assert not engine.call("build_loadout_read", name="Blank")["overrides"]
    assert engine.call("build_loadout_read", name="Default")["overrides"] == expected
    assert not engine.call("tree_allocated").get("overrides")


@pytest.mark.parametrize("restore", [True, False])
def test_checkpoint_restores_build_name_and_contents(engine, restore):
    engine.call("build_new", className="Witch", level=77, name="Original")
    engine.call("build_snapshot", name="Different label")
    engine.call("build_new", className="Marauder", level=55, name="Replacement")
    info = engine.call("build_restore", name="Different label") if restore else engine.call("build_undo")["info"]
    assert (info["name"], info["level"]) == ("Original", 77)


def test_ascendancy_search_selects_only_the_tattoo_subtype(witch):
    result = witch.call("tree_search_tattoos", kind="ascendancy", includeLegacy=True)
    assert result["tattoos"]
    assert all(row["overrideType"].startswith("AscendancyTattoo") for row in result["tattoos"])
