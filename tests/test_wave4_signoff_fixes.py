"""Regression tests for Wave 4 sign-off findings: runegrafted masteries in rankers and numeric item set names."""

from __future__ import annotations

import pytest

from pob_mcp.engine import PobError

pytestmark = pytest.mark.engine


def _life_mastery(engine):
    found = engine.call("tree_search", query="Life Mastery", type="Mastery", limit=10)["nodes"]
    assert found
    return sorted(found, key=lambda n: n.get("pointsToAllocate") or 999)[0]["id"]


def test_rank_masteries_skips_runegrafted_mastery(engine):
    engine.call("build_new", className="Witch", level=90)
    node_id = _life_mastery(engine)
    engine.call("tree_allocate", nodes=[node_id])
    engine.call("tree_set_mastery", node=node_id, effect="+30 to maximum Life")
    before = engine.call("calc_rank_masteries", stat="Life", limit=50)["results"]
    assert any(row["node"] == node_id for row in before)
    engine.call("tree_set_tattoo", node=node_id, tattoo="Runegraft of Bellows")
    after = engine.call("calc_rank_masteries", stat="Life", limit=50)["results"]
    assert not any(row["node"] == node_id for row in after)
    with pytest.raises(PobError, match="runegrafted"):
        engine.call("tree_set_mastery", node=node_id, effect="maximum Life")


def test_rank_passives_skips_unallocated_runegrafted_mastery(engine):
    engine.call("build_new", className="Witch", level=90)
    node_id = _life_mastery(engine)
    before = engine.call("calc_rank_passives", stat="Life", includeMasteries=True, maxDistance=30, limit=500)["results"]
    assert any(row["id"] == node_id and row.get("masteryEffect") for row in before)
    engine.call("tree_set_tattoo", node=node_id, tattoo="Runegraft of Bellows")
    rows = engine.call("calc_rank_passives", stat="Life", includeMasteries=True, maxDistance=30, limit=500)["results"]
    assert not any(row["id"] == node_id and row.get("masteryEffect") for row in rows)


def test_minion_item_set_rejects_all_digit_name(engine):
    engine.call("build_new", className="Witch", level=90)
    with pytest.raises(PobError, match="all digits"):
        engine.call("items_minion_set", action="create", name="2")
