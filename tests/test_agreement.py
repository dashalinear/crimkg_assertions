import pytest

from crimkg_assertions.evaluation.agreement import agreement, cohen_kappa


def test_kappa_textbook_example():
    # 50 items: both "yes" 20, both "no" 15, a-yes/b-no 5, a-no/b-yes 10.
    pairs = [("y", "y")] * 20 + [("n", "n")] * 15 + [("y", "n")] * 5 + [("n", "y")] * 10
    kappa, observed, expected = cohen_kappa(pairs)
    assert observed == pytest.approx(0.70)
    assert expected == pytest.approx(0.50)
    assert kappa == pytest.approx(0.40)


def test_perfect_agreement_with_several_labels():
    pairs = [("IMPOSED", "IMPOSED"), ("UPHELD", "UPHELD"), ("PARTY_POSITION", "PARTY_POSITION")]
    assert cohen_kappa(pairs)[0] == pytest.approx(1.0)


def test_kappa_undefined_for_single_label():
    kappa, observed, expected = cohen_kappa([("IMPOSED", "IMPOSED")] * 4)
    assert kappa is None
    assert observed == 1.0
    assert expected == 1.0


def test_agreement_reports_unmatched_assertions():
    a = {"s1": "IMPOSED", "s2": "UPHELD", "s3": "IMPOSED"}
    b = {"s1": "IMPOSED", "s2": "MODIFIED_OR_REVERSED", "s4": "IMPOSED"}
    res = agreement(a, b)
    assert res.n == 2
    assert res.only_a == ("s3",)
    assert res.only_b == ("s4",)
    assert res.confusion[("UPHELD", "MODIFIED_OR_REVERSED")] == 1
    assert res.observed == pytest.approx(0.5)


def test_agreement_without_overlap():
    res = agreement({"s1": "IMPOSED"}, {"s2": "IMPOSED"})
    assert res.n == 0
    assert res.kappa is None
    assert res.note


def test_agreement_report_with_intervals():
    from crimkg_assertions.experiments.agreement_report import report

    first = {"a": "IMPOSED", "b": "NEGATED", "c": "UPHELD", "d": "IMPOSED"}
    second = {"a": "IMPOSED", "b": "NEGATED", "c": "MODIFIED_OR_REVERSED", "d": "IMPOSED",
              "e": "NEGATED"}
    docs = {"a": "1", "b": "2", "c": "3", "d": "4", "e": "5"}
    out = report(first, second, docs, n=50)
    assert out["n"] == 4
    assert out["binary_imposed"]["kappa"] == 1.0
    assert out["status"]["observed"] == 0.75
    assert out["coarse"]["observed"] == 1.0
    assert out["disagreements"] == {"UPHELD | MODIFIED_OR_REVERSED": 1}
