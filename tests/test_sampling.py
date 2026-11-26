import random

import pytest

from crimkg_assertions.sampling import stratified_sample


def make_records():
    records = []
    for doc in range(20):
        for j in range(5):
            records.append(
                {
                    "id": f"d{doc}-a{j}",
                    "doc": f"d{doc}",
                    "act": "appellate" if doc % 2 else "verdict",
                }
            )
    return records


def run(records, **kw):
    params = dict(
        key=lambda r: r["id"],
        stratum=lambda r: r["act"],
        quotas={"verdict": 10, "appellate": 5},
        seed=20261127,
    )
    params.update(kw)
    return stratified_sample(records, **params)


def test_quotas_and_weights():
    sample, summary = run(make_records())
    assert summary["verdict"].frame_size == 50
    assert summary["verdict"].selected == 10
    assert summary["appellate"].selected == 5
    weights = {r["stratum"]: r["design_weight"] for r in sample}
    assert weights["verdict"] == pytest.approx(5.0)
    assert weights["appellate"] == pytest.approx(10.0)


def test_result_does_not_depend_on_input_order():
    records = make_records()
    first, _ = run(records)
    shuffled = records[:]
    random.Random(1).shuffle(shuffled)
    second, _ = run(shuffled)
    assert sorted(r["id"] for r in first) == sorted(r["id"] for r in second)


def test_seed_changes_sample():
    a, _ = run(make_records(), seed=1)
    b, _ = run(make_records(), seed=2)
    assert {r["id"] for r in a} != {r["id"] for r in b}


def test_excluded_keys_and_duplicates_are_not_selected():
    records = make_records()
    pilot = [r["id"] for r in records if r["act"] == "verdict"][:45]
    sample, summary = run(records + records[:3], exclude=pilot)
    chosen = {r["id"] for r in sample if r["stratum"] == "verdict"}
    assert not chosen & set(pilot)
    assert summary["verdict"].selected == 5
    assert summary["verdict"].deficit == 5
    assert summary["verdict"].duplicates == 3


def test_max_per_document():
    sample, _ = run(make_records(), document=lambda r: r["doc"], max_per_document=1)
    docs = [r["doc"] for r in sample if r["stratum"] == "verdict"]
    assert len(docs) == len(set(docs)) == 10
    with pytest.raises(ValueError):
        run(make_records(), max_per_document=1)


def test_missing_stratum_gives_empty_summary():
    _, summary = run(make_records(), quotas={"cassation": 3})
    assert summary["cassation"].frame_size == 0
    assert summary["cassation"].inclusion_probability is None
