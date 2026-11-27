"""Evaluation of all methods against the gold standard (one command).

Reads the annotated gold sample, the optional second annotation and adjudication file, and
the predictions of every method, and writes one JSON file with all metrics and one Markdown
file with the tables used in Chapter 4. Only counts and metrics are written.

Evaluation sets (pools are fixed before annotation, `annotation/splits.py`):
* `test` - test split of the main regions: the main results (RQ1, H1, H2);
* `heldout` - held-out regions: transferability (RQ2, H3);
* `heldout:<region>` and `heldout:other` - the largest held-out region and the others,
  because the largest one makes up most of the held-out pool (decision T10);
* `test+heldout` by instance level: first-instance and review decisions separately;
* `dev` - development split, reported for completeness and never used for claims.

Multi-class methods are evaluated on three levels (decision T1): the ten statuses, the five
coarse groups of `typology.COARSE`, and the binary task.

Statistics: per-status precision, recall, F1; macro-F1; the binary task (IMPOSED or not);
95% percentile intervals of a paired cluster bootstrap over documents (2000 resamples);
paired differences against the baseline (H1) and against the operative-part rule (H2);
the difference of macro-F1 between the test split and the held-out regions (H3); design-
weighted precision of IMPOSED, which estimates the share of correct main assertions in the
graph.

Usage:
    python -m crimkg_assertions.experiments.evaluate --gold-dir annotation/private/gold_v1 \
        --predictions data/predictions/gold_v1 --out results/<date>_evaluation_v1.json \
        [--second annotation/private/gold_v1_second/annotation.csv] \
        [--adjudication annotation/private/gold_v1_adjudication.csv]
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from crimkg_assertions import __version__
from crimkg_assertions.evaluation import metrics as mt
from crimkg_assertions.evaluation.bootstrap import (
    _interval,
    cluster_bootstrap,
    paired_difference,
)
from crimkg_assertions.evaluation.gold import adjudicate, inter_annotator, load_labels, load_sample
from crimkg_assertions.io_utils import (
    atomic_write_text,
    console_utf8,
    read_csv,
    utc_now,
    write_json,
)
from crimkg_assertions.typology import COARSE, MAIN, UNCLEAR, to_binary

BASELINE, OPERATIVE = "baseline", "operative_rule"
BINARY_METHODS = {BASELINE, OPERATIVE}
REVIEW_INSTANCES = {"APPELLATE", "CASSATION", "SUPERVISORY"}
N_BOOT = 2000
#: The largest held-out region, reported separately (decision T10); matched by region code.
HELDOUT_MAIN_REGION = "26"


def coarse(status: str) -> str:
    """Coarse group of a status; labels outside the typology are kept as they are."""
    return COARSE.get(status, status)


def imposed_precision(g, p):
    return mt.binary(g, p)["precision"]


def imposed_recall(g, p):
    return mt.binary(g, p)["recall"]


def imposed_f1(g, p):
    return mt.binary(g, p)["f1"]


def load_predictions(folder: Path) -> dict[str, dict[str, dict]]:
    return {
        path.stem: {r["assertion_id"]: r for r in read_csv(path)}
        for path in sorted(folder.glob("*.csv"))
    }


def instance_of(row: dict) -> str:
    """Instance level from the annotation, from the heuristic if not annotated."""
    value = row.get("gold_instance") or ""
    if value in ("", UNCLEAR):
        value = row.get("h_instance") or ""
    return "review" if value in REVIEW_INSTANCES else "first"


def subsets(rows: list[dict]) -> dict[str, list[dict]]:
    test = [r for r in rows if r["pool"] == "test"]
    heldout = [r for r in rows if r["pool"] == "heldout"]
    both = test + heldout

    def in_main_region(r: dict) -> bool:
        return (r.get("region") or "").split(" ", 1)[0] == HELDOUT_MAIN_REGION

    return {
        "test": test,
        "heldout": heldout,
        f"heldout:{HELDOUT_MAIN_REGION}": [r for r in heldout if in_main_region(r)],
        "heldout:other": [r for r in heldout if not in_main_region(r)],
        "test+heldout:first": [r for r in both if instance_of(r) == "first"],
        "test+heldout:review": [r for r in both if instance_of(r) == "review"],
        "dev": [r for r in rows if r["pool"] == "dev"],
    }


def weighted_precision(rows: list[dict], pred: list[str]) -> float | None:
    num = den = 0.0
    for r, p in zip(rows, pred, strict=True):
        if p == MAIN.value:
            w = float(r.get("design_weight") or 1)
            den += w
            num += w * (r["final_status"] == MAIN.value)
    return None if den == 0 else num / den


def unpaired_difference(g1, p1, c1, g2, p2, c2, metric, n=N_BOOT, seed=0):
    """Interval of metric(set 1) - metric(set 2) for two independent sets of documents."""
    def draws(clusters):
        groups: dict[str, list[int]] = {}
        for i, c in enumerate(clusters):
            groups.setdefault(c, []).append(i)
        return [np.asarray(v) for _, v in sorted(groups.items())]

    rng = np.random.default_rng(seed)
    a_groups, b_groups = draws(c1), draws(c2)
    g1, p1, g2, p2 = (np.asarray(x, dtype=object) for x in (g1, p1, g2, p2))
    values = []
    for _ in range(n):
        ia = np.concatenate([a_groups[i] for i in rng.integers(0, len(a_groups), len(a_groups))])
        ib = np.concatenate([b_groups[i] for i in rng.integers(0, len(b_groups), len(b_groups))])
        ma, mb = metric(list(g1[ia]), list(p1[ia])), metric(list(g2[ib]), list(p2[ib]))
        if ma is not None and mb is not None:
            values.append(ma - mb)
    full_a, full_b = metric(list(g1), list(p1)), metric(list(g2), list(p2))
    estimate = None if full_a is None or full_b is None else full_a - full_b
    return _interval(values, estimate, n, 0.95)


def evaluate_set(rows: list[dict], predictions: dict[str, dict[str, dict]]) -> dict:
    gold = [r["final_status"] for r in rows]
    clusters = [r["doc_id"] for r in rows]
    result: dict = {"n": len(rows), "documents": len(set(clusters)),
                    "gold_distribution": dict(Counter(gold)), "methods": {}}
    preds = {
        name: [by_id.get(r["assertion_id"], {}).get("status", UNCLEAR) for r in rows]
        for name, by_id in predictions.items()
    }
    for name, pred in preds.items():
        entry = mt.summary(gold, pred) if name not in BINARY_METHODS else {
            "n": len(gold), "imposed_binary": mt.binary(gold, pred),
            "confusion": mt.confusion([to_binary(g) for g in gold], pred),
        }
        if rows:
            entry["ci"] = {
                "imposed_precision": cluster_bootstrap(
                    gold, pred, clusters, imposed_precision, N_BOOT).as_dict(),
                "imposed_recall": cluster_bootstrap(
                    gold, pred, clusters, imposed_recall, N_BOOT).as_dict(),
                "imposed_f1": cluster_bootstrap(gold, pred, clusters, imposed_f1, N_BOOT).as_dict(),
            }
            if name not in BINARY_METHODS:
                entry["ci"]["macro_f1"] = cluster_bootstrap(
                    gold, pred, clusters, mt.macro_f1, N_BOOT).as_dict()
                cg, cp = [coarse(g) for g in gold], [coarse(p) for p in pred]
                entry["coarse"] = {
                    "macro_f1": mt.macro_f1(cg, cp),
                    "per_class": mt.per_class(cg, cp),
                    "ci_macro_f1": cluster_bootstrap(
                        cg, cp, clusters, mt.macro_f1, N_BOOT).as_dict(),
                }
            entry["weighted_imposed_precision"] = weighted_precision(rows, pred)
        result["methods"][name] = entry
    for reference in (BASELINE, OPERATIVE):
        if reference not in preds or not rows:
            continue
        diffs = {}
        for name, pred in preds.items():
            if name == reference:
                continue
            diffs[name] = {
                metric.__name__: paired_difference(
                    gold, pred, preds[reference], clusters, metric, N_BOOT).as_dict()
                for metric in (imposed_precision, imposed_recall, imposed_f1)
            }
        result[f"difference_vs_{reference}"] = diffs
    return result


def error_analysis(rows: list[dict], predictions: dict[str, dict[str, dict]]) -> dict:
    """Aggregated errors on the test split: confusions, rules and parts of the decision."""
    out = {}
    for name, by_id in predictions.items():
        if name in BINARY_METHODS or name.startswith("context_rules["):
            continue
        pairs: Counter = Counter()
        by_rule: Counter = Counter()
        by_part: Counter = Counter()
        for r in rows:
            p = by_id.get(r["assertion_id"], {})
            if p.get("status") != r["final_status"]:
                pairs[f"{r['final_status']} -> {p.get('status', UNCLEAR)}"] += 1
                by_rule[p.get("rule", "")] += 1
                by_part[r.get("gold_part") or r.get("h_part") or ""] += 1
        out[name] = {"errors": sum(pairs.values()), "confusions": dict(pairs.most_common(15)),
                     "by_rule": dict(by_rule.most_common(15)), "by_part": dict(by_part)}
    return out


def transfer(sets: dict[str, list[dict]], predictions: dict[str, dict[str, dict]]) -> dict:
    test, held = sets["test"], sets["heldout"]
    out = {}
    if not test or not held:
        return out
    for name, by_id in predictions.items():
        metric = imposed_f1 if name in BINARY_METHODS else mt.macro_f1
        p1 = [by_id.get(r["assertion_id"], {}).get("status", UNCLEAR) for r in test]
        p2 = [by_id.get(r["assertion_id"], {}).get("status", UNCLEAR) for r in held]
        out[name] = {
            "metric": metric.__name__,
            "test_minus_heldout": unpaired_difference(
                [r["final_status"] for r in test], p1, [r["doc_id"] for r in test],
                [r["final_status"] for r in held], p2, [r["doc_id"] for r in held], metric,
            ).as_dict(),
        }
    return out


def markdown(report: dict) -> str:
    def f(x):
        return "" if x is None else f"{x:.3f}"

    lines = [f"# Evaluation {report['created_at'][:10]}", ""]
    for set_name, block in report["sets"].items():
        lines += [f"## {set_name} (n = {block['n']}, documents = {block['documents']})", "",
                  "| Method | IMPOSED P [95% CI] | IMPOSED R [95% CI] | IMPOSED F1 "
                  "| macro-F1 [95% CI] | macro-F1, 5 groups [95% CI] |",
                  "|---|---|---|---|---|---|"]
        for name, m in block["methods"].items():
            b, ci = m["imposed_binary"], m.get("ci", {})

            def cell(value, key, ci=ci):
                c = ci.get(key, {})
                if not c:
                    return f(value)
                return f"{f(value)} [{f(c.get('ci_low'))}, {f(c.get('ci_high'))}]"

            macro = cell(m.get("macro_f1"), "macro_f1") if "macro_f1" in m else "binary"
            group = m.get("coarse")
            grouped = (f"{f(group['macro_f1'])} [{f(group['ci_macro_f1'].get('ci_low'))}, "
                       f"{f(group['ci_macro_f1'].get('ci_high'))}]" if group else "binary")
            lines.append(f"| {name} | {cell(b['precision'], 'imposed_precision')} | "
                         f"{cell(b['recall'], 'imposed_recall')} | {f(b['f1'])} | {macro} "
                         f"| {grouped} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gold-dir", required=True, type=Path)
    parser.add_argument("--labels-file", default="annotation.csv")
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--second", type=Path)
    parser.add_argument("--adjudication", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    rows, validation = load_sample(args.gold_dir, args.labels_file)
    report: dict = {"created_at": utc_now(), "code_version": __version__,
                    "validation": validation.as_dict()}
    final = {r["sample_id"]: r["gold_status"] for r in rows}
    if args.second:
        first = load_labels(args.gold_dir / args.labels_file)
        second = load_labels(args.second)
        report["agreement"] = inter_annotator(first, second)
        decisions = read_csv(args.adjudication) if args.adjudication else None
        final, unresolved = adjudicate(first, second, decisions)
        report["adjudication"] = {"unresolved": len(unresolved)}
    for r in rows:
        r["final_status"] = final.get(r["sample_id"], "")
    usable = [r for r in rows if r["final_status"] not in ("", UNCLEAR)]
    report["excluded"] = {"unlabelled": sum(1 for r in rows if not r["final_status"]),
                          "unclear": sum(1 for r in rows if r["final_status"] == UNCLEAR)}
    predictions = load_predictions(args.predictions)
    sets = subsets(usable)
    report["sets"] = {name: evaluate_set(s, predictions) for name, s in sets.items()}
    report["transfer"] = transfer(sets, predictions)
    report["errors_test"] = error_analysis(sets["test"], predictions)
    write_json(args.out, report)
    atomic_write_text(args.out.with_suffix(".md"), markdown(report))
    print(f"evaluated {len(usable)} assertions, {len(predictions)} methods -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
