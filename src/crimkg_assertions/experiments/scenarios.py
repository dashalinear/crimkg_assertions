"""Domain scenarios computed from the graph before and after contextual resolution.

The scenarios are the questions of Chapter 5. "Before" is the answer the graph gives as it
is: every extracted assertion counts. "After" counts only the assertions with the status
predicted by the contextual rules. The answers are compared with the official judicial
statistics of the Judicial Department at the Supreme Court of the Russian Federation by
shares, not by absolute numbers, because the corpus is a set of published decisions, not a
census, and covers other regions than the national forms. The official shares are averaged over
the years 2010-2016 with the year composition of the corpus as weights, so that both sides refer
to the same years.

1. Penalties for Art. 158(2) of the Criminal Code in the scenario regions: distribution of
   penalty types; distance to the national distribution of form No. 10.3.
2. Appellate review of verdicts: shares of appellate decisions that uphold, modify or reverse
   the verdict; official shares of reversed and modified convictions from form No. 6.
3. Share of acquittals among first-instance verdicts; official share from form No. 10.1.
4. Final penalty of an appellate decision that modifies a verdict: number of final
   penalties per decision.

Accuracy of the answers against the gold standard is computed in Run B
(`[[PENDING-GOLD]]`); this module gives the answers themselves.

Usage:
    python -m crimkg_assertions.experiments.scenarios --corpus <corpus.jsonl> \
        --table data/assertion_table_v1.csv --out results/<date>_scenarios_v1.json
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from crimkg_assertions.io_utils import code_revision, console_utf8, read_csv, utc_now, write_json

ROOT = Path(__file__).resolve().parents[3]
OFFICIAL = ROOT / "references" / "official_statistics" / "cdep_2010_2016_v1.csv"
SCENARIO_REGIONS = ("23 Краснодарский край", "24 Красноярский край", "78 город Санкт-Петербург")
IMPOSED = "IMPOSED"

#: Penalty categories shared by the graph and form No. 10.3. Forced labour is not extracted
#: by the baseline and is left out on both sides; restriction of freedom in the form counts
#: the main penalty only.
CATEGORIES = ("imprisonment", "conditional_imprisonment", "correctional_labor",
              "compulsory_labor", "fine", "restriction_of_freedom")


def category(row: dict) -> str:
    kind = row["value_type"]
    if kind == "IMPRISONMENT":
        return "conditional_imprisonment" if row["conditional"] == "True" else "imprisonment"
    return kind.lower()


def shares(counts: Counter, keys=CATEGORIES) -> dict[str, float | None]:
    total = sum(counts[k] for k in keys)
    return {k: (counts[k] / total if total else None) for k in keys}


def total_variation(p: dict, q: dict) -> float | None:
    if any(v is None for v in p.values()) or any(v is None for v in q.values()):
        return None
    return 0.5 * sum(abs(p[k] - q[k]) for k in p)


def year_weights(docs, years) -> dict[int, float]:
    """Share of each official year among the given decisions (other years are left out)."""
    counts = Counter(d["year"] for d in docs if d["year"] in years)
    total = sum(counts.values())
    return {y: counts[y] / total for y in sorted(counts)} if total else {}


def weighted(values: dict[int, float], weights: dict[int, float]) -> float | None:
    return sum(w * values[y] for y, w in weights.items()) if weights else None


def load_official() -> dict:
    out: dict = defaultdict(dict)
    for row in read_csv(OFFICIAL):
        out[(row["indicator"], row["article"])][int(row["year"])] = int(row["value"])
    return out


def scenario_penalties(rows: list[dict], docs: list[dict], official: dict) -> dict:
    cell = [r for r in rows if r["kind"] == "PENALTY" and "158-2" in r["articles"].split(";")
            and r["region"] in SCENARIO_REGIONS]
    variants = {
        "before_all_assertions": cell,
        "after_imposed_final": [r for r in cell
                                if r["context_rules"] == IMPOSED and r["final"] == "True"],
        "after_imposed_final_or_upheld": [
            r for r in cell
            if (r["context_rules"] == IMPOSED and r["final"] == "True")
            or r["context_rules"] == "UPHELD"
        ],
    }
    by_year = {
        year: shares(Counter({k: official[(k, "158-2")][year] for k in CATEGORIES}))
        for year in sorted(official[("imprisonment", "158-2")])
    }
    cell_docs = {r["doc_id"] for r in cell}
    weights = year_weights([d for d in docs if d["doc_id"] in cell_docs], set(by_year))
    reference = {k: weighted({y: s[k] for y, s in by_year.items()}, weights) for k in CATEGORIES}
    out = {"official_form_10_3_shares": reference, "official_shares_by_year": by_year,
           "year_weights": weights}
    for name, subset in variants.items():
        counts = Counter(category(r) for r in subset)
        s = shares(counts)
        out[name] = {
            "assertions": len(subset),
            "documents": len({r["doc_id"] for r in subset}),
            "counts": {k: counts[k] for k in CATEGORIES},
            "shares": s,
            "total_variation_to_official": total_variation(s, reference),
            "by_region": {
                region: dict(Counter(category(r) for r in subset if r["region"] == region))
                for region in SCENARIO_REGIONS
            },
        }
    return out


def scenario_appeal(docs: list[dict], official: dict) -> dict:
    appeal = [d for d in docs if d["instance"] == "APPELLATE" and d["reviewed"] == "VERDICT"]
    counts = Counter(d["review_outcome"] for d in appeal)
    n = len(appeal)
    appeals = official[("appeals_against_convictions", "all")]
    reversed_, modified = (official[(k, "all")] for k in
                           ("convictions_reversed", "convictions_modified"))
    weights = year_weights(appeal, set(appeals))
    ref = {
        "by_year": {y: {"reversed_share": reversed_[y] / n_, "modified_share": modified[y] / n_}
                    for y, n_ in sorted(appeals.items())},
        "year_weights": weights,
        "reversed_share": weighted({y: reversed_[y] / appeals[y] for y in appeals}, weights),
        "modified_share": weighted({y: modified[y] / appeals[y] for y in appeals}, weights),
    }
    return {
        "note": "the graph before resolution stores no review outcome and cannot answer; "
        "unit: appellate decisions on verdicts (graph) vs persons (form No. 6); "
        "official shares of 2013-2016 weighted by the years of the graph decisions",
        "appellate_decisions_on_verdicts": n,
        "counts": dict(counts),
        "shares": {k: v / n for k, v in sorted(counts.items())} if n else {},
        "official_form_6": ref,
    }


def scenario_acquittals(rows: list[dict], docs: list[dict], official: dict) -> dict:
    outcomes = [r for r in rows if r["kind"] == "OUTCOME"]

    def share(subset):
        c = Counter(r["value_type"] for r in subset)
        den = c["ACQUITTAL"] + c["CONVICTION"]
        return {"acquittal": c["ACQUITTAL"], "conviction": c["CONVICTION"],
                "share": c["ACQUITTAL"] / den if den else None}

    first = [r for r in outcomes if r["instance"] == "FIRST"]
    acq, conv, acq_p, conv_p = (official[(k, "all")] for k in (
        "acquitted", "convicted_total", "acquitted_private_prosecution",
        "convicted_private_prosecution"))
    first_docs = {r["doc_id"] for r in first}
    weights = year_weights([d for d in docs if d["doc_id"] in first_docs], set(acq))
    all_cases = {y: acq[y] / (acq[y] + conv[y]) for y in acq}
    public = {y: (acq[y] - acq_p[y]) / (acq[y] - acq_p[y] + conv[y] - conv_p[y]) for y in acq}
    ref = {
        "year_weights": weights,
        "share_all_cases": weighted(all_cases, weights),
        "share_without_private_prosecution": weighted(public, weights),
        "by_year": {y: {"all_cases": all_cases[y], "without_private_prosecution": public[y]}
                    for y in sorted(acq)},
    }
    first_verdicts = sum(1 for d in docs if d["instance"] == "FIRST" and d["type"] == "VERDICT")
    return {
        "note": "share = acquittals / (acquittals + convictions); official denominator: "
        "persons convicted + persons acquitted (form No. 10.1); private prosecution is tried by "
        "justices of the peace, whose verdicts are not in the corpus",
        "before_all_documents": share(outcomes),
        "before_first_instance_documents": share(first),
        "after_first_instance_imposed": share([r for r in first if r["context_rules"] == IMPOSED]),
        "first_instance_verdicts_in_corpus": first_verdicts,
        "official_form_10_1": ref,
    }


def scenario_final_penalty(rows: list[dict]) -> dict:
    modified = [
        r for r in rows
        if r["instance"] == "APPELLATE" and r["review_outcome"] == "MODIFIED"
        and r["kind"] == "PENALTY"
    ]
    per_doc_before: Counter = Counter(r["doc_id"] for r in modified)
    per_doc_after: Counter = Counter(
        r["doc_id"] for r in modified if r["context_rules"] == IMPOSED and r["final"] == "True"
    )
    docs = set(per_doc_before)

    def histogram(counter):
        h = Counter(min(counter.get(d, 0), 3) for d in docs)
        return {("3+" if k == 3 else str(k)): h[k] for k in sorted(h)}

    return {
        "appellate_decisions_that_modify_with_penalty_assertions": len(docs),
        "penalties_per_decision_before": histogram(per_doc_before),
        "final_penalties_per_decision_after": histogram(per_doc_after),
        "share_with_exactly_one_after": (
            sum(1 for d in docs if per_doc_after.get(d, 0) == 1) / len(docs) if docs else None
        ),
        "share_with_exactly_one_before": (
            sum(1 for d in docs if per_doc_before.get(d, 0) == 1) / len(docs) if docs else None
        ),
    }


def with_predictions(rows: list[dict], predictions: list[dict]) -> list[dict]:
    """Rows with the statuses and final flags of another method in place of the rules'."""
    by_id = {p["assertion_id"]: p for p in predictions}
    missing = [r["assertion_id"] for r in rows if r["assertion_id"] not in by_id]
    if missing:
        raise ValueError(f"{len(missing)} assertions have no prediction")
    return [{**r, "context_rules": by_id[r["assertion_id"]]["encoder"],
             "final": by_id[r["assertion_id"]]["encoder_final"]} for r in rows]


