"""Loading, validation and adjudication of annotated samples.

An annotated sample is a folder written by `crimkg_assertions.annotation.sample` whose
`annotation.csv` has been filled in by an annotator. The functions here join the labels with
the key file, check them against the allowed values, compute agreement between two
annotators, and produce the final gold labels after adjudication. No text is read or
written: the key file carries identifiers, offsets and metadata only.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from crimkg_assertions.evaluation.agreement import agreement
from crimkg_assertions.io_utils import read_csv
from crimkg_assertions.typology import ANNOTATION_FIELDS, UNCLEAR, to_binary


@dataclass
class Validation:
    rows: int
    labelled: int
    missing: list[str] = field(default_factory=list)
    invalid: dict[str, list[str]] = field(default_factory=dict)
    duplicates: list[str] = field(default_factory=list)
    unknown_ids: list[str] = field(default_factory=list)
    unclear: int = 0

    @property
    def ok(self) -> bool:
        return not (self.missing or self.invalid or self.duplicates or self.unknown_ids)

    def as_dict(self) -> dict:
        return {
            "rows": self.rows,
            "labelled": self.labelled,
            "missing_status": len(self.missing),
            "invalid_values": {k: len(v) for k, v in self.invalid.items()},
            "duplicate_sample_ids": len(self.duplicates),
            "unknown_sample_ids": len(self.unknown_ids),
            "unclear": self.unclear,
            "ok": self.ok,
        }


def normalise_label(value: str) -> str:
    return (value or "").strip().upper().replace(" ", "_").replace("-", "_")


def load_labels(path: Path) -> list[dict]:
    """Rows of an annotation file with label columns normalised (text columns dropped)."""
    keep = ["sample_id", *ANNOTATION_FIELDS, "comment"]
    rows = []
    for row in read_csv(path):
        out = {k: (row.get(k) or "").strip() for k in keep}
        for column in ANNOTATION_FIELDS:
            out[column] = normalise_label(out[column])
        rows.append(out)
    return rows


def validate(labels: list[dict], key: list[dict]) -> Validation:
    known = {k["sample_id"] for k in key}
    counts = Counter(r["sample_id"] for r in labels)
    result = Validation(rows=len(labels), labelled=sum(1 for r in labels if r["status"]))
    result.duplicates = sorted(s for s, c in counts.items() if c > 1)
    result.unknown_ids = sorted(set(counts) - known)
    for row in labels:
        if not row["status"]:
            result.missing.append(row["sample_id"])
        if row["status"] == UNCLEAR:
            result.unclear += 1
        for column, allowed in ANNOTATION_FIELDS.items():
            if row[column] and row[column] not in allowed:
                result.invalid.setdefault(column, []).append(row["sample_id"])
    return result


def join(labels: list[dict], key: list[dict]) -> list[dict]:
    """Key records extended with the labels of the annotator (gold_* columns)."""
    by_id = {r["sample_id"]: r for r in labels}
    out = []
    for k in key:
        row = dict(k)
        lab = by_id.get(k["sample_id"], {})
        for column in [*ANNOTATION_FIELDS, "comment"]:
            row[f"gold_{column}"] = lab.get(column, "")
        out.append(row)
    return out


def load_sample(folder: Path, labels_file: str = "annotation.csv") -> tuple[list[dict], Validation]:
    key = read_csv(folder / "key.csv")
    labels = load_labels(folder / labels_file)
    return join(labels, key), validate(labels, key)


def inter_annotator(first: list[dict], second: list[dict]) -> dict:
    """Cohen's kappa on statuses and on the binary task for assertions labelled by both."""
    a = {r["sample_id"]: r["status"] for r in first if r["status"]}
    b = {r["sample_id"]: r["status"] for r in second if r["status"]}
    full = agreement(a, b)
    bin_a = {k: to_binary(v) for k, v in a.items()}
    bin_b = {k: to_binary(v) for k, v in b.items()}
    binary = agreement(bin_a, bin_b)
    return {
        "status": {
            "n": full.n, "observed": full.observed, "expected": full.expected,
            "kappa": full.kappa, "note": full.note,
            "confusion": {f"{x}|{y}": c for (x, y), c in sorted(full.confusion.items())},
        },
        "binary_imposed": {
            "n": binary.n, "observed": binary.observed, "expected": binary.expected,
            "kappa": binary.kappa,
        },
        "only_first": len(full.only_a),
        "only_second": len(full.only_b),
    }


def adjudicate(
    first: list[dict], second: list[dict], decisions: list[dict] | None = None
) -> tuple[dict[str, str], list[str]]:
    """Final status per sample_id.

    The first annotator's label is the gold label unless the second annotator disagrees;
    a disagreement must be resolved in `decisions` (rows with sample_id and final_status).
    Returns the final labels and the list of unresolved disagreements.
    """
    a = {r["sample_id"]: r["status"] for r in first}
    b = {r["sample_id"]: r["status"] for r in second if r["status"]}
    resolved = {
        d["sample_id"]: normalise_label(d["final_status"]) for d in (decisions or [])
    }
    final, unresolved = {}, []
    for sample_id, label in a.items():
        if sample_id in resolved:
            final[sample_id] = resolved[sample_id]
        elif sample_id in b and b[sample_id] != label:
            unresolved.append(sample_id)
            final[sample_id] = label
        else:
            final[sample_id] = label
    return final, sorted(unresolved)
