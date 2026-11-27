"""Aggregate statistics of the corpus and of baseline assertions.

Produces counts only, no text:

* totals by assertion type, to check that the baseline reproduces the graph;
* documents by region, court level, type of decision, instance level and review outcome;
* assertions by type of decision, instance level and part of the decision;
* indicators that motivate the typology: penalties directly preceded by «без», imprisonment
  terms given in months that the baseline reads as years, and imprisonment mentions of the
  form «на срок N» that the baseline does not extract;
* the cells of the domain scenarios: documents and assertions for Art. 158(2) and 228(2) of
  the Criminal Code by region.

Type of decision, instance level, part and review outcome are heuristics of
`crimkg_assertions.structure`, not manual annotation.

Usage:
    python -m crimkg_assertions.corpus_stats --corpus <corpus.jsonl> \
        --out results/<date>_corpus_stats_v<version>.json
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

from crimkg_assertions import __version__, structure
from crimkg_assertions.assertions import OUTCOME, PENALTY, extract_assertions, negation_cue
from crimkg_assertions.baseline.pipeline import SOURCE_SHA256
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.io_utils import code_revision, console_utf8, utc_now, write_json

# Counts in the CrimKG-RU snapshot of 2026-11-03 (graph statistics of the same snapshot).
GRAPH_REFERENCE = {
    "penalty_assertions": 56198,
    "documents_with_penalty": 19159,
    "outcome_assertions": 11615,
    "penalties_by_type": {
        "RESTRICTION_OF_FREEDOM": 29981,
        "IMPRISONMENT": 12225,
        "CORRECTIONAL_LABOR": 6663,
        "FINE": 4543,
        "COMPULSORY_LABOR": 2786,
    },
    "outcomes_by_type": {
        "CONVICTION": 7597,
        "ACQUITTAL": 2532,
        "TERMINATION": 1467,
        "RETURN_TO_PROSECUTOR": 19,
    },
}

SCENARIO_ARTICLES = (("158", "2"), ("228", "2"))

_TERM_WITH_SROK = re.compile(r"лишени[ея]\s+свободы\s+на\s+срок\s+\d", re.IGNORECASE)
_MONTHS_AFTER = re.compile(r"^\s*месяц", re.IGNORECASE)
_NUMBER_ONLY = re.compile(r"\d+\s*$")


def _nested(counter: Counter) -> dict:
    out: dict = {}
    for (a, b), v in sorted(counter.items()):
        out.setdefault(a, {})[b] = v
    return out


def _quantiles(values: list[int]) -> dict:
    if not values:
        return {}
    ordered = sorted(values)
    n = len(ordered)

    def q(p: float) -> int:
        return ordered[min(n - 1, int(p * n))]

    return {"min": ordered[0], "p25": q(0.25), "median": q(0.5), "p75": q(0.75),
            "p90": q(0.9), "p99": q(0.99), "max": ordered[-1]}


def months_read_as_years(text: str, char_end: int, span: str) -> bool:
    """True if an imprisonment span ends with a bare number that is followed by «месяц».

    The baseline pattern then stores the number of months as years.
    """
    if not _NUMBER_ONLY.search(span):
        return False
    return bool(_MONTHS_AFTER.match(text[char_end : char_end + 12]))


def compute(corpus: Path) -> dict:
    docs = 0
    lengths: list[int] = []
    docs_by: dict[str, Counter] = {
        k: Counter()
        for k in ("region", "court_level", "group", "instance", "review_outcome",
                  "reviewed_decision", "markers")
    }
    docs_by_type_instance: Counter = Counter()
    docs_by_region_instance: Counter = Counter()
    courts: set[str] = set()
    review_by_group: Counter = Counter()
    by_kind_type: Counter = Counter()
    by_kind_group: Counter = Counter()
    by_instance_part = {PENALTY: Counter(), OUTCOME: Counter()}
    by_group_part = {PENALTY: Counter(), OUTCOME: Counter()}
    outcome_type_group: Counter = Counter()
    outcome_type_part_first_verdict: Counter = Counter()
    penalty_type_group: Counter = Counter()
    cue_by_instance_part: Counter = Counter()
    cue_by_type: Counter = Counter()
    docs_with = Counter()
    penalties_per_doc: Counter = Counter()
    penalties_per_doc_group: Counter = Counter()
    docs_with_penalty_group: Counter = Counter()
    scenario_docs: Counter = Counter()
    scenario_docs_with_penalty: Counter = Counter()
    scenario_penalties: Counter = Counter()
    srok_mentions = srok_docs = 0
    months_as_years = 0
    for doc in iter_documents(corpus):
        text = doc.text
        docs += 1
        lengths.append(len(text))
        s = structure.analyze(text, doc.court)
        group = structure.stratum_group(s)
        docs_by["region"][doc.region] += 1
        docs_by_region_instance[(doc.region, s.instance)] += 1
        courts.add(doc.court.strip())
        docs_by["court_level"][s.court_level] += 1
        docs_by["group"][group] += 1
        docs_by["instance"][s.instance] += 1
        docs_by["markers"][
            ("operative" if s.operative_start is not None else "no_operative")
            + "+"
            + ("established" if s.descriptive_start is not None else "no_established")
        ] += 1
        docs_by_type_instance[(s.decision_type, s.instance)] += 1
        if s.is_review:
            docs_by["review_outcome"][s.review_outcome] += 1
            docs_by["reviewed_decision"][s.reviewed_decision] += 1
            review_by_group[(group, s.review_outcome)] += 1
        cells = [f"{a}-{p}" for a, p in doc.article_parts if (a, p) in SCENARIO_ARTICLES]
        for cell in cells:
            scenario_docs[(cell, doc.region)] += 1
        n_pen = 0
        for a in extract_assertions(doc.doc_id, text):
            by_kind_type[(a.kind, a.value_type)] += 1
            by_kind_group[(a.kind, group)] += 1
            part = s.part_of(a.char_start) or "UNKNOWN"
            by_instance_part[a.kind][(s.instance, part)] += 1
            by_group_part[a.kind][(group, part)] += 1
            if a.kind == PENALTY:
                n_pen += 1
                penalty_type_group[(a.value_type, group)] += 1
                if negation_cue(text, a.char_start):
                    cue_by_instance_part[(s.instance, part)] += 1
                    cue_by_type[a.value_type] += 1
                if a.value_type == "IMPRISONMENT" and months_read_as_years(
                    text, a.char_end, text[a.char_start:a.char_end]
                ):
                    months_as_years += 1
                for cell in cells:
                    scenario_penalties[(cell, doc.region)] += 1
            else:
                docs_with[OUTCOME] += 1
                outcome_type_group[(a.value_type, group)] += 1
                if group == "FIRST_VERDICT":
                    outcome_type_part_first_verdict[(a.value_type, part)] += 1
        if n_pen:
            docs_with[PENALTY] += 1
            penalties_per_doc[str(min(n_pen, 10))] += 1
            penalties_per_doc_group[group] += n_pen
            docs_with_penalty_group[group] += 1
            for cell in cells:
                scenario_docs_with_penalty[(cell, doc.region)] += 1
        found = len(_TERM_WITH_SROK.findall(text))
        if found:
            srok_mentions += found
            srok_docs += 1

    penalties = {t: v for (k, t), v in by_kind_type.items() if k == PENALTY}
    outcomes = {t: v for (k, t), v in by_kind_type.items() if k == OUTCOME}
    reproduced = {
        "penalty_assertions": sum(penalties.values()),
        "documents_with_penalty": docs_with[PENALTY],
        "outcome_assertions": sum(outcomes.values()),
        "penalties_by_type": penalties,
        "outcomes_by_type": outcomes,
    }
    return {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        "baseline_source_sha256": SOURCE_SHA256,
        "documents": docs,
        "text_length_chars": _quantiles(lengths),
        "baseline_reproduction": {
            "corpus": reproduced,
            "graph_reference": GRAPH_REFERENCE,
            "identical": reproduced == GRAPH_REFERENCE,
        },
        "courts": len(courts),
        "documents_by_region": dict(docs_by["region"].most_common()),
        "documents_by_region_and_instance": _nested(docs_by_region_instance),
        "heuristic_structure": {
            "note": "decision type, instance, part and review outcome are heuristics, "
            "not manual annotation",
            "documents_by_court_level": dict(sorted(docs_by["court_level"].items())),
            "documents_by_markers": dict(sorted(docs_by["markers"].items())),
            "documents_by_group": dict(sorted(docs_by["group"].items())),
            "documents_by_instance": dict(sorted(docs_by["instance"].items())),
            "documents_by_type_and_instance": _nested(docs_by_type_instance),
            "review_decisions_by_outcome": dict(sorted(docs_by["review_outcome"].items())),
            "review_decisions_by_reviewed_decision": dict(
                sorted(docs_by["reviewed_decision"].items())
            ),
            "review_outcome_by_group": _nested(review_by_group),
            "assertions_by_kind_and_group": _nested(by_kind_group),
            "penalties_by_instance_and_part": _nested(by_instance_part[PENALTY]),
            "outcomes_by_instance_and_part": _nested(by_instance_part[OUTCOME]),
            "penalties_by_group_and_part": _nested(by_group_part[PENALTY]),
            "outcomes_by_group_and_part": _nested(by_group_part[OUTCOME]),
            "outcomes_by_type_and_group": _nested(outcome_type_group),
            "first_verdict_outcomes_by_type_and_part": _nested(outcome_type_part_first_verdict),
            "penalties_by_type_and_group": _nested(penalty_type_group),
        },
        "penalties_per_document_with_penalty": {
            "note": "key 10 means 10 or more",
            "distribution": dict(sorted(penalties_per_doc.items(), key=lambda kv: int(kv[0]))),
            "mean": reproduced["penalty_assertions"] / docs_with[PENALTY]
            if docs_with[PENALTY]
            else None,
            "mean_by_group": {
                g: penalties_per_doc_group[g] / n
                for g, n in sorted(docs_with_penalty_group.items())
            },
        },
        "negation_cue": {
            "note": "penalty assertions directly preceded by the word «без»",
            "total": sum(cue_by_type.values()),
            "by_penalty_type": dict(cue_by_type),
            "by_instance_and_part": _nested(cue_by_instance_part),
        },
        "baseline_value_indicator": {
            "note": "imprisonment spans that end with a bare number followed by «месяц»: "
            "the baseline stores the number of months as years",
            "assertions": months_as_years,
        },
        "baseline_recall_indicator": {
            "note": "imprisonment written as «лишение свободы на срок N» is not matched "
            "by the baseline pattern",
            "mentions": srok_mentions,
            "documents": srok_docs,
        },
        "scenario_cells": {
            "note": "article and part of the Criminal Code come from court metadata",
            "documents": _nested(scenario_docs),
            "documents_with_penalty": _nested(scenario_docs_with_penalty),
            "penalty_assertions": _nested(scenario_penalties),
        },
    }


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    stats = compute(args.corpus)
    stats["command"] = "python -m crimkg_assertions.corpus_stats --corpus <corpus.jsonl> --out " + (
        args.out.as_posix()
    )
    write_json(args.out, stats)
    print(f"documents: {stats['documents']}")
    print(f"baseline reproduces the graph: {stats['baseline_reproduction']['identical']}")
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
