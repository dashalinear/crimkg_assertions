"""The training answers follow the rules of the guidelines and cover every status."""

from pathlib import Path

from crimkg_assertions.annotation import tool, training
from crimkg_assertions.evaluation.gold import consistency
from crimkg_assertions.typology import ANNOTATION_FIELDS, DECISION_ORDER

ROWS = training.load(Path(__file__).resolve().parents[1] / training.EXAMPLES)


def test_answers_are_valid_and_consistent():
    labels = [{"sample_id": r["sample_id"], **r["answer"], "comment": ""} for r in ROWS]
    for row in labels:
        assert all(row[c] in allowed for c, allowed in ANNOTATION_FIELDS.items()), row
    assert consistency(labels, ROWS) == {}
    assert {r["answer"]["status"] for r in ROWS} == {str(s) for s in DECISION_ORDER}


def test_training_page_has_answers_and_real_samples_do_not(tmp_path):
    folder = tmp_path / "private" / "training"
    html = training.build(ROWS, folder).read_text(encoding="utf-8")
    assert ROWS[0]["why"] in html
    (folder / tool.ANSWERS).unlink()
    assert ROWS[0]["why"] not in tool.build(folder).read_text(encoding="utf-8")
