"""Paired cluster bootstrap over documents.

Assertions of one court decision are not independent: the same structure and the same
wording affect all of them. Confidence intervals are therefore computed by resampling
documents (clusters) with replacement and taking all assertions of each drawn document
(Field and Welsh 2007; Cameron, Gelbach and Miller 2008). The bootstrap is paired: the same
resample is used for both methods, so the interval of the difference accounts for the
correlation between them (Berg-Kirkpatrick et al. 2012).

The interval is the percentile interval of the bootstrap distribution. A metric that is
undefined on a resample (for example, precision when nothing is predicted) is skipped on
that resample; the number of skipped resamples is reported.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

Metric = Callable[[Sequence[str], Sequence[str]], float | None]


@dataclass(frozen=True)
class Interval:
    estimate: float | None
    low: float | None
    high: float | None
    resamples: int
    skipped: int

    def excludes_zero(self) -> bool | None:
        if self.low is None or self.high is None:
            return None
        return self.low > 0 or self.high < 0

    def as_dict(self) -> dict:
        return {
            "estimate": self.estimate,
            "ci_low": self.low,
            "ci_high": self.high,
            "resamples": self.resamples,
            "skipped": self.skipped,
            "excludes_zero": self.excludes_zero(),
        }


def _groups(clusters: Sequence[str]) -> list[np.ndarray]:
    index: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(clusters):
        index[c].append(i)
    return [np.asarray(v) for _, v in sorted(index.items())]


def _resamples(clusters: Sequence[str], n: int, seed: int):
    groups = _groups(clusters)
    rng = np.random.default_rng(seed)
    for _ in range(n):
        drawn = rng.integers(0, len(groups), size=len(groups))
        yield np.concatenate([groups[i] for i in drawn])


def _interval(values: list[float], estimate: float | None, n: int, level: float) -> Interval:
    if not values:
        return Interval(estimate, None, None, n, n)
    alpha = (1 - level) / 2
    low, high = np.quantile(values, [alpha, 1 - alpha])
    return Interval(estimate, float(low), float(high), n, n - len(values))


def cluster_bootstrap(
    gold: Sequence[str],
    pred: Sequence[str],
    clusters: Sequence[str],
    metric: Metric,
    n: int = 2000,
    seed: int = 0,
    level: float = 0.95,
) -> Interval:
    """Percentile interval of a metric of one method."""
    g, p = np.asarray(gold, dtype=object), np.asarray(pred, dtype=object)
    values = []
    for idx in _resamples(clusters, n, seed):
        value = metric(list(g[idx]), list(p[idx]))
        if value is not None:
            values.append(value)
    return _interval(values, metric(list(gold), list(pred)), n, level)


def paired_difference(
    gold: Sequence[str],
    pred_a: Sequence[str],
    pred_b: Sequence[str],
    clusters: Sequence[str],
    metric: Metric,
    n: int = 2000,
    seed: int = 0,
    level: float = 0.95,
) -> Interval:
    """Percentile interval of metric(A) - metric(B) under the same document resamples."""
    g = np.asarray(gold, dtype=object)
    a, b = np.asarray(pred_a, dtype=object), np.asarray(pred_b, dtype=object)
    values = []
    for idx in _resamples(clusters, n, seed):
        ma, mb = metric(list(g[idx]), list(a[idx])), metric(list(g[idx]), list(b[idx]))
        if ma is not None and mb is not None:
            values.append(ma - mb)
    full_a, full_b = metric(list(gold), list(pred_a)), metric(list(gold), list(pred_b))
    estimate = None if full_a is None or full_b is None else full_a - full_b
    return _interval(values, estimate, n, level)
