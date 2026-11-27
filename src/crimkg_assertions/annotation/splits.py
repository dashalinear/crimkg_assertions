"""Development and test splits, held-out regions and scenario cells.

Splits are defined before any annotation and depend only on metadata:

* a decision of a held-out region belongs to the pool `heldout`, used only to measure
  transferability;
* any other decision belongs to `test` or `dev` by a hash of its case group (court and case
  number), so that decisions of one case never fall into different pools;
* a decision is a scenario decision if it is charged under one of the scenario articles
  and comes from one of the scenario regions.

The same functions are used by the sampler and by the evaluation, so the pool of an
assertion can always be recomputed from the corpus.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable

DEV, TEST, HELDOUT = "dev", "test", "heldout"


def pool_of(region: str, case_group: str, split: dict | None) -> str:
    """Pool of a decision under the split configuration; 'all' if there is none."""
    if not split:
        return "all"
    if region in set(split.get("heldout_regions", ())):
        return HELDOUT
    digest = hashlib.sha256(f"{split['seed']}|split|{case_group}".encode()).hexdigest()
    return TEST if int(digest[:12], 16) / 16**12 < float(split["test_fraction"]) else DEV


def scenario_flag(
    article_parts: Iterable[tuple[str, str]], region: str, scenario: dict | None
) -> str:
    """'scenario' for decisions in a scenario cell, 'other' otherwise."""
    if not scenario:
        return "other"
    cells = set(scenario.get("articles", ()))
    regions = set(scenario.get("regions", ()))
    charged = {f"{a}-{p}" for a, p in article_parts}
    return "scenario" if charged & cells and region in regions else "other"
