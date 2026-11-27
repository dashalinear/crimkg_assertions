"""Apply the rule-based methods to every assertion of the corpus.

One pass over the corpus runs the baseline pipeline, detects the structure of each decision
and resolves the status of each assertion with the baseline, the operative-part rule and
the contextual rules. Two outputs are written:

* a private assertion table (one row per assertion, identifiers, offsets, heuristics and
  predicted statuses, no text) that later experiments read instead of the corpus;
* a public summary with counts only: predicted statuses by method, group of decisions and
  assertion type, the number of times each rule fired, and the number of penalties per
  document before and after contextual resolution.

No gold standard is involved: the summary describes what the methods predict, not how
accurate they are.

Usage:
    python -m crimkg_assertions.experiments.resolve_corpus --corpus <corpus.jsonl> \
        --table data/assertion_table_v1.csv --out results/<date>_status_distribution_v1.json
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from crimkg_assertions import __version__, structure
from crimkg_assertions.assertions import PENALTY, extract_assertions, negation_cue
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.io_utils import code_revision, console_utf8, utc_now, write_csv, write_json
from crimkg_assertions.methods.context_rules import ContextRules
from crimkg_assertions.methods.simple import BaselineMethod, OperativePartRule
from crimkg_assertions.typology import MAIN

TABLE_FIELDS = [
    "assertion_id", "doc_id", "case_group", "region", "court", "articles", "group",
    "decision_type", "instance", "review_outcome", "reviewed_decision", "kind", "value_type",
    "term_months", "fine_rub", "conditional", "char_start", "char_end", "part",
    "negation_cue", "baseline", "operative_rule", "context_rules", "rule", "final",
]


def _nested(counter: Counter) -> dict:
    out: dict = {}
    for key, value in sorted(counter.items()):
        node = out
        for part in key[:-1]:
            node = node.setdefault(part, {})
        node[key[-1]] = value
    return out


def _per_document(counts: list[int]) -> dict:
    """Summary of a per-document count over documents where it is positive."""
    positive = [c for c in counts if c > 0]
    histogram = Counter(str(min(c, 10)) for c in positive)
    return {
        "documents": len(positive),
        "assertions": sum(positive),
        "mean": sum(positive) / len(positive) if positive else None,
        "share_with_more_than_one": (
            sum(1 for c in positive if c > 1) / len(positive) if positive else None
        ),
        "distribution": dict(sorted(histogram.items(), key=lambda kv: int(kv[0]))),
    }


def run(corpus: Path, table: Path | None) -> dict:
    methods = [BaselineMethod(), OperativePartRule(), ContextRules()]
    by_method_group: Counter = Counter()
    by_method_kind_type: Counter = Counter()
    rule_counts: Counter = Counter()
    rule_status: Counter = Counter()
    per_doc: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    rows: list[dict] = []
    docs = docs_with_penalty = 0
    for doc in iter_documents(corpus):
        docs += 1
        assertions = extract_assertions(doc.doc_id, doc.text)
        if not assertions:
            continue
        s = structure.analyze(doc.text, doc.court)
        group = structure.stratum_group(s)
        predictions = {m.name: m.predict(doc.text, s, assertions) for m in methods}
        penalties = [i for i, a in enumerate(assertions) if a.kind == PENALTY]
        if penalties:
            docs_with_penalty += 1
            for m in methods:
                main = [i for i in penalties if predictions[m.name][i].status == MAIN]
                per_doc[m.name][group].append(len(main))
            final = [i for i in penalties if predictions["context_rules"][i].final]
            per_doc["context_rules_final"][group].append(len(final))
        for i, a in enumerate(assertions):
            for m in methods:
                p = predictions[m.name][i]
                by_method_group[(m.name, group, p.status)] += 1
                by_method_kind_type[(m.name, a.kind, a.value_type, p.status)] += 1
            rules = predictions["context_rules"][i]
            rule_counts[rules.rule] += 1
            rule_status[(rules.status, rules.rule)] += 1
            if table is not None:
                rows.append(
                    {
                        **a.as_record(),
                        "case_group": doc.group,
                        "region": doc.region,
                        "court": doc.court,
                        "articles": ";".join(f"{x}-{y}" for x, y in doc.article_parts),
                        "group": group,
                        "decision_type": s.decision_type,
                        "instance": s.instance,
                        "review_outcome": s.review_outcome,
                        "reviewed_decision": s.reviewed_decision,
                        "part": s.part_of(a.char_start) or "UNKNOWN",
                        "negation_cue": a.kind == PENALTY and negation_cue(doc.text, a.char_start),
                        "baseline": predictions["baseline"][i].status,
                        "operative_rule": predictions["operative_rule"][i].status,
                        "context_rules": rules.status,
                        "rule": rules.rule,
                        "final": rules.final,
                    }
                )
    if table is not None:
        write_csv(table, TABLE_FIELDS, rows)

    penalties_per_document = {}
    for name, groups in per_doc.items():
        everything = [c for counts in groups.values() for c in counts]
        penalties_per_document[name] = {
            "all": _per_document(everything),
            "by_group": {g: _per_document(c) for g, c in sorted(groups.items())},
            "documents_with_penalty_and_no_main_penalty": sum(1 for c in everything if c == 0),
        }
    return {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        "note": "predicted statuses, not accuracy; no gold standard is used",
        "documents": docs,
        "documents_with_penalty": docs_with_penalty,
        "assertions": sum(rule_counts.values()),
        "status_by_method_and_group": _nested(by_method_group),
        "status_by_method_kind_and_type": _nested(by_method_kind_type),
        "context_rules_fired": dict(rule_counts.most_common()),
        "context_rules_status_by_rule": _nested(rule_status),
        "main_penalties_per_document": {
            "note": "per document with at least one penalty assertion; 'baseline' counts "
            "every penalty assertion, the other entries count assertions predicted as main; "
            "'context_rules_final' counts final penalties only",
            **penalties_per_document,
        },
    }


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--table", type=Path, help="private assertion table (CSV, no text)")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    summary = run(args.corpus, args.table)
    summary["command"] = (
        "python -m crimkg_assertions.experiments.resolve_corpus --corpus <corpus.jsonl> "
        f"--table <private table> --out {args.out.as_posix()}"
    )
    write_json(args.out, summary)
    print(f"assertions: {summary['assertions']}; written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
