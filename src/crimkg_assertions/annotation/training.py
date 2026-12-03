"""Training sample for annotators: artificial decisions with answers and explanations.

The examples are in `annotation/examples/training_ru.json`. They were written for this
purpose and contain no court text. The page is the same as for the real samples, with a
button that compares the labels with the answer. The training labels are never evaluated.

Usage:
    python -m crimkg_assertions.annotation.training
    # open annotation/private/training/annotate.html
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from crimkg_assertions.annotation import tool
from crimkg_assertions.io_utils import console_utf8, write_csv
from crimkg_assertions.typology import ANNOTATION_FIELDS

EXAMPLES = Path("annotation/examples/training_ru.json")
OUT_DIR = Path("annotation/private/training")


def load(path: Path = EXAMPLES) -> list[dict]:
    """Examples with the text split at the marked span [[...]]."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    for row in rows:
        before, rest = row["text"].split("[[")
        span, after = rest.split("]]")
        row.update(context_before=before, evidence=span, context_after=after)
    return rows


def build(rows: list[dict], folder: Path) -> Path:
    (folder / "texts").mkdir(parents=True, exist_ok=True)
    table = []
    for r in rows:
        name = f"texts/{r['sample_id']}.html"
        (folder / name).write_text(
            "<!doctype html><meta charset='utf-8'><body style='white-space:pre-wrap'>"
            f"{html.escape(r['context_before'])}<mark id='span'>{html.escape(r['evidence'])}"
            f"</mark>{html.escape(r['context_after'])}", encoding="utf-8")
        table.append({**{c: r.get(c, "") for c in tool.SHOWN}, "full_text_file": name})
    fields = [*tool.SHOWN, *ANNOTATION_FIELDS, "comment"]
    write_csv(folder / "annotation.csv", fields, [{c: t.get(c, "") for c in fields} for t in table])
    answers = {r["sample_id"]: {**r["answer"], "why": r["why"]} for r in rows}
    (folder / tool.ANSWERS).write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
    return tool.build(folder)


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--examples", type=Path, default=EXAMPLES)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args(argv)
    print(f"written: {build(load(args.examples), args.out_dir)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
