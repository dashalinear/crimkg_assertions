"""Data quality of the graph: November indicators, refined values and manual checks together.

The November indicators describe the unchanged graph. The second group is computed from the
counts of the refinement and resolution rules; it shows how many values the rules change and
is not an accuracy. The third group holds the precision and extraction metrics of the manual
checks and stays BLOCKED_HUMAN_REVIEW until their result files are given.

Usage:
    python -m crimkg_assertions.review.quality --indicators <data_quality_indicators.csv> \
        --refinement results/<date>_refinement_v1.json \
        --statuses results/<date>_status_distribution_v1.json \
        [--triples <file>] [--extraction <file>] [--retrieval <file>] [--refinement-check <file>] \
        --out results/<date>_data_quality_v1.json
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from crimkg_assertions.io_utils import (
    console_utf8,
    read_csv,
    read_json,
    safe_div,
    utc_now,
    write_json,
)

MANUAL = ("triple_precision.", "retrieval.", "location.real_place_precision",
          "location.validation_status_counts")


def _number(value: str) -> float | None:
    return float(value) if value else None


def graph_indicators(rows: list[dict]) -> dict[str, dict]:
    """Automatic indicators of November; the ones that need a person are listed separately."""
    return {r["metric"]: {k: _number(r[k]) for k in ("value", "support", "denominator")}
            for r in rows if r["status"] == "COMPLETED" and not r["metric"].startswith(MANUAL)}


def rule_indicators(refinement: dict, statuses: dict) -> dict[str, dict]:
    t = refinement["tables"]

    def share(part: float, whole: float) -> dict:
        return {"value": safe_div(part, whole), "support": part, "denominator": whole}

    participations = sum(t["participations_by_stage"].values())
    first = sum(t["participations_by_stage"].get(s, 0) for s in
                ("TRIAL", "PRETRIAL_CONTROL", "EXECUTION", "FIRST_INSTANCE_OTHER"))
    locations = sum(t["locations"].values())
    terms = sum(t["imprisonment_term"].values())
    checked = t["provision_act_check"]
    penalties = sum(t["penalties"].values())
    marks: Counter = Counter()
    for by_status in statuses["status_by_method_and_group"]["context_rules"].values():
        marks.update(by_status)
    changed = t["conditional"].get("False->True", 0) + t["conditional"].get("True->False", 0)
    return {
        "stage.participations_not_first_instance_share": share(
            participations - first, participations),
        "location.part_of_institution_name_share": share(t["locations"]["INSTITUTION"], locations),
        "location.unknown_context_share": share(t["locations"]["UNKNOWN_CONTEXT"], locations),
        "provision.act_conflict_share": share(checked["CONFLICT"], sum(checked.values())),
        "provision.implausible_article_share": share(
            sum(t["provision_implausible_article"].values()), t["provisions"]["all"]),
        "provision.point_missing_share": share(
            t["provisions"]["point_missing_in_graph"], t["provisions"]["all"]),
        "penalty.imprisonment_term_changed_share": share(t["imprisonment_term"]["changed"], terms),
        "penalty.conditional_flag_changed_share": share(changed, sum(t["conditional"].values())),
        "penalty.additional_share": share(sum(t["penalties_additional"].values()), penalties),
        "assertion.imposed_share": share(marks["IMPOSED"], sum(marks.values())),
    }


def manual_checks(files: dict[str, Path | None]) -> dict[str, dict]:
    return {name: {"status": "COMPLETED", "file": path.name, "result": read_json(path)}
            if path else {"status": "BLOCKED_HUMAN_REVIEW"} for name, path in files.items()}


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("indicators", "refinement", "statuses", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    checks = ("triples", "extraction", "retrieval", "refinement-check")
    for name in checks:
        parser.add_argument(f"--{name}", type=Path)
    args = parser.parse_args(argv)
    manual = manual_checks({n: getattr(args, n.replace("-", "_")) for n in checks})
    graph = graph_indicators(read_csv(args.indicators))
    rules = rule_indicators(read_json(args.refinement), read_json(args.statuses))
    write_json(args.out, {
        "created_at": utc_now(),
        "sources": [args.indicators.name, args.refinement.name, args.statuses.name],
        "graph": graph,
        "rules_note": "shares of values as read by the rules, not accuracy",
        "rules": rules, "manual_checks": manual})
    waiting = sum(m["status"] != "COMPLETED" for m in manual.values())
    print(f"graph: {len(graph)}; rules: {len(rules)}; manual checks waiting: {waiting}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
