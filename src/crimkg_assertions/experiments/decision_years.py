"""Years covered by the corpus, by instance level (counts only).

The year is the registration year in the case number, for example 2015 in "1-23/2015".
Until the end of 2012 a cassation court was the second instance for verdicts that had not
entered into force (Chapter 45 of the Criminal Procedure Code in the earlier wording), so
cassation decisions on cases of 2012 and earlier are counted separately.

Usage:
    python -m crimkg_assertions.experiments.decision_years --corpus <corpus.jsonl> \
        --out results/<date>_decision_years_v1.json
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from crimkg_assertions import structure as st
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.io_utils import code_revision, console_utf8, utc_now, write_json

#: Last year in which cassation was the second instance.
OLD_CASSATION_LAST_YEAR = 2012


def run(corpus: Path) -> dict:
    by_year: Counter = Counter()
    by_instance: dict[str, Counter] = defaultdict(Counter)
    for doc in iter_documents(corpus):
        year = str(doc.year or "unknown")
        by_year[year] += 1
        by_instance[st.analyze(doc.text, doc.court).instance][year] += 1
    total = sum(by_year.values())
    cassation = by_instance[st.CASSATION]
    old = sum(n for y, n in cassation.items() if y.isdigit() and int(y) <= OLD_CASSATION_LAST_YEAR)
    core = sum(n for y, n in by_year.items() if y in {str(y) for y in range(2010, 2017)})
    return {
        "documents": total,
        "by_year": dict(sorted(by_year.items())),
        "by_instance_and_year": {
            k: dict(sorted(v.items())) for k, v in sorted(by_instance.items())
        },
        "share_2010_2016": core / total if total else None,
        "cassation_second_instance": old,
        "cassation_total": sum(cassation.values()),
    }


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    revision = code_revision()
    write_json(args.out, {"created_at": utc_now(), "code_revision": revision, **run(args.corpus)})
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
