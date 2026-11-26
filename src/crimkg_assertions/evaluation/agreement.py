"""Inter-annotator agreement on assertion statuses.

Two annotators label the same assertions. Agreement is computed on the assertions labelled
by both; assertions labelled by only one annotator are reported, not silently dropped.
Cohen's kappa is undefined (None) when the expected agreement equals 1, for example when
both annotators use a single label for every assertion.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Agreement:
    n: int
    observed: float | None
    expected: float | None
    kappa: float | None
    only_a: tuple[str, ...] = ()
    only_b: tuple[str, ...] = ()
    confusion: dict[tuple[str, str], int] = field(default_factory=dict)
    note: str = ""


def cohen_kappa(pairs: list[tuple[str, str]]) -> tuple[float | None, float | None, float | None]:
    """Return (kappa, observed agreement, expected agreement) for label pairs."""
    n = len(pairs)
    if n == 0:
        return None, None, None
    observed = sum(1 for a, b in pairs if a == b) / n
    count_a = Counter(a for a, _ in pairs)
    count_b = Counter(b for _, b in pairs)
    expected = sum(count_a[label] * count_b[label] for label in count_a) / (n * n)
    if expected == 1:
        return None, observed, expected
    return (observed - expected) / (1 - expected), observed, expected


def agreement(labels_a: Mapping[str, str], labels_b: Mapping[str, str]) -> Agreement:
    """Agreement between two annotators given as {assertion_id: status}."""
    common = sorted(set(labels_a) & set(labels_b))
    pairs = [(labels_a[i], labels_b[i]) for i in common]
    kappa, observed, expected = cohen_kappa(pairs)
    note = ""
    if not pairs:
        note = "no assertions labelled by both annotators"
    elif kappa is None:
        note = "kappa undefined: expected agreement is 1"
    return Agreement(
        n=len(pairs),
        observed=observed,
        expected=expected,
        kappa=kappa,
        only_a=tuple(sorted(set(labels_a) - set(labels_b))),
        only_b=tuple(sorted(set(labels_b) - set(labels_a))),
        confusion=dict(Counter(pairs)),
        note=note,
    )
