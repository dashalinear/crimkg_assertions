"""Classification metrics of assertion statuses.

All functions take parallel lists of gold and predicted labels. Precision of a status that
is never predicted, and recall of a status that never occurs in the gold labels, are None
(undefined), not 0, so that they are not silently averaged. Macro-F1 averages F1 over the
statuses that occur in the gold labels.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from crimkg_assertions.typology import MAIN, to_binary


def _safe(num: float, den: float) -> float | None:
    return None if den == 0 else num / den


def per_class(gold: Sequence[str], pred: Sequence[str]) -> dict[str, dict]:
    """Precision, recall, F1 and support of every label seen in gold or predictions."""
    if len(gold) != len(pred):
        raise ValueError("gold and predictions differ in length")
    tp: Counter = Counter()
    fp: Counter = Counter()
    fn: Counter = Counter()
    for g, p in zip(gold, pred, strict=True):
        if g == p:
            tp[g] += 1
        else:
            fp[p] += 1
            fn[g] += 1
    out = {}
    for label in sorted(set(gold) | set(pred)):
        precision = _safe(tp[label], tp[label] + fp[label])
        recall = _safe(tp[label], tp[label] + fn[label])
        if precision is None or recall is None:
            f1 = None
        else:
            f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
        out[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp[label] + fn[label],
            "predicted": tp[label] + fp[label],
        }
    return out


def macro_f1(gold: Sequence[str], pred: Sequence[str]) -> float | None:
    """Unweighted mean F1 over labels that occur in the gold labels.

    A gold label that is never predicted contributes F1 = 0.
    """
    table = per_class(gold, pred)
    labels = sorted(set(gold))
    if not labels:
        return None
    return sum(table[label]["f1"] or 0.0 for label in labels) / len(labels)


def accuracy(gold: Sequence[str], pred: Sequence[str]) -> float | None:
    return _safe(sum(g == p for g, p in zip(gold, pred, strict=True)), len(gold))


def binary(gold: Sequence[str], pred: Sequence[str]) -> dict:
    """Metrics of the binary task: main assertion (IMPOSED) or not."""
    g = [to_binary(x) for x in gold]
    p = [to_binary(x) for x in pred]
    row = per_class(g, p).get(MAIN.value, {})
    return {
        "precision": row.get("precision"),
        "recall": row.get("recall"),
        "f1": row.get("f1"),
        "support": row.get("support", 0),
        "predicted": row.get("predicted", 0),
        "accuracy": accuracy(g, p),
    }


def confusion(gold: Sequence[str], pred: Sequence[str]) -> dict[str, dict[str, int]]:
    """Confusion matrix as {gold label: {predicted label: count}}."""
    out: dict[str, dict[str, int]] = {}
    for g, p in zip(gold, pred, strict=True):
        out.setdefault(g, {}).setdefault(p, 0)
        out[g][p] += 1
    return out


def summary(gold: Sequence[str], pred: Sequence[str]) -> dict:
    """All metrics of one method on one set of assertions."""
    return {
        "n": len(gold),
        "accuracy": accuracy(gold, pred),
        "macro_f1": macro_f1(gold, pred),
        "imposed_binary": binary(gold, pred),
        "per_class": per_class(gold, pred),
        "confusion": confusion(gold, pred),
    }
