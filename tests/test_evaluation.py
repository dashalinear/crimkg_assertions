"""Metrics, bootstrap, gold handling and the evaluation command on synthetic data."""

import csv
import json

import pytest

from crimkg_assertions.annotation import sample
from crimkg_assertions.evaluation import metrics as mt
from crimkg_assertions.evaluation.bootstrap import cluster_bootstrap, paired_difference
from crimkg_assertions.evaluation.gold import adjudicate, inter_annotator, load_sample
from crimkg_assertions.experiments import evaluate, predict
from crimkg_assertions.io_utils import read_csv, read_json

# -- metrics ----------------------------------------------------------------------------


def test_per_class_and_macro_f1():
    gold = ["IMPOSED", "IMPOSED", "UPHELD", "NEGATED"]
    pred = ["IMPOSED", "UPHELD", "UPHELD", "IMPOSED"]
    table = mt.per_class(gold, pred)
    assert table["IMPOSED"]["precision"] == 0.5 and table["IMPOSED"]["recall"] == 0.5
    assert table["UPHELD"]["precision"] == 0.5 and table["UPHELD"]["recall"] == 1.0
    assert table["NEGATED"]["precision"] is None and table["NEGATED"]["recall"] == 0.0
    assert mt.macro_f1(gold, pred) == pytest.approx((0.5 + 2 / 3 + 0) / 3)


def test_binary_task_maps_every_other_status_to_not_main():
    gold = ["IMPOSED", "UPHELD", "NEGATED", "IMPOSED"]
    pred = ["IMPOSED", "IMPOSED", "NOT_MAIN", "NOT_MAIN"]
    b = mt.binary(gold, pred)
    assert (b["precision"], b["recall"], b["accuracy"]) == (0.5, 0.5, 0.5)


def test_bootstrap_intervals():
    gold = ["IMPOSED"] * 50 + ["UPHELD"] * 50
    good = list(gold)
    bad = ["IMPOSED"] * 100
    clusters = [f"d{i // 2}" for i in range(100)]

    def precision(g, p):
        return mt.binary(g, p)["precision"]

    ci = cluster_bootstrap(gold, bad, clusters, precision, n=300, seed=1)
    assert ci.estimate == 0.5 and ci.low < 0.5 < ci.high
    diff = paired_difference(gold, good, bad, clusters, precision, n=300, seed=1)
    assert diff.estimate == 0.5 and diff.excludes_zero()
    same = paired_difference(gold, bad, bad, clusters, precision, n=100, seed=1)
    assert same.low == same.high == 0.0


# -- gold -------------------------------------------------------------------------------


def test_agreement_and_adjudication():
    first = [{"sample_id": f"G{i}", "status": s} for i, s in
             enumerate(["IMPOSED", "UPHELD", "NEGATED", "IMPOSED"])]
    second = [{"sample_id": "G0", "status": "IMPOSED"}, {"sample_id": "G1", "status": "IMPOSED"}]
    report = inter_annotator(first, second)
    assert report["status"]["n"] == 2 and report["only_first"] == 2
    final, unresolved = adjudicate(first, second)
    assert unresolved == ["G1"] and final["G1"] == "UPHELD"
    final, unresolved = adjudicate(first, second, [{"sample_id": "G1", "final_status": "imposed"}])
    assert unresolved == [] and final["G1"] == "IMPOSED"


# -- end to end -------------------------------------------------------------------------

VERDICT = (
    "ПРИГОВОР Именем Российской Федерации суд в составе судьи, рассмотрев дело {i}, "
    "УСТАНОВИЛ: подсудимый совершил кражу. Прокурор просил назначить лишение свободы "
    "на 3 года. ПРИГОВОРИЛ: признать подсудимого виновным, назначить лишение свободы "
    "на 2 года без ограничения свободы."
)
APPEAL = (
    "АПЕЛЛЯЦИОННОЕ ОПРЕДЕЛЕНИЕ {i}. Судебная коллегия УСТАНОВИЛА: приговором районного суда "
    "осужденному назначен штраф в размере 15 000 рублей. Защитник просит оправдать "
    "осужденного. ОПРЕДЕЛИЛА: приговор оставить без изменения."
)


@pytest.fixture
def corpus(tmp_path):
    path = tmp_path / "corpus.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for i in range(40):
            doc = {
                "doc_id": f"doc{i}", "region": "R9" if i >= 30 else "R1", "court": "Энский суд",
                "case_number": f"1-{i}/2020", "case_types": ["Статья 158 Часть 2 п. в"],
                "text": (VERDICT if i % 2 else APPEAL).format(i=i),
            }
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    return path


def _true_status(row):
    if row["kind"] == "OUTCOME":
        return "IMPOSED" if row["group"] == "FIRST_VERDICT" else "PARTY_POSITION"
    if row["negation_cue"] == "True":
        return "NEGATED"
    if row["group"] == "APPELLATE_RULING":
        return "UPHELD"
    return "IMPOSED" if row["h_part"] == "OPERATIVE" else "PARTY_POSITION"


