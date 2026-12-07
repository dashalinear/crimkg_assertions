"""Paired comparison of the multi-class methods for the selection rule of Section 4.9.

The evaluation (`evaluate`) compares every method with the baseline and the operative-part
rule. The selection rule also needs the difference between the multi-class methods
themselves: is the F1 of `IMPOSED` of the classifier significantly different from that of
the contextual rules? This module computes the paired cluster bootstrap of that difference
on the test pool of the main regions and on the review decisions of both test pools.
For the ablation study (Section 4.4) it also computes, on the test pool, the difference of
every ablated variant of the contextual rules from the full rules and of the classifier
without the structural prefix from the full classifier.

Usage:
    python -m crimkg_assertions.experiments.selection --gold-dir annotation/private/gold_v1 \
        --labels-file annotation_labels.csv --predictions data/predictions/gold_v1 \
        --out results/<date>_method_selection_v1.json
"""

from __future__ import annotations

import argparse
from pathlib import Path

from crimkg_assertions import __version__
from crimkg_assertions.evaluation import metrics as mt
from crimkg_assertions.evaluation.bootstrap import paired_difference
from crimkg_assertions.evaluation.gold import load_sample
from crimkg_assertions.experiments.evaluate import (
    N_BOOT,
    imposed_f1,
    imposed_precision,
    imposed_recall,
    load_predictions,
    subsets,
)
from crimkg_assertions.io_utils import code_revision, console_utf8, utc_now, write_json
from crimkg_assertions.typology import UNCLEAR

REFERENCE = "context_rules"
CANDIDATES = ("encoder", "encoder[no_structure_prefix]", "llm")
SETS = ("test", "test+heldout:review")
METRICS = (imposed_precision, imposed_recall, imposed_f1, mt.macro_f1)


def compare(rows: list[dict], predictions: dict[str, dict[str, dict]],
            reference: str = REFERENCE, candidates=CANDIDATES) -> dict:
    gold = [r["final_status"] for r in rows]
    clusters = [r["doc_id"] for r in rows]

    def pred(name):
        return [predictions[name].get(r["assertion_id"], {}).get("status", UNCLEAR) for r in rows]

    ref = pred(reference)
    return {
        name: {
            metric.__name__: paired_difference(
                gold, pred(name), ref, clusters, metric, N_BOOT).as_dict()
            for metric in METRICS
        }
        for name in candidates if name in predictions
    }


def ablations(rows: list[dict], predictions: dict[str, dict[str, dict]]) -> dict:
    rules = [n for n in predictions if n.startswith(REFERENCE + "[")]
    return {
        "difference_vs_context_rules": compare(rows, predictions, REFERENCE, rules),
        "difference_vs_encoder": compare(rows, predictions, "encoder",
                                         ["encoder[no_structure_prefix]"]),
    }


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gold-dir", required=True, type=Path)
    parser.add_argument("--labels-file", default="annotation.csv")
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    rows, _ = load_sample(args.gold_dir, args.labels_file)
    for r in rows:
        r["final_status"] = r["gold_status"]
    usable = [r for r in rows if r["final_status"] not in ("", UNCLEAR)]
    sets = subsets(usable)
    predictions = load_predictions(args.predictions)
    report = {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        "note": f"paired cluster bootstrap, candidate minus {REFERENCE}",
        "sets": {name: {"n": len(sets[name]), "difference_vs_" + REFERENCE:
                        compare(sets[name], predictions)} for name in SETS},
        "ablation_test": ablations(sets["test"], predictions),
        "command": "python -m crimkg_assertions.experiments.selection --gold-dir <gold> "
        f"--predictions <private predictions> --out {args.out.as_posix()}",
    }
    write_json(args.out, report)
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
