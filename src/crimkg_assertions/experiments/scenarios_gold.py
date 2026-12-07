"""Scenario answers on the annotated decisions of the test pools (Section 5.4, H5).

For each scenario the answer is computed three times on the assertions of the gold standard
that belong to the test pools: from the gold statuses, from the graph before resolution
(every assertion counts) and from the graph after resolution (only assertions with the
predicted status `IMPOSED` count). The error of an answer is its distance from the gold
answer; the decrease of the error is the error before minus the error after, with a 95%
percentile interval from the cluster bootstrap over documents. Design weights are applied,
so that the estimates refer to the corpus and not to the oversampled cells.

The gold standard contains the status of each assertion; the auxiliary fields (part of the
decision, review outcome, final penalty) are not annotated. The scenarios are therefore
operationalised on statuses only:

1. Distribution of penalty types for Art. 158(2) CC RF in the scenario cells: penalty
   assertions of the cell; distance - total variation.
2. Outcome of appellate review: the answer comes from the review outcome detected by the
   structural heuristics, not from statuses, and the review outcome is not annotated; the
   scenario is not testable on this gold standard.
3. Share of acquittals among first-instance verdicts: outcome assertions; the gold and the
   after answers count `IMPOSED` outcomes of first-instance decisions, the before answer
   counts every outcome assertion of the graph, as the graph answers before resolution
   (Section 5.3); distance - absolute difference of shares.
4. Final penalty of an appellate decision that modifies a verdict: penalty assertions of
   such decisions; the answer is the share of the penalties mentioned in these decisions that
   are counted as the penalty of the decision. The final-penalty flag is not annotated, so
   all `IMPOSED` penalties count; distance - absolute difference of shares.

The instance level and the review outcome of a decision are those of the structural
heuristics, the same for the gold, before and after answers.

Usage:
    python -m crimkg_assertions.experiments.scenarios_gold --gold-dir annotation/private/gold_v1 \
        --labels-file annotation_labels.csv --predictions data/predictions/gold_v1 \
        --out results/<date>_scenarios_gold_v1.json
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from crimkg_assertions import __version__
from crimkg_assertions.evaluation.bootstrap import _interval, _resamples
from crimkg_assertions.evaluation.gold import load_sample
from crimkg_assertions.experiments.evaluate import N_BOOT, load_predictions
from crimkg_assertions.experiments.scenarios import CATEGORIES, category, total_variation
from crimkg_assertions.io_utils import code_revision, console_utf8, utc_now, write_json
from crimkg_assertions.typology import UNCLEAR

IMPOSED = "IMPOSED"
POOLS = ("test", "heldout")
METHODS = ("context_rules", "encoder")
#: Every assertion counts: the graph before resolution.
ALL = "ALL"

Answer = Callable[[list[dict], list[str]], object]
Distance = Callable[[object, object], float | None]


def _w(row: dict) -> float:
    return float(row.get("design_weight") or 1)


def distribution(rows: list[dict], counted: list[bool]) -> dict | None:
    totals = dict.fromkeys(CATEGORIES, 0.0)
    for r, c in zip(rows, counted, strict=True):
        k = category(r)
        if c and k in totals:
            totals[k] += _w(r)
    s = sum(totals.values())
    return {k: v / s for k, v in totals.items()} if s else None


def share(rows: list[dict], counted: list[bool], hit: Callable[[dict], bool],
          base: Callable[[dict], bool] = lambda r: True) -> float | None:
    num = den = 0.0
    for r, c in zip(rows, counted, strict=True):
        if c and base(r):
            den += _w(r)
            num += _w(r) * hit(r)
    return num / den if den else None


def tv(a, b) -> float | None:
    return None if a is None or b is None else total_variation(a, b)


def absolute(a, b) -> float | None:
    return None if a is None or b is None else abs(a - b)


def is_first(r: dict) -> bool:
    return r.get("h_instance") == "FIRST"


def counted(rows: list[dict], statuses: list[str], first_only: bool) -> list[bool]:
    """Which assertions count: all (before), or those with status IMPOSED (gold, after)."""
    return [s == ALL or (s == IMPOSED and (is_first(r) or not first_only))
            for r, s in zip(rows, statuses, strict=True)]


@dataclass(frozen=True)
class Scenario:
    name: str
    select: Callable[[dict], bool]
    answer: Callable[[list[dict], list[bool]], object]
    distance: Distance
    first_only: bool = False


def _acquittal_share(rows, c):
    return share(rows, c, lambda r: r["value_type"] == "ACQUITTAL",
                 lambda r: r["value_type"] in ("ACQUITTAL", "CONVICTION"))


def _counted_share(rows, c):
    return share([dict(r, _c=x) for r, x in zip(rows, c, strict=True)],
                 [True] * len(rows), lambda r: r["_c"])


SCENARIOS = (
    Scenario("scenario_1_penalties_158_2",
             lambda r: r["kind"] == "PENALTY" and r.get("scenario") == "158-2",
             distribution, tv),
    Scenario("scenario_3_acquittals", lambda r: r["kind"] == "OUTCOME",
             _acquittal_share, absolute, first_only=True),
    Scenario("scenario_4_final_penalty",
             lambda r: r["kind"] == "PENALTY" and r.get("h_instance") == "APPELLATE"
             and r.get("h_review_outcome") == "MODIFIED",
             _counted_share, absolute),
)


def errors(sc: Scenario, rows: list[dict], gold: list[str], after: list[str]):
    g = sc.answer(rows, counted(rows, gold, sc.first_only))
    b = sc.answer(rows, counted(rows, [ALL] * len(rows), sc.first_only))
    a = sc.answer(rows, counted(rows, after, sc.first_only))
    return g, b, a, sc.distance(b, g), sc.distance(a, g)


def evaluate(sc: Scenario, rows: list[dict], gold: list[str], after: list[str],
             n: int = N_BOOT, seed: int = 0) -> dict:
    g, b, a, eb, ea = errors(sc, rows, gold, after)
    decrease = None if eb is None or ea is None else eb - ea
    values = []
    arr = np.asarray(rows, dtype=object)
    ga, aa = np.asarray(gold, dtype=object), np.asarray(after, dtype=object)
    for idx in _resamples([r["doc_id"] for r in rows], n, seed):
        *_, xb, xa = errors(sc, list(arr[idx]), list(ga[idx]), list(aa[idx]))
        if xb is not None and xa is not None:
            values.append(xb - xa)
    ci = _interval(values, decrease, n, 0.95).as_dict()
    return {"gold_answer": g, "before_answer": b, "after_answer": a,
            "error_before": eb, "error_after": ea, "decrease": ci}


def run(rows: list[dict], predictions: dict[str, dict[str, dict]]) -> dict:
    out = {}
    for sc in SCENARIOS:
        sub = [r for r in rows if sc.select(r)]
        gold = [r["final_status"] for r in sub]
        block = {"assertions": len(sub), "documents": len({r["doc_id"] for r in sub}),
                 "gold_imposed": sum(1 for s in gold if s == IMPOSED)}
        for m in METHODS:
            if m in predictions:
                after = [predictions[m].get(r["assertion_id"], {}).get("status", UNCLEAR)
                         for r in sub]
                block[m] = evaluate(sc, sub, gold, after)
        out[sc.name] = block
    out["scenario_2_appellate_review"] = {
        "testable": False,
        "note": "the answer comes from the review outcome detected by the structural "
        "heuristics; the review outcome is not annotated in the gold standard",
    }
    return out


def verdict(report: dict, method: str) -> dict:
    confirmed = [k for k, v in report.items()
                 if isinstance(v, dict) and method in v
                 and (v[method]["decrease"]["ci_low"] or 0) > 0]
    testable = [k for k, v in report.items() if isinstance(v, dict) and method in v]
    return {"scenarios_with_decrease": confirmed, "testable": len(testable),
            "required": 3, "confirmed": len(confirmed) >= 3}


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
    rows = [r for r in rows if r["pool"] in POOLS and r["final_status"] not in ("", UNCLEAR)]
    scenarios = run(rows, load_predictions(args.predictions))
    report = {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        "pools": list(POOLS),
        "assertions": len(rows),
        "note": "design-weighted answers; decrease = error before - error after, paired "
        "cluster bootstrap over documents",
        "scenarios": scenarios,
        "h5": {m: verdict(scenarios, m) for m in METHODS},
        "command": "python -m crimkg_assertions.experiments.scenarios_gold --gold-dir <gold> "
        f"--predictions <private predictions> --out {args.out.as_posix()}",
    }
    write_json(args.out, report)
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
