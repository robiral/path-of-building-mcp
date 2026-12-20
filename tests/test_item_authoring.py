"""Item authoring: unique options (seeds, conquerors, Foulborn, Vestigial, anoints, sockets, corrupted implicits),
Eldritch implicits and beastcrafts on rares, in-place item edits, jewel sockets and the new MCP tool wiring."""

from __future__ import annotations

import asyncio

import pytest

from pob_mcp import server, toolset_items_extra
from pob_mcp.engine import PobError

BOOTS = "Rarity: Rare\nX\nTitan Greaves\n+50 to maximum Life"
JEWEL = "Rarity: Rare\nJ\nCobalt Jewel\n10% increased Spell Damage"


def fresh(engine):
    engine.call("build_new", className="Witch", ascendancy="Elementalist", level=90)


@pytest.mark.engine
def test_timeless_seed_and_conqueror(engine):
    fresh(engine)
    hubris = engine.call("items_equip_unique", name="Elegant Hubris", conqueror="Cadiro", seed=4000, slot="auto-socket")
    assert hubris["applied"] == {"seed": 4000} and hubris["autoSocket"]["pointsSpent"] > 0
    assert hubris["equipped"]["explicits"][0] == "Commissioned 4000 coins to commemorate Cadiro"
    with pytest.raises(PobError, match="2000 to 160000 in steps of 20"):
        engine.call("items_equip_unique", name="Elegant Hubris", seed=4001)
    with pytest.raises(PobError, match="not a timeless jewel"):
        engine.call("items_equip_unique", name="Kaom's Heart", seed=100)


@pytest.mark.engine
def test_unique_mutations_and_implicits(engine):
    fresh(engine)
    xoph = engine.call("items_equip_unique", name="Xoph's Heart", foulborn=True)
    assert xoph["equipped"]["name"].startswith("Foulborn Xoph's Heart") and len(xoph["applied"]["foulborn"]) >= 1
    with pytest.raises(PobError, match="no Foulborn mutation left"):
        engine.call("items_equip_unique", name="Kaom's Heart", foulborn=True)
    scorn = engine.call("items_equip_unique", name="Doedre's Scorn", vestigial=True)
    assert "Chaos Damage for each Curse" in scorn["applied"]["vestigial"]
    with pytest.raises(PobError, match="can be Vestigial"):
        engine.call("items_equip_unique", name="Xoph's Heart", vestigial=True)
    anointed = engine.call("items_equip_unique", name="Xoph's Heart", anoint="Whispers of Doom")
    assert anointed["equipped"]["enchants"][0].startswith("Allocates Whispers of Doom")
    kaom = engine.call("items_equip_unique", name="Kaom's Heart", corruptedImplicits=["maximum Life"])
    assert kaom["equipped"]["corrupted"] and kaom["applied"]["corruptedImplicits"]
    with pytest.raises(PobError, match="cannot be anointed"):
        engine.call("items_equip_unique", name="Kaom's Heart", anoint="Whispers of Doom")


@pytest.mark.engine
def test_modify_item_in_place(engine):
    fresh(engine)
    engine.call("items_equip", text=BOOTS, slot="Boots")
    item_id = engine.call("items_get", slot="Boots")["id"]
    changed = engine.call("items_modify", slot="Boots", eldritch=["exarch: movement speed", "eater 5: life"], sockets="R-R-G B",
                          quality=28)
    modified = changed["modified"]
    assert modified["id"] == item_id and modified["sockets"] == "R-R-G B" and modified["quality"] == 28
    assert set(modified["influences"]) == {"Searing Exarch", "Eater of Worlds"}
    assert [entry["grade"] for entry in changed["applied"]["eldritch"]] == [6, 5]
    corrupted = engine.call("items_modify", slot="Boots", corruptedImplicits=["maximum Life"])
    assert corrupted["modified"]["corrupted"] and len(corrupted["modified"]["implicits"]) == 1
    with pytest.raises(PobError, match="is corrupted; only remove_lines can change it"):
        engine.call("items_modify", slot="Boots", quality=20)
    removed = engine.call("items_modify", slot="Boots", removeLines=["maximum Life"])
    assert removed["removed"] and engine.call("items_get", slot="Boots")["id"] == item_id
    with pytest.raises(PobError, match="Nothing equipped"):
        engine.call("items_modify", slot="Helmet", quality=20)


