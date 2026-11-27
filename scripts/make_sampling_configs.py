"""Write the sampling configurations of the pilot set and the gold standard.

The quotas are derived from a compact design so that the design can be read and changed in
one place:

* pools: development (main regions), test (main regions), test (held-out regions); the
  pool of a decision is fixed by `crimkg_assertions.annotation.splits`;
* within a pool, assertions are stratified by kind (penalty or outcome), by group of
  decisions (first-instance verdicts, appellate rulings, appellate orders, cassation and
  supervisory decisions, other), for penalties by the cue «без» before the span, and in the
  main regions by membership in a scenario cell (Art. 158(2) and 228(2) of the Criminal
  Code in the three largest scenario regions);
* the pilot set is drawn from the development pool only, so that neither the test pool nor
  the held-out regions influence the guidelines.

Usage:
    python scripts/make_sampling_configs.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HELDOUT_REGIONS = [
    "26 Ставропольский край",
    "86 Ханты-Мансийский АО-Югра",
    "76 Ярославская область",
    # regions with fewer than 400 documents in the corpus (results/20261127_corpus_stats_v1.json)
    "74 Челябинская область",
    "25 Приморский край",
    "46 Курская область",
    "82 Камчатский край",
    "83 Ненецкий автономный округ",
    "18 Удмуртская Республика",
    "72 Тюменская область",
    "81 Пермский край",
    "36 Воронежская область",
    "77 город Москва",
    "17 Республика Тыва",
    "19 Республика Хакасия",
]
SMALL_REGION_THRESHOLD = 400
SPLIT = {
    "seed": 20261127,
    "test_fraction": 1 / 3,
    "heldout_regions": HELDOUT_REGIONS,
    "small_region_threshold": SMALL_REGION_THRESHOLD,
}
SCENARIO = {
    "articles": ["158-2", "228-2"],
    "regions": ["23 Краснодарский край", "24 Красноярский край", "78 город Санкт-Петербург"],
}
GROUPS = ["FIRST_VERDICT", "APPELLATE_RULING", "APPELLATE_ORDER", "CASSATION", "OTHER"]
PENALTY_SHARE = {
    "FIRST_VERDICT": 0.30, "APPELLATE_RULING": 0.25, "APPELLATE_ORDER": 0.25,
    "CASSATION": 0.12, "OTHER": 0.08,
}
OUTCOME_SHARE = {
    "FIRST_VERDICT": 0.30, "APPELLATE_RULING": 0.25, "APPELLATE_ORDER": 0.20,
    "CASSATION": 0.10, "OTHER": 0.15,
}
NEGCUE_SHARE = 0.20
SCENARIO_SHARE = 0.40


def _split(total: int, shares: dict[str, float]) -> dict[str, int]:
    """Split an integer total by shares with largest-remainder rounding."""
    raw = {k: total * v for k, v in shares.items()}
    out = {k: int(v) for k, v in raw.items()}
    rest = sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)
    for k in rest[: total - sum(out.values())]:
        out[k] += 1
    return out


def pool_quotas(
    pool: str, penalties: int, outcomes: int, use_scenario: bool, scen_field: bool = True
) -> dict:
    """Quotas of one pool; without `scen_field` the stratum key has no scenario part."""
    quotas: dict[str, int] = {}
    tail = (lambda scen: f"|{scen}") if scen_field else (lambda scen: "")
    scen_values = {"scenario": SCENARIO_SHARE, "other": 1 - SCENARIO_SHARE}
    for group, n in _split(penalties, PENALTY_SHARE).items():
        for cue, m in _split(n, {"negcue": NEGCUE_SHARE, "plain": 1 - NEGCUE_SHARE}).items():
            parts = _split(m, scen_values) if use_scenario else {"other": m}
            for scen, q in parts.items():
                if q:
                    quotas[f"{pool}|PENALTY|{group}|{cue}{tail(scen)}"] = q
    for group, n in _split(outcomes, OUTCOME_SHARE).items():
        parts = _split(n, scen_values) if use_scenario else {"other": n}
        for scen, q in parts.items():
            if q:
                quotas[f"{pool}|OUTCOME|{group}|plain{tail(scen)}"] = q
    return quotas


def main() -> int:
    common = {
        "split": SPLIT,
        "scenario": SCENARIO,
        "scenario_articles": SCENARIO["articles"],
        "stratum_fields": ["pool", "kind", "group", "cue", "scen"],
        "context_before": 700,
        "context_after": 400,
    }
    pilot = {
        "version": "pilot_v2",
        "purpose": "Pilot annotation: refine the typology and the guidelines (dev pool only)",
        "seed": 20261128,
        "sample_id_prefix": "P",
        "max_per_document": 1,
        **common,
        "stratum_fields": ["pool", "kind", "group", "cue"],
        "quotas": pool_quotas("dev", 110, 40, use_scenario=False, scen_field=False),
    }
    gold = {
        "version": "gold_v1",
        "purpose": "Gold standard: development, test in main regions, test in held-out regions",
        "seed": 20261129,
        "sample_id_prefix": "G",
        "max_per_document": 2,
        **common,
        "quotas": {
            **pool_quotas("dev", 300, 100, use_scenario=True),
            **pool_quotas("test", 150, 50, use_scenario=True),
            **pool_quotas("heldout", 150, 50, use_scenario=False),
        },
        "second_annotator": {"seed": 20261130, "from_test_and_heldout": 100, "from_dev": 50},
    }
    for config in (pilot, gold):
        total = sum(config["quotas"].values())
        path = ROOT / "configs" / f"{config['version']}.json"
        path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{path.name}: {total} assertions in {len(config['quotas'])} strata")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
