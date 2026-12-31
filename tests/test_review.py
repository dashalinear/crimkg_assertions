"""Manual checks: page export rules and metrics on artificial records."""

import json

import pytest

from crimkg_assertions.io_utils import read_csv
from crimkg_assertions.review import entities, quality, retrieval, triples
from crimkg_assertions.review.page import read_answers

TEXT = "Судья Иванов И.И. рассмотрел дело по ч. 2 ст. 158 УК РФ. Петрову назначен штраф."


def _triple(i, relation, size, status="METADATA_ASSERTION_NO_SPAN", start="", end=""):
    return {"sample_id": f"s{i}", "priority": f"{i:03d}", "relation": relation, "case_id": "d1",
            "evidence_status": status, "char_start": start, "char_end": end,
            "evidence": TEXT[start:end] if status == "MATCH_CODEPOINTS" else "",
            "subject_label": "case", "object_label": "x", "frame_size": size, "extractor": "e"}


def test_triples_prepare_needs_private_folder(tmp_path):
    with pytest.raises(SystemExit):
        triples.prepare([_triple(1, "HEARS", 10)], {"d1": {"text": TEXT}}, tmp_path / "open")


def test_triples_round_trip(tmp_path):
    folder = tmp_path / "private" / "t"
    rows = [_triple(1, "HEARS", 10), _triple(2, "HAS_SENTENCE", 30, "MATCH_CODEPOINTS", 74, 79)]
    assert triples.prepare(rows, {"d1": {"text": TEXT}}, folder) == 2
    ids = {r["relation"]: r["id"] for r in read_csv(folder / "key.csv")}
    shown = (folder / "docs" / f"{ids['HAS_SENTENCE']}.html").read_text(encoding="utf-8")
    assert "<mark" in shown
    with pytest.raises(SystemExit):
        triples.prepare(rows, {"d1": {"text": TEXT}}, folder)
    key = read_csv(folder / "key.csv")
    answers = folder / triples.ANSWERS
    answers.write_text(f"id,valid,stage,note\n{ids['HEARS']},YES,,\n"
                       f"{ids['HAS_SENTENCE']},NO,CONTEXT_RESOLUTION,\n", encoding="utf-8")
    result = triples.evaluate(key, read_answers(answers, key, triples.FIELDS))
    assert result["graph_precision_weighted"]["estimate"] == pytest.approx(0.25)
    assert result["errors_by_stage_weighted_share"] == {"CONTEXT_RESOLUTION": 1.0}
    answers.write_text("id,valid,stage,note\nT0001,MAYBE,,\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        read_answers(answers, key, triples.FIELDS)


def test_triples_without_answers_give_no_precision():
    key = [{"id": "T1", "relation": "HEARS", "frame_size": "10"}]
    result = triples.evaluate(key, {})
    assert result["relations"]["HEARS"]["precision"] is None
    assert "graph_precision_weighted" not in result


def test_retrieval_metrics():
    m = retrieval.query_metrics(["a", "b", "c"], {"b": 2, "c": 0, "z": 1})
    assert m["mrr"] == 0.5
    assert m["precision"] == 0.1
    assert m["recall_pooled"] == 0.5
    assert m["ndcg"] == pytest.approx((3 / 1.584963) / (3 + 1 / 1.584963), abs=1e-6)


def test_retrieval_uses_only_complete_queries():
    runs = {"bm25": {"q1": ["a", "b"], "q2": ["c"]}, "kg": {"q1": ["b", "a"]}}
    judged = {"q1": {"a": 0, "b": 2}, "q2": {}}
    result = retrieval.evaluate(runs, judged, {"q1": 2, "q2": 1}, {"q1": "t", "q2": "t"}, 50)
    assert result["queries_used"] == 1
    assert result["difference_from_baseline"]["kg"]["mrr"]["estimate"] == pytest.approx(0.5)


def _mark(kind, label, fragment, **extra):
    start = TEXT.index(fragment)
    return {"type": kind, "label": label, "start": start, "end": start + len(fragment), **extra}


def _pred(kind, label, fragment):
    start = TEXT.index(fragment)
    return {"entity_type": kind, "label": label, "evidence_text": fragment,
            "char_start": start, "char_end": start + len(fragment)}


def test_entities_metrics():
    gold = entities.gold_items({"marks": [
        _mark("Participation", "JUDGE", "Иванов И.И."),
        _mark("Participation", "DEFENDANT", "Петрову"),
        _mark("LegalProvision", "УК РФ", "ч. 2 ст. 158 УК РФ", article="158", part="2"),
        _mark("Sentence", "FINE", "штраф")]}, TEXT)
    predicted = entities.predicted_items({"entities": [
        _pred("Participation", "PROSECUTOR", "Иванов И.И."),
        _pred("LegalProvision", "УК РФ|158|2|", "ч. 2 ст. 158"),
        _pred("Court", "x", "дело"),
        _pred("Sentence", "IMPRISONMENT", "штраф")]})
    result = entities.evaluate([(gold, predicted)], resamples=20)
    assert result["entity"]["ALL"]["tp"] == 3
    assert result["entity"]["ALL"]["gold"] == 4
    assert result["relation"]["ALL"]["tp"] == 1
    assert result["relation"]["LegalProvision"]["f1"] == 1.0
    assert result["role_confusions_gold_to_predicted"] == {"JUDGE->PROSECUTOR": 1}


@pytest.mark.parametrize(("a", "b", "same"), [
    ("Петрова П.П.", "Петровым", True), ("Петров", "Иванов", False),
    ("ФИО1", "ФИО2", False), ("ФИО1", "ФИО1", True), ("Белгород", "г. Белгороде", True),
])
def test_names_are_compared_without_case_endings(a, b, same):
    x, y = (entities.value_of("Location", v, "")[0] for v in (a, b))
    assert entities.same_name(x, y) is same


def test_entities_page_has_no_predictions(tmp_path):
    folder = tmp_path / "private" / "g"
    doc = {"court": "c", "region": "r", "text": TEXT, "roles": ["HIDDEN"]}
    assert entities.prepare([{"document_id": "d1"}], {"d1": doc}, folder) == 1
    page = (folder / "annotate.html").read_text(encoding="utf-8")
    assert "HIDDEN" not in page
    data = json.loads(page.split("const D=")[1].split(',K="gold100-"')[0].replace("<\\/", "</"))
    assert data["rows"][0]["text"] == TEXT


def test_quality_keeps_manual_indicators_apart():
    row = {"value": "0.5", "support": "1", "denominator": "2", "status": "COMPLETED"}
    rows = [{**row, "metric": "coverage.x"}, {**row, "metric": "triple_precision.HEARS"},
            {**row, "metric": "coverage.y", "status": "BLOCKED_HUMAN_REVIEW", "value": ""}]
    assert set(quality.graph_indicators(rows)) == {"coverage.x"}
    assert quality.manual_checks({"triples": None}) == {
        "triples": {"status": "BLOCKED_HUMAN_REVIEW"}}


def test_page_order_mixes_strata_of_different_size(tmp_path):
    # a relation with a large frame has the smallest priorities after sampling
    rows = [{**_triple(i, "HEARS" if i < 50 else "HAS_TYPE", 10), "priority": f"{i:064x}"}
            for i in range(100)]
    triples.prepare(rows, {"d1": {"text": TEXT}}, tmp_path / "private" / "t")
    key = read_csv(tmp_path / "private" / "t" / "key.csv")
    assert 10 < sum(r["relation"] == "HEARS" for r in key[:50]) < 40