@pytest.mark.engine
def test_eldritch_rules(engine):
    fresh(engine)
    engine.call("items_equip", text="Rarity: Rare\nX\nTwo-Stone Ring\n+10 to maximum Life", slot="Ring 1")
    with pytest.raises(PobError, match="only roll on non-unique helmets"):
        engine.call("items_modify", slot="Ring 1", eldritch=["exarch: life"])
    engine.call("items_equip", text="Rarity: Rare\nX\nTitan Greaves\nShaper Item\n+50 to maximum Life", slot="Boots")
    with pytest.raises(PobError, match="influence"):
        engine.call("items_modify", slot="Boots", eldritch=["exarch: movement speed"])
    with pytest.raises(PobError, match="socket"):
        engine.call("items_modify", slot="Boots", sockets="R-R-R-R-R-R-R")


@pytest.mark.engine
def test_craft_rare_beastcraft_eldritch_and_sockets(engine):
    fresh(engine)
    crafted = engine.call("items_craft_rare", base="Vaal Regalia", mods=["maximum Life", "beastcraft: Aspect of the Cat"],
                          eldritch=["eater: life"], sockets="B-B-B-B-B-B", equip=True)
    beast = [pick for pick in crafted["picks"] if pick["source"] == "beastcraft"]
    assert beast and beast[0]["mod"] == "Grants Level 30 Aspect of the Cat" and beast[0]["group"] == "GrantsCatAspect"
    assert "{crafted}Grants Level 30 Aspect of the Cat" in crafted["text"]
    assert crafted["applied"]["eldritch"][0]["kind"] == "eater" and crafted["slot"] == "Body Armour"
    assert engine.call("items_get", slot="Body Armour")["sockets"] == "B-B-B-B-B-B"
    jewel = engine.call("items_craft_rare", base="Cobalt Jewel", mods=["Spell Damage"], slot="auto-socket")
    assert jewel["slot"].startswith("Jewel ") and jewel["autoSocket"]["pointsSpent"] > 0


@pytest.mark.engine
def test_jewel_sockets_and_auto_socket(engine):
    fresh(engine)
    large = engine.call("items_jewel_sockets", size="large")["sockets"]
    assert large and all(entry["size"] == "large" and not entry["allocated"] for entry in large)
    costs = [entry["pointsToAllocate"] for entry in large]
    assert costs == sorted(costs)
    placed = engine.call("items_equip", text=JEWEL, slot="auto-socket")
    socket = placed["autoSocket"]["socketNode"]
    assert placed["slot"] == f"Jewel {socket}"
    owned = engine.call("items_jewel_sockets", includeUnallocated=False)["sockets"]
    assert [entry["socketNode"] for entry in owned] == [socket] and owned[0]["allocated"]
    second = engine.call("items_equip", text=JEWEL, slot="auto-socket")
    assert second["autoSocket"]["socketNode"] != socket
    with pytest.raises(PobError, match="size"):
        engine.call("items_jewel_sockets", size="huge")
    with pytest.raises(PobError, match="No free jewel socket fits X, Titan Greaves"):
        engine.call("items_equip", text=BOOTS, slot="auto-socket")


def test_party_source_falls_back_to_raw_text():
    assert asyncio.run(toolset_items_extra._party_source("Haste\n20")) == {"text": "Haste\n20"}
    xml = '<?xml version="1.0"?>\n<PathOfBuilding><Build/></PathOfBuilding>'
    assert asyncio.run(toolset_items_extra._party_source(xml)) == {"xml": xml}


def test_new_tools_are_registered():
    names = {tool.name for tool in asyncio.run(server.server.list_tools())}
    assert {"minion_item_set", "weapon_swap", "search_viscera", "equip_viscera", "modify_item", "jewel_sockets",
            "party_buffs", "search_tattoos", "set_tattoo"} <= names
    assert toolset_items_extra in server.TOOLSETS
