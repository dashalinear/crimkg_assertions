"""Agreement between two annotations of the same gold-standard assertions (Section 2.7).

The second annotation is either by another annotator (inter-annotator agreement) or by the
same annotator repeated after an interval without access to the first labels (intra-
annotator agreement, test-retest); `--kind` records which, and the text must name it
accordingly. The report gives Cohen's kappa for the ten statuses, for the five coarse groups
and for the binary task (`IMPOSED` versus all other statuses), the observed agreement, 95%
percentile intervals from the cluster bootstrap over documents, and the confusion pairs of
the disagreements. The gold labels are not changed.

Usage:
    python -m crimkg_assertions.experiments.agreement_report \
        --gold-dir annotation/private/gold_v1 --first annotation_labels.csv \
        --second annotation/private/gold_v1_second/annotation_labels.csv --kind intra \
        --out results/<date>_agreement_v1.json
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from crimkg_assertions import __version__
from crimkg_assertions.evaluation.agreement import cohen_kappa
from crimkg_assertions.evaluation.bootstrap import _interval, _resamples
from crimkg_assertions.evaluation.gold import load_labels
from crimkg_assertions.io_utils import code_revision, console_utf8, read_csv, utc_now, write_json
from crimkg_assertions.typology import COARSE, to_binary

N_BOOT = 2000
VIEWS = {
    "status": lambda s: s,
    "coarse": lambda s: COARSE.get(s, s),
    "binary_imposed": to_binary,
}


def _kappa(pairs):
    return cohen_kappa(pairs)[0]


def report(first: dict[str, str], second: dict[str, str], docs: dict[str, str],
           n: int = N_BOOT, seed: int = 0) -> dict:
    ids = sorted(set(first) & set(second))
    out: dict = {"n": len(ids), "documents": len({docs[i] for i in ids})}
    for name, view in VIEWS.items():
        pairs = [(view(first[i]), view(second[i])) for i in ids]
        kappa, observed, expected = cohen_kappa(pairs)
        values = []
        for idx in _resamples([docs[i] for i in ids], n, seed):
            k = _kappa([pairs[j] for j in idx])
            if k is not None:
                values.append(k)
        out[name] = {"kappa": kappa, "observed": observed, "expected": expected,
                     "ci": _interval(values, kappa, n, 0.95).as_dict()}
    out["disagreements"] = dict(Counter(
        f"{first[i]} | {second[i]}" for i in ids if first[i] != second[i]).most_common())
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gold-dir", required=True, type=Path)
    parser.add_argument("--first", default="annotation_labels.csv")
    parser.add_argument("--second", required=True, type=Path)
    parser.add_argument("--kind", required=True, choices=("inter", "intra"))
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    docs = {k["sample_id"]: k["doc_id"] for k in read_csv(args.gold_dir / "key.csv")}
    first = {r["sample_id"]: r["status"] for r in load_labels(args.gold_dir / args.first)
             if r["status"]}
    second = {r["sample_id"]: r["status"] for r in load_labels(args.second) if r["status"]}
    result = {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        "kind": args.kind,
        "note": "intra = the same annotator repeated without access to the first labels"
        if args.kind == "intra" else "inter = two different annotators",
        **report(first, second, docs),
        "command": "python -m crimkg_assertions.experiments.agreement_report --gold-dir <gold> "
        f"--second <private labels> --kind {args.kind} --out {args.out.as_posix()}",
    }
    write_json(args.out, result)
    print(f"{result['n']} assertions; kappa {result['status']['kappa']}; written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
