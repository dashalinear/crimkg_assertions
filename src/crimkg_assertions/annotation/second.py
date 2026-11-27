"""Select the subsample for the second annotator from an existing gold-standard sample.

The subsample is drawn by hash priority from the key file of the gold standard: a fixed
number of assertions from the test pools (main and held-out regions) and from the
development pool. The second annotator receives a separate annotation file with empty
label columns and the same full-text pages; the first annotation is never copied.

Usage:
    python -m crimkg_assertions.annotation.second --gold-dir annotation/private/gold_v1 \
        --config configs/gold_v1.json --out-dir annotation/private/gold_v1_second
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

from crimkg_assertions.annotation.sample import ANNOTATION_COLUMNS, SHOWN_FIELDS
from crimkg_assertions.io_utils import (
    console_utf8,
    read_csv,
    read_json,
    utc_now,
    write_csv,
    write_json,
)


def select(key_rows: list[dict], spec: dict) -> list[str]:
    """Return the sample identifiers of the second-annotator subsample."""
    seed = spec["seed"]

    def prio(row: dict) -> str:
        return hashlib.sha256(f"{seed}|second|{row['assertion_id']}".encode()).hexdigest()

    test = sorted((r for r in key_rows if r["pool"] in ("test", "heldout")), key=prio)
    dev = sorted((r for r in key_rows if r["pool"] == "dev"), key=prio)
    chosen = test[: spec["from_test_and_heldout"]] + dev[: spec["from_dev"]]
    return sorted(r["sample_id"] for r in chosen)


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gold-dir", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    if "private" not in {p.lower() for p in args.out_dir.resolve().parts}:
        parser.error("--out-dir must be inside a folder named 'private'")
    if (args.out_dir / "annotation.csv").exists():
        parser.error("annotation.csv already exists in --out-dir; refusing to overwrite it")
    spec = read_json(args.config)["second_annotator"]
    key = read_csv(args.gold_dir / "key.csv")
    ids = set(select(key, spec))
    rows = [r for r in read_csv(args.gold_dir / "annotation.csv") if r["sample_id"] in ids]
    blank = [{c: (r[c] if c in SHOWN_FIELDS else "") for c in ANNOTATION_COLUMNS} for r in rows]
    (args.out_dir / "texts").mkdir(parents=True, exist_ok=True)
    for r in blank:
        shutil.copy2(args.gold_dir / r["full_text_file"], args.out_dir / r["full_text_file"])
    write_csv(args.out_dir / "annotation.csv", ANNOTATION_COLUMNS, blank)
    pools = {}
    for r in key:
        if r["sample_id"] in ids:
            pools[r["pool"]] = pools.get(r["pool"], 0) + 1
    write_json(
        args.out_dir / "manifest.json",
        {"created_at": utc_now(), "spec": spec, "selected": len(blank), "by_pool": pools},
    )
    print(f"second annotator: {len(blank)} assertions {pools} -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
