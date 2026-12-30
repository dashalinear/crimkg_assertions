import pytest

from crimkg_assertions.experiments.gold_stats import compute


def row(status, pool, h="FIRST", gold=""):
    return {"gold_status": status, "pool": pool, "h_instance": h, "gold_instance": gold}


def test_counts_add_up_and_annotated_instance_wins():
    report = compute([
        row("IMPOSED", "dev"), row("IMPOSED", "test"), row("UPHELD", "test", "APPELLATE"),
        row("UNCLEAR", "heldout", "FIRST", "APPELLATE"),
    ])
    assert report["totals"]["total"] == report["assertions"] == 4
    assert report["statuses"]["IMPOSED"]["total"] == 2
    assert report["statuses"]["UPHELD"]["test:review"] == 1
    assert report["statuses"]["UNCLEAR"]["heldout:review"] == 1
    assert report["instance_from_heuristic"] == 3


def test_missing_or_unknown_labels_are_rejected():
    with pytest.raises(ValueError):
        compute([row("", "dev")])
    with pytest.raises(ValueError):
        compute([row("SOMETHING", "dev")])