def document_table(corpus: Path) -> list[dict]:
    from crimkg_assertions import structure as st
    from crimkg_assertions.corpus import iter_documents

    out = []
    for doc in iter_documents(corpus):
        s = st.analyze(doc.text, doc.court)
        out.append({"doc_id": doc.doc_id, "instance": s.instance, "type": s.decision_type,
                    "review_outcome": s.review_outcome, "reviewed": s.reviewed_decision,
                    "year": doc.year})
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--table", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--predictions", type=Path,
                        help="private encoder predictions (encoder_corpus); replace the statuses "
                        "of the contextual rules, as a robustness check")
    args = parser.parse_args(argv)
    rows = read_csv(args.table)
    method_after = "context_rules (no gold standard used)"
    if args.predictions is not None:
        rows = with_predictions(rows, read_csv(args.predictions))
        method_after = f"encoder statuses from {args.predictions.name} (no gold standard used)"
    docs = document_table(args.corpus)
    official = load_official()
    report = {
        "created_at": utc_now(),
        "code_revision": code_revision(),
        "method_after": method_after,
        "official_source": OFFICIAL.relative_to(ROOT).as_posix(),
        "scenario_1_penalties_158_2": scenario_penalties(rows, docs, official),
        "scenario_2_appellate_review": scenario_appeal(docs, official),
        "scenario_3_acquittals": scenario_acquittals(rows, docs, official),
        "scenario_4_final_penalty": scenario_final_penalty(rows),
        "command": "python -m crimkg_assertions.experiments.scenarios --corpus <corpus.jsonl> "
        f"--table <private table> --out {args.out.as_posix()}",
    }
    write_json(args.out, report)
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
