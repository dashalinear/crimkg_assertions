"""Consistency rules of a filled annotation file."""

from crimkg_assertions.evaluation.gold import consistency


def _row(sample_id, status, **kw):
    row = {
        "sample_id": sample_id, "status": status, "part": "OPERATIVE", "value_correct": "YES",
        "final_penalty": "NA", "decision_type": "VERDICT", "instance": "FIRST",
        "review_outcome": "NA", "comment": "",
    }
    row.update(kw)
    return row


KEY = [{"sample_id": f"P{i}", "kind": "PENALTY" if i < 5 else "OUTCOME"} for i in range(8)]


def test_clean_rows_have_no_violations():
    labels = [
        _row("P0", "IMPOSED", final_penalty="YES"),
        _row("P1", "UPHELD", decision_type="RULING", instance="APPELLATE",
             review_outcome="UPHELD", part="DESCRIPTIVE"),
        _row("P2", "EXTRACTION_ERROR", value_correct="NA"),
        _row("P5", "IMPOSED"),
        _row("P6", "UNCLEAR", comment="no operative part"),
        _row("P7", ""),  # not labelled yet: not checked
    ]
    assert consistency(labels, KEY) == {}


def test_each_rule_is_reported_with_the_sample_id():
    labels = [
        _row("P0", "IMPOSED"),  # imposed penalty without YES/NO
        _row("P5", "IMPOSED", final_penalty="YES"),  # outcome with a final penalty
        _row("P2", "EXTRACTION_ERROR"),  # value_correct must be NA
        _row("P3", "UPHELD"),  # review status in a first-instance decision
        _row("P4", "NEGATED", instance="APPELLATE"),  # review outcome missing
        _row("P6", "UNCLEAR"),  # no comment
        _row("P7", "IMPOSED", part=""),
    ]
    rules = consistency(labels, KEY)
    assert rules["final_penalty_must_be_yes_or_no"] == ["P0"]
    assert rules["final_penalty_must_be_na"] == ["P5"]
    assert rules["value_correct_must_be_na"] == ["P2"]
    assert rules["review_status_in_first_instance"] == ["P3"]
    assert rules["review_outcome_missing_for_review_decision"] == ["P4"]
    assert rules["unclear_without_comment"] == ["P6"]
    assert rules["empty_part"] == ["P7"]
