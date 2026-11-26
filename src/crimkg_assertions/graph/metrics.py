"""Internal metrics of outcome and penalty assertions in CrimKG-RU.

Each metric is one fixed read-only Cypher query. The same queries are run before and after
contextual resolution, so that the two snapshots are directly comparable. Values that could
not be computed are reported as None, never as 0.

Usage:
    python -m crimkg_assertions.graph.metrics --uri bolt://127.0.0.1:17687 \
        --database casesv42test --out results/<date>_graph_metrics_v<version>.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Protocol

from crimkg_assertions.graph.readonly import assert_read_only
from crimkg_assertions.io_utils import console_utf8, utc_now, write_csv

# (metric, cypher) -> one value in column v
SCALARS: list[tuple[str, str]] = [
    ("cases", "MATCH (c:Case) RETURN count(c) AS v"),
    (
        "cases_with_text",
        "MATCH (c:Case) WHERE c.raw_text IS NOT NULL AND trim(c.raw_text) <> '' "
        "RETURN count(c) AS v",
    ),
    ("outcome_assertions", "MATCH (:Case)-[:HAS_OUTCOME]->(o:CaseOutcome) RETURN count(o) AS v"),
    ("penalty_assertions", "MATCH (:Case)-[:HAS_SENTENCE]->(s:Sentence) RETURN count(s) AS v"),
    ("cases_with_outcome", "MATCH (c:Case)-[:HAS_OUTCOME]->() RETURN count(DISTINCT c) AS v"),
    ("cases_with_penalty", "MATCH (c:Case)-[:HAS_SENTENCE]->() RETURN count(DISTINCT c) AS v"),
    (
        "cases_with_multiple_outcomes",
        "MATCH (c:Case)-[:HAS_OUTCOME]->(o) WITH c, count(o) AS k WHERE k > 1 "
        "RETURN count(c) AS v",
    ),
    (
        "penalties_per_case_with_penalty",
        "MATCH (c:Case)-[:HAS_SENTENCE]->(s) WITH c, count(s) AS k RETURN avg(toFloat(k)) AS v",
    ),
    (
        "main_outcome_assertions",
        "MATCH (o:CaseOutcome) WHERE o.primary_outcome = true RETURN count(o) AS v",
    ),
    (
        "main_penalty_assertions",
        "MATCH (s:Sentence) WHERE s.primary_sentence = true RETURN count(s) AS v",
    ),
]

# (metric, cypher) -> rows with columns dimension, v
DISTRIBUTIONS: list[tuple[str, str]] = [
    (
        "outcomes_by_type",
        "MATCH (o:CaseOutcome) RETURN o.outcome_type AS dimension, count(*) AS v ORDER BY v DESC",
    ),
    (
        "penalties_by_type",
        "MATCH (s:Sentence) RETURN s.penalty_type AS dimension, count(*) AS v ORDER BY v DESC",
    ),
    (
        "cases_by_number_of_penalties",
        "MATCH (c:Case)-[:HAS_SENTENCE]->(s) WITH c, count(s) AS k "
        "RETURN toString(k) AS dimension, count(c) AS v ORDER BY toInteger(dimension)",
    ),
]

FIELDS = ["metric", "dimension", "value", "status", "computed_at"]


class Graph(Protocol):
    def rows(self, cypher: str, **params: Any) -> list[dict]: ...


def compute(graph: Graph) -> list[dict]:
    computed_at = utc_now()
    out: list[dict] = []
    for metric, cypher in SCALARS:
        try:
            rows = graph.rows(cypher)
            value = rows[0]["v"] if rows else None
            status = "COMPLETED" if value is not None else "EMPTY"
        except Exception as exc:  # noqa: BLE001 - recorded, the run continues
            value, status = None, f"FAILED: {type(exc).__name__}"
        out.append(dict(metric=metric, dimension="", value=value, status=status,
                        computed_at=computed_at))
    for metric, cypher in DISTRIBUTIONS:
        try:
            rows = graph.rows(cypher)
        except Exception as exc:  # noqa: BLE001
            out.append(dict(metric=metric, dimension="", value=None,
                            status=f"FAILED: {type(exc).__name__}", computed_at=computed_at))
            continue
        for row in rows:
            out.append(dict(metric=metric, dimension=row["dimension"], value=row["v"],
                            status="COMPLETED", computed_at=computed_at))
    return out


def all_queries() -> list[str]:
    return [q for _, q in SCALARS] + [q for _, q in DISTRIBUTIONS]


def main(argv: list[str] | None = None) -> int:
    from crimkg_assertions.graph.readonly import ReadOnlyGraph

    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--uri", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    for q in all_queries():
        assert_read_only(q)
    with ReadOnlyGraph(args.uri, args.database, timeout_s=1800) as graph:
        rows = compute(graph)
    n = write_csv(args.out, FIELDS, rows)
    print(f"{n} rows -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
