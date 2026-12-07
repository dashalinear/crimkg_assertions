"""Apply the fine-tuned encoder to every assertion of the corpus.

The contextual rules are the main method of the graph application (Chapter 5); this pass
gives the statuses of the encoder for the same assertions, so that the scenarios can be
recomputed with the encoder as a robustness check. Two outputs are written:

* a private prediction file (assertion identifier, encoder status, final-penalty flag; no
  text) that `scenarios --predictions` reads;
* a public summary with counts only: predicted statuses by group of decisions and the
  processing time.

The final-penalty flag marks the penalties introduced by an aggregation formula
(Art. 69, 70 of the Criminal Code). The encoder does not predict it, so the detector of the
contextual rules is applied to the statuses of the encoder.

No gold standard is involved.

Usage:
    python -m crimkg_assertions.experiments.encoder_corpus --corpus <corpus.jsonl> \
        --model models/rubert_tiny2_v2 --predictions data/predictions/corpus_encoder_v2.csv \
        --out results/<date>_encoder_corpus_v1.json
"""

from __future__ import annotations

import argparse
import time
from collections import Counter
from pathlib import Path

from crimkg_assertions import __version__, structure
from crimkg_assertions.assertions import extract_assertions
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.io_utils import code_revision, console_utf8, utc_now, write_csv, write_json

FIELDS = ["assertion_id", "encoder", "encoder_final"]
BATCH_ASSERTIONS = 256


def _flush(method, rules, pending: list, rows: list[dict], counts: Counter) -> None:
    from crimkg_assertions.methods.encoder import build_input, predict_labels

    inputs = [build_input(text, s, a, method.config)
              for text, s, assertions, _ in pending for a in assertions]
    labels = iter(predict_labels(method.tokenizer, method.model, inputs, method.config.max_length))
    for text, s, assertions, group in pending:
        statuses = [next(labels) for _ in assertions]
        finals = rules.final_flags(text, s, assertions, statuses)
        for a, status, final in zip(assertions, statuses, finals, strict=True):
            rows.append({"assertion_id": a.as_record()["assertion_id"], "encoder": status,
                         "encoder_final": final})
            counts[(group, status)] += 1
    pending.clear()


def run(corpus: Path, model: Path, predictions: Path) -> dict:
    from crimkg_assertions.methods.context_rules import ContextRules
    from crimkg_assertions.methods.encoder import EncoderMethod

    method, rules = EncoderMethod(model), ContextRules()
    start = time.perf_counter()
    rows: list[dict] = []
    counts: Counter = Counter()
    pending: list = []
    waiting = docs = 0
    for doc in iter_documents(corpus):
        docs += 1
        assertions = extract_assertions(doc.doc_id, doc.text)
        if not assertions:
            continue
        s = structure.analyze(doc.text, doc.court)
        pending.append((doc.text, s, assertions, structure.stratum_group(s)))
        waiting += len(assertions)
        if waiting >= BATCH_ASSERTIONS:
            _flush(method, rules, pending, rows, counts)
            waiting = 0
    if pending:
        _flush(method, rules, pending, rows, counts)
    seconds = time.perf_counter() - start
    write_csv(predictions, FIELDS, rows)
    by_group: dict = {}
    for (group, status), n in sorted(counts.items()):
        by_group.setdefault(group, {})[status] = n
    return {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        "note": "predicted statuses, not accuracy; no gold standard is used",
        "model": model.as_posix(),
        "documents": docs,
        "assertions": len(rows),
        "status_by_group": by_group,
        "status_total": dict(Counter(r["encoder"] for r in rows).most_common()),
        "seconds": seconds,
    }


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--predictions", required=True, type=Path,
                        help="private prediction file (CSV, no text)")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    summary = run(args.corpus, args.model, args.predictions)
    summary["command"] = (
        "python -m crimkg_assertions.experiments.encoder_corpus --corpus <corpus.jsonl> "
        f"--model {args.model.as_posix()} --predictions <private file> --out {args.out.as_posix()}"
    )
    write_json(args.out, summary)
    print(f"assertions: {summary['assertions']}; seconds: {summary['seconds']:.0f}; "
          f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