def test_sample_predict_evaluate(corpus, tmp_path):
    config = {
        "version": "t", "seed": 5, "sample_id_prefix": "G", "max_per_document": 3,
        "context_before": 30, "context_after": 10,
        "split": {"seed": 2, "test_fraction": 0.5, "heldout_regions": ["R9"]},
        "stratum_fields": ["pool", "kind"],
        "quotas": {f"{p}|{k}": 12 for p in ("dev", "test", "heldout")
                   for k in ("PENALTY", "OUTCOME")},
    }
    gold_dir = tmp_path / "private" / "gold"
    sample.run(corpus, config, gold_dir, exclude=set())
    key = read_csv(gold_dir / "key.csv")
    truth = {k["sample_id"]: _true_status(k) for k in key}
    rows = read_csv(gold_dir / "annotation.csv")
    with open(gold_dir / "labelled.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for r in rows:
            writer.writerow({**r, "status": truth[r["sample_id"]]})

    joined, validation = load_sample(gold_dir, "labelled.csv")
    assert validation.ok and validation.labelled == len(joined)

    out_dir = tmp_path / "private" / "pred"
    predictions = predict.run(corpus, key, predict.rule_methods())
    for name, prows in predictions.items():
        from crimkg_assertions.io_utils import write_csv

        write_csv(out_dir / f"{name}.csv", predict.FIELDS, prows)
    out = tmp_path / "evaluation.json"
    assert evaluate.main(["--gold-dir", str(gold_dir), "--labels-file", "labelled.csv",
                          "--predictions", str(out_dir), "--out", str(out)]) == 0
    report = read_json(out)
    test = report["sets"]["test"]
    assert test["n"] > 0
    baseline = test["methods"]["baseline"]["imposed_binary"]
    rules = test["methods"]["context_rules"]["imposed_binary"]
    assert rules["precision"] >= baseline["precision"]
    assert "context_rules" in report["transfer"]
    assert "baseline" in test["difference_vs_operative_rule"]
    assert out.with_suffix(".md").read_text(encoding="utf-8").startswith("# Evaluation")
    # three levels for multi-class methods and the held-out pool split by region (T1, T10)
    grouped = test["methods"]["context_rules"]["coarse"]
    assert set(grouped["per_class"]) <= {"MAIN", "REVIEWED", "EARLIER_DECISION", "REPORTED",
                                         "NOT_A_FACT", "UNCLEAR"}
    assert "coarse" not in test["methods"]["baseline"]
    sets = report["sets"]
    assert sets["heldout:26"]["n"] + sets["heldout:other"]["n"] == sets["heldout"]["n"]


def test_coarse_groups_follow_the_typology():
    assert evaluate.coarse("IMPOSED") == "MAIN"
    assert evaluate.coarse("UPHELD") == evaluate.coarse("MODIFIED_OR_REVERSED") == "REVIEWED"
    assert evaluate.coarse("NEGATED") == "NOT_A_FACT"
    assert evaluate.coarse("NOT_MAIN") == "NOT_MAIN"


def test_scenario_errors_on_gold():
    from crimkg_assertions.experiments.scenarios_gold import SCENARIOS, errors, evaluate

    s3 = next(s for s in SCENARIOS if s.name == "scenario_3_acquittals")
    rows = [
        {"doc_id": "a", "kind": "OUTCOME", "value_type": "CONVICTION", "h_instance": "FIRST",
         "design_weight": "1"},
        {"doc_id": "b", "kind": "OUTCOME", "value_type": "ACQUITTAL", "h_instance": "APPELLATE",
         "design_weight": "1"},
        {"doc_id": "c", "kind": "OUTCOME", "value_type": "CONVICTION", "h_instance": "FIRST",
         "design_weight": "2"},
    ]
    gold = ["IMPOSED", "UPHELD", "IMPOSED"]
    g, b, a, eb, ea = errors(s3, rows, gold, ["IMPOSED", "IMPOSED", "IMPOSED"])
    # gold: no acquittal among first-instance imposed outcomes; before: 1 of 4 by weight
    assert (g, b, a) == (0.0, 0.25, 0.0)
    assert (eb, ea) == (0.25, 0.0)
    result = evaluate(s3, rows, gold, ["IMPOSED", "IMPOSED", "IMPOSED"], n=50)
    assert result["decrease"]["estimate"] == 0.25

    s4 = next(s for s in SCENARIOS if s.name == "scenario_4_final_penalty")
    pen = [{"doc_id": "d", "kind": "PENALTY", "value_type": "FINE", "conditional": "False",
            "design_weight": "1"} for _ in range(4)]
    g, b, a, eb, ea = errors(s4, pen, ["IMPOSED", "UPHELD", "UPHELD", "NEGATED"],
                             ["IMPOSED", "IMPOSED", "UPHELD", "NEGATED"])
    assert (g, b, a) == (0.25, 1.0, 0.5)
    assert (eb, ea) == (0.75, 0.25)
