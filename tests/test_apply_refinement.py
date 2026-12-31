"""The accepted refinement rules on an artificial decision."""

from types import SimpleNamespace

from crimkg_assertions.experiments.apply_refinement import apply_to_document, summary
from crimkg_assertions.refine import values

TEXT = (
    "ПРИГОВОР. Ленинский районный суд г. Белгорода установил. Суд приговорил: "
    "назначить наказание в виде лишения свободы на срок 3 года 6 месяцев по "
    "ч. 2 ст. 158 УК РФ, руководствуясь ст. 307 УПК РФ."
)


def _at(part):
    start = TEXT.index(part)
    return start, start + len(part)


def test_layer_and_summary():
    evidence = {
        "MENTIONS_PROVISION": [("УК РФ|158|2|", *_at("ч. 2 ст. 158 УК РФ")),
                               ("УК РФ|307||", *_at("ст. 307")),
                               ("УК РФ|999||", *_at("ст. 307"))],
        "HAS_LOCATION": [("", *_at("Белгорода"))],
    }
    rows = apply_to_document("d1", TEXT, "суд", evidence)
    provisions = [(r["action"], r["reason"]) for r in rows if r["kind"] == "PROVISION"]
    assert provisions == [("KEEP", ""), ("EXCLUDE", "another_act_named"),
                          ("EXCLUDE", "no_such_article")]
    assert [r["action"] for r in rows if r["kind"] == "LOCATION"] == ["EXCLUDE"]
    out = summary(rows)
    assert out["provisions"]["before"] == 3
    assert out["provisions"]["after"] == 1
    assert out["locations"]["documents_after"] == 0


def test_value_of_the_graph_is_kept_when_the_term_has_no_months(monkeypatch):
    unread = SimpleNamespace(duration=SimpleNamespace(months=None))
    monkeypatch.setattr(values, "refine", lambda *a: unread)
    # the baseline does not match "лишения свободы на срок N"
    row = next(r for r in apply_to_document("d1", TEXT.replace("на срок ", "на "), "суд", {})
               if r["kind"] == "IMPRISONMENT_TERM")
    assert row["old"] is not None
    assert (row["new"], row["action"], row["reason"]) == (row["old"], "KEEP", "not_read")


def test_term_is_replaced_and_unread_term_is_kept():
    rows = [r for r in apply_to_document("d1", TEXT.replace("на срок ", "на "), "суд", {})
            if r["kind"] == "IMPRISONMENT_TERM"]
    assert [(r["old"], r["new"], r["action"]) for r in rows] == [(36, 42, "REPLACE")]
    kept = {**rows[0], "new": 36, "action": "KEEP", "reason": "not_read"}
    out = summary([kept])["imprisonment_terms"]
    assert out["replaced"] == 0
    assert out["not_read_kept_from_graph"] == 1
