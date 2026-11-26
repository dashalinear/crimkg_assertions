"""Deterministic stratified sampling of assertions.

Selection uses hash priorities instead of a random generator: each record gets the priority
sha256(seed|stratum|key), and within each stratum the `quota` smallest priorities are taken.
The sample therefore depends only on the seed and on the set of keys, not on the order in
which the graph returns records, and it can be reproduced from the published seed.

Within a stratum every record has the same inclusion probability selected / frame_size
(equal to quota / frame_size when the frame is large enough), so the design weight of a
selected record is frame_size / selected. Weights are needed to estimate
corpus-level shares from the sample.
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping
from dataclasses import dataclass


def priority(seed: int, stratum: Hashable, key: str) -> str:
    return hashlib.sha256(f"{seed}|{stratum}|{key}".encode()).hexdigest()


@dataclass(frozen=True)
class StratumSummary:
    frame_size: int
    quota: int
    selected: int
    excluded: int
    duplicates: int

    @property
    def deficit(self) -> int:
        return max(0, self.quota - self.selected)

    @property
    def inclusion_probability(self) -> float | None:
        return self.selected / self.frame_size if self.frame_size else None


def stratified_sample(
    records: Iterable[dict],
    *,
    key: Callable[[dict], str],
    stratum: Callable[[dict], Hashable],
    quotas: Mapping[Hashable, int],
    seed: int,
    exclude: Iterable[str] = (),
    document: Callable[[dict], str] | None = None,
    max_per_document: int | None = None,
) -> tuple[list[dict], dict[Hashable, StratumSummary]]:
    """Select up to quotas[s] records from each stratum s.

    Records whose stratum has no quota are ignored. Keys listed in `exclude` (for example the
    pilot set) are removed from the frame before selection. If `max_per_document` is given,
    at most that many records per document are taken within a stratum, which keeps a single
    long decision from dominating the sample; the inclusion probability is then reported as
    selected / frame_size and is approximate.

    Returns the selected records, each extended with `stratum`, `priority`,
    `inclusion_probability` and `design_weight`, and a summary per stratum.
    """
    if max_per_document is not None and document is None:
        raise ValueError("max_per_document requires a document function")
    excluded_keys = set(exclude)
    frames: dict[Hashable, list[tuple[str, dict]]] = defaultdict(list)
    seen: set[str] = set()
    duplicates: Counter = Counter()
    excluded: Counter = Counter()
    for record in records:
        s = stratum(record)
        if s not in quotas:
            continue
        k = key(record)
        if k in seen:
            duplicates[s] += 1
            continue
        seen.add(k)
        if k in excluded_keys:
            excluded[s] += 1
            continue
        frames[s].append((priority(seed, s, k), record))

    selected: list[dict] = []
    summary: dict[Hashable, StratumSummary] = {}
    for s, quota in quotas.items():
        frame = sorted(frames.get(s, []), key=lambda item: item[0])
        taken: list[tuple[str, dict]] = []
        per_doc: Counter = Counter()
        for prio, record in frame:
            if len(taken) == quota:
                break
            if max_per_document is not None:
                doc = document(record)
                if per_doc[doc] >= max_per_document:
                    continue
                per_doc[doc] += 1
            taken.append((prio, record))
        summary[s] = StratumSummary(
            frame_size=len(frame),
            quota=quota,
            selected=len(taken),
            excluded=excluded[s],
            duplicates=duplicates[s],
        )
        p = summary[s].inclusion_probability
        for prio, record in taken:
            selected.append(
                {
                    **record,
                    "stratum": s,
                    "priority": prio,
                    "inclusion_probability": p,
                    "design_weight": 1 / p if p else None,
                }
            )
    return selected, summary
