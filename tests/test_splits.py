from crimkg_assertions.annotation import second, splits

SPLIT = {"seed": 1, "test_fraction": 1 / 3, "heldout_regions": ["R9"]}


def test_pool_is_stable_and_respects_heldout_regions():
    assert splits.pool_of("R9", "g1", SPLIT) == splits.HELDOUT
    pools = [splits.pool_of("R1", f"g{i}", SPLIT) for i in range(3000)]
    assert pools == [splits.pool_of("R1", f"g{i}", SPLIT) for i in range(3000)]
    share = pools.count(splits.TEST) / len(pools)
    assert 0.29 < share < 0.38
    assert splits.pool_of("R1", "g1", None) == "all"


def test_scenario_flag():
    scenario = {"articles": ["158-2"], "regions": ["R1"]}
    assert splits.scenario_flag([("158", "2")], "R1", scenario) == "scenario"
    assert splits.scenario_flag([("158", "2")], "R2", scenario) == "other"
    assert splits.scenario_flag([("158", "3")], "R1", scenario) == "other"
    assert splits.scenario_flag([("158", "2")], "R1", None) == "other"


def test_second_annotator_selection():
    rows = [
        {"sample_id": f"G{i:03d}", "assertion_id": f"a{i}", "pool": pool}
        for i, pool in enumerate(["dev"] * 40 + ["test"] * 20 + ["heldout"] * 20)
    ]
    spec = {"seed": 3, "from_test_and_heldout": 10, "from_dev": 5}
    chosen = second.select(rows, spec)
    assert len(chosen) == 15 and chosen == second.select(rows, spec)
    pools = {r["sample_id"]: r["pool"] for r in rows}
    assert sum(pools[c] == "dev" for c in chosen) == 5
