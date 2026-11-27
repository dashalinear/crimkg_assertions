"""The sampler is tested on a synthetic corpus; no court text is involved."""

import json

import pytest

from crimkg_assertions import corpus_stats
from crimkg_assertions.annotation import sample
from crimkg_assertions.io_utils import read_csv, read_json
from crimkg_assertions.typology import ANNOTATION_FIELDS

VERDICT = (
    "ПРИГОВОР Именем Российской Федерации. Суд в составе судьи, рассмотрев дело {i}, "
    "УСТАНОВИЛ: подсудимый совершил кражу. Прокурор просил назначить лишение свободы "
    "на 3 года. ПРИГОВОРИЛ: признать подсудимого виновным, назначить лишение свободы "
    "на 2 года без ограничения свободы."
)
APPEAL = (
    "АПЕЛЛЯЦИОННОЕ ОПРЕДЕЛЕНИЕ {i}. Судебная коллегия УСТАНОВИЛА: приговором районного суда "
    "осужденному назначен штраф в размере 15 000 рублей. Защитник просит оправдать "
    "осужденного. ОПРЕДЕЛИЛА: приговор оставить без изменения."
)
CONFIG = {
    "version": "test",
    "seed": 7,
    "sample_id_prefix": "T",
    "max_per_document": 1,
    "context_before": 40,
    "context_after": 20,
    "quotas": {
        "PENALTY|FIRST_VERDICT|plain": 3,
        "PENALTY|FIRST_VERDICT|negcue": 2,
        "PENALTY|APPELLATE_RULING|plain": 3,
        "OUTCOME|FIRST_VERDICT": 2,
        "OUTCOME|APPELLATE_RULING": 2,
        "OUTCOME|CASSATION": 1,
    },
}


@pytest.fixture
def corpus(tmp_path):
    path = tmp_path / "corpus.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for i in range(12):
            template = VERDICT if i % 2 else APPEAL
            doc = {
                "doc_id": f"doc{i}",
                "region": "R1" if i < 6 else "R2",
                "court": "C",
                "case_number": f"1-{i}/2020",
                "case_types": ["Статья 158 Часть 2 п. в"],
                "text_sha256": "0" * 64,
                "text": template.format(i=i),
            }
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    return path


def test_sample_files(corpus, tmp_path):
    out = tmp_path / "private" / "s1"
    manifest = sample.run(corpus, CONFIG, out, exclude=set())
    rows = read_csv(out / "annotation.csv")
    key = read_csv(out / "key.csv")
    assert manifest["selected"] == len(rows) == len(key) == 12
    assert manifest["strata"]["OUTCOME|CASSATION"]["frame_size"] == 0
    assert manifest["strata"]["OUTCOME|CASSATION"]["deficit"] == 1

    # The annotator sees no strata or heuristics, and annotation columns are empty.
    assert set(rows[0]) == set(sample.ANNOTATION_COLUMNS)
    assert not {"stratum", "group", "h_part", "h_instance", "doc_id"} & set(rows[0])
    assert all(r[field] == "" for r in rows for field in ANNOTATION_FIELDS)

    ids = [r["sample_id"] for r in rows]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)
    assert [k["sample_id"] for k in key] == ids
    for r in rows:
        page = (out / r["full_text_file"]).read_text(encoding="utf-8")
        assert "<mark id='span'>" in page
        assert r["evidence"].lstrip("'") in page

    negcue = [k for k in key if k["stratum"].endswith("negcue")]
    assert len(negcue) == 2 and all(k["value_type"] == "RESTRICTION_OF_FREEDOM" for k in negcue)
    weights = {k["stratum"]: float(k["design_weight"]) for k in key}
    assert weights["PENALTY|FIRST_VERDICT|negcue"] == pytest.approx(3.0)


def test_sample_is_reproducible_and_respects_exclusions(corpus, tmp_path):
    a = sample.run(corpus, CONFIG, tmp_path / "private" / "a", exclude=set())
    sample.run(corpus, CONFIG, tmp_path / "private" / "b", exclude=set())
    key_a = read_csv(tmp_path / "private" / "a" / "key.csv")
    key_b = read_csv(tmp_path / "private" / "b" / "key.csv")
    assert [k["assertion_id"] for k in key_a] == [k["assertion_id"] for k in key_b]

    taken = {k["assertion_id"] for k in key_a}
    c = sample.run(corpus, CONFIG, tmp_path / "private" / "c", exclude=taken)
    key_c = read_csv(tmp_path / "private" / "c" / "key.csv")
    assert not taken & {k["assertion_id"] for k in key_c}
    assert sum(st["excluded"] for st in c["strata"].values()) == a["selected"] == len(taken)


def test_cli_refuses_non_private_directory(corpus, tmp_path):
    config = tmp_path / "config.json"
    config.write_text(json.dumps(CONFIG), encoding="utf-8")
    with pytest.raises(SystemExit):
        sample.main(["--corpus", str(corpus), "--config", str(config),
                     "--out-dir", str(tmp_path / "public")])
    out = tmp_path / "private" / "cli"
    copy = tmp_path / "manifest_copy.json"
    assert sample.main(["--corpus", str(corpus), "--config", str(config),
                        "--out-dir", str(out), "--manifest-copy", str(copy)]) == 0
    assert read_json(copy)["selected"] == 12
    with pytest.raises(SystemExit):  # second run must not overwrite annotated work
        sample.main(["--corpus", str(corpus), "--config", str(config), "--out-dir", str(out)])


def test_excel_safe():
    assert sample.excel_safe("- 2 года") == "'- 2 года"
    assert sample.excel_safe("=СУММ(A1)") == "'=СУММ(A1)"
    assert sample.excel_safe("лишение свободы") == "лишение свободы"


def test_corpus_stats_on_synthetic_corpus(corpus):
    stats = corpus_stats.compute(corpus)
    assert stats["documents"] == 12
    repro = stats["baseline_reproduction"]
    assert repro["identical"] is False  # the synthetic corpus is not the graph
    assert repro["corpus"]["penalties_by_type"]["RESTRICTION_OF_FREEDOM"] == 6
    assert stats["negation_cue"]["total"] == 6
    groups = stats["heuristic_structure"]["documents_by_group"]
    assert groups == {"APPELLATE_RULING": 6, "FIRST_VERDICT": 6}
    parts = stats["heuristic_structure"]["penalties_by_instance_and_part"]
    assert parts["FIRST"]["OPERATIVE"] == 12 and parts["FIRST"]["DESCRIPTIVE"] == 6
