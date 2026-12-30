"""Distribution of the gold statuses by pool and instance level (Table 2.6).

Produces counts only. The instance level is the annotated one where it is filled in and the
one detected by the structural heuristics otherwise; the report states how many rows use
the heuristic value.

Usage:
    python -m crimkg_assertions.experiments.gold_stats --gold-dir annotation/private/gold_v1 \
        --labels-file annotation_labels.csv --out results/<date>_gold_stats_v1.json
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from crimkg_assertions import __version__
from crimkg_assertions.evaluation.gold import load_sample
from crimkg_assertions.experiments.evaluate import instance_of
from crimkg_assertions.io_utils import code_revision, console_utf8, utc_now, write_json
from crimkg_assertions.typology import UNCLEAR, Status

COLUMNS = ("dev", "test:first", "test:review", "heldout:first", "heldout:review")


def column_of(row: dict) -> str:
    return "dev" if row["pool"] == "dev" else f"{row['pool']}:{instance_of(row)}"


def compute(rows: list[dict]) -> dict:
    """Counts of statuses by column; a row without a label is an error."""
    if any(not r["gold_status"] for r in rows):
        raise ValueError("the sample has rows without a status")
    cells = Counter((r["gold_status"], column_of(r)) for r in rows)
    statuses = [str(s) for s in Status] + [UNCLEAR]
    table = {
        s: {**{c: cells[(s, c)] for c in COLUMNS}, "total": sum(cells[(s, c)] for c in COLUMNS)}
        for s in statuses
    }
    totals = {c: sum(table[s][c] for s in statuses) for c in (*COLUMNS, "total")}
    if totals["total"] != len(rows):
        raise ValueError("a row has an unknown pool or status")
    return {
        "assertions": len(rows),
        "instance_from_heuristic": sum(
            (r.get("gold_instance") or "") in ("", UNCLEAR) for r in rows
        ),
        "statuses": table,
        "totals": totals,
    }


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gold-dir", required=True, type=Path)
    parser.add_argument("--labels-file", default="annotation.csv")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    rows, _ = load_sample(args.gold_dir, args.labels_file)
    write_json(args.out, {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        **compute(rows),
        "command": "python -m crimkg_assertions.experiments.gold_stats --gold-dir <gold> "
        f"--labels-file <labels> --out {args.out.as_posix()}",
    })
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
