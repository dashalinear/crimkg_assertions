"""Predictions of all methods for the assertions of an annotated sample.

Runs the baseline, the operative-part rule, the contextual rules and their ablation
variants, and, if model folders are given, the fine-tuned encoders, on the documents of a
sample and writes one CSV per method (assertion identifier, predicted status, rule, final
flag; no text) into a private folder. The local LLM writes its predictions with
`crimkg_assertions.methods.llm` into the same folder.

Usage:
    python -m crimkg_assertions.experiments.predict --corpus <corpus.jsonl> \
        --key annotation/private/gold_v1/key.csv --out-dir data/predictions/gold_v1 \
        [--encoder models/rubert_tiny2_v1] [--encoder-no-prefix models/rubert_tiny2_noprefix_v1]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from crimkg_assertions import structure as st
from crimkg_assertions.assertions import extract_assertions
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.io_utils import console_utf8, read_csv, write_csv
from crimkg_assertions.methods.context_rules import ContextRules, RuleConfig
from crimkg_assertions.methods.simple import BaselineMethod, OperativePartRule
from crimkg_assertions.typology import Status

FIELDS = ["assertion_id", "status", "rule", "final"]

ABLATIONS = [
    RuleConfig(use_triggers=False),
    RuleConfig(use_structure=False),
    RuleConfig(use_termination=False),
    RuleConfig(use_review_outcome=False),
    *(
        RuleConfig(disabled_statuses=frozenset({s.value}))
        for s in (
            Status.EXTRACTION_ERROR, Status.NEGATED, Status.STATUTORY_NORM,
            Status.OTHER_PERSON, Status.PARTY_POSITION, Status.PRIOR_CONVICTION,
        )
    ),
]


def rule_methods() -> list:
    return [BaselineMethod(), OperativePartRule(), ContextRules(),
            *(ContextRules(c) for c in ABLATIONS)]


def run(corpus: Path, key: list[dict], methods: list) -> dict[str, list[dict]]:
    wanted = {r["assertion_id"] for r in key}
    out: dict[str, list[dict]] = {m.name: [] for m in methods}
    found = set()
    for doc in iter_documents(corpus, doc_ids={r["doc_id"] for r in key}):
        s = st.analyze(doc.text, doc.court)
        # Methods see all assertions of the document, as in the graph; only the
        # annotated ones are written.
        assertions = extract_assertions(doc.doc_id, doc.text)
        for m in methods:
            for a, p in zip(assertions, m.predict(doc.text, s, assertions), strict=True):
                if a.assertion_id in wanted:
                    out[m.name].append({"assertion_id": a.assertion_id, "status": p.status,
                                        "rule": p.rule, "final": p.final})
                    found.add(a.assertion_id)
    missing = wanted - found
    if missing:
        raise RuntimeError(f"{len(missing)} sampled assertions not found in the corpus")
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--encoder", type=Path)
    parser.add_argument("--encoder-no-prefix", type=Path)
    args = parser.parse_args(argv)
    methods = rule_methods()
    if args.encoder:
        from crimkg_assertions.methods.encoder import EncoderMethod

        methods.append(EncoderMethod(args.encoder, name="encoder"))
    if args.encoder_no_prefix:
        from crimkg_assertions.methods.encoder import EncoderMethod

        methods.append(EncoderMethod(args.encoder_no_prefix, name="encoder[no_structure_prefix]"))
    predictions = run(args.corpus, read_csv(args.key), methods)
    for name, rows in predictions.items():
        write_csv(args.out_dir / f"{name}.csv", FIELDS, rows)
    print(f"{len(predictions)} methods -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
