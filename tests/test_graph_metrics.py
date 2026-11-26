from crimkg_assertions.graph import metrics
from crimkg_assertions.graph.readonly import assert_read_only


class FakeGraph:
    """Answers each query with canned rows; one query fails."""

    def rows(self, cypher):
        if "primary_sentence" in cypher:
            raise RuntimeError("timeout")
        if "dimension" in cypher:
            return [{"dimension": "IMPRISONMENT", "v": 7}, {"dimension": "FINE", "v": 3}]
        if "avg(" in cypher:
            return [{"v": None}]
        return [{"v": 10}]


def test_all_queries_are_read_only():
    for q in metrics.all_queries():
        assert_read_only(q)


def test_metric_names_are_unique():
    names = [m for m, _ in metrics.SCALARS + metrics.DISTRIBUTIONS]
    assert len(names) == len(set(names))


def test_compute_reports_failures_and_empty_values_without_zero():
    rows = metrics.compute(FakeGraph())
    by_metric = {}
    for r in rows:
        by_metric.setdefault(r["metric"], []).append(r)
    assert by_metric["cases"][0]["value"] == 10
    failed = by_metric["main_penalty_assertions"][0]
    assert failed["value"] is None and failed["status"].startswith("FAILED")
    empty = by_metric["penalties_per_case_with_penalty"][0]
    assert empty["value"] is None and empty["status"] == "EMPTY"
    assert {r["dimension"] for r in by_metric["penalties_by_type"]} == {"IMPRISONMENT", "FINE"}
    assert set(rows[0]) == set(metrics.FIELDS)
