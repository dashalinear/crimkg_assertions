"""Convert labels written as keys of the annotation page into an annotation file.

On the page the statuses follow the decision tree and keys 1-9 and 0 select them in that
order (`tool.py`); "U" stands for UNCLEAR. An annotator who reads the page and types the key
of every row into a table produces rows "sample_id;key;comment"; this module turns them into
the labels file read by the checker and the evaluation.

Usage:
    python -m crimkg_assertions.annotation.keys <keys.csv> annotation/private/gold_v1
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from crimkg_assertions.annotation import tool
from crimkg_assertions.typology import ANNOTATION_FIELDS, DECISION_ORDER, UNCLEAR

#: Key on the page -> status.
KEYS = {**{str((i + 1) % 10): str(s) for i, s in enumerate(DECISION_ORDER)}, "U": UNCLEAR}


def convert(rows: list[dict]) -> list[dict]:
    out = []
    for row in rows:
        values = list(row.values())
        sample_id, key, comment = (values + ["", "", ""])[:3]
        key = (key or "").strip().upper()
        if key not in KEYS:
            raise ValueError(f"{sample_id}: unknown key {key!r}")
        out.append({"sample_id": sample_id.strip(), "status": KEYS[key],
                    **{c: "" for c in ANNOTATION_FIELDS if c != "status"},
                    "comment": (comment or "").strip()})
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("keys", type=Path)
    parser.add_argument("folder", type=Path, help="sample folder; writes annotation_labels.csv")
    args = parser.parse_args(argv)
    text = args.keys.read_text(encoding="utf-8-sig")
    delimiter = ";" if text.split("\n", 1)[0].count(";") >= 1 else ","
    rows = convert(list(csv.DictReader(text.splitlines(), delimiter=delimiter)))
    out = args.folder / tool.LABELS
    if out.exists():
        raise SystemExit(f"{out} exists: move it away first")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["sample_id", *ANNOTATION_FIELDS, "comment"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
