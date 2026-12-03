import json

from crimkg_assertions import corpus
from crimkg_assertions.textutil import clause_bounds, normalise, sentence_bounds, split_sentences


def test_normalise_keeps_length():
    text = "Осуждён Ёлкин"
    assert normalise(text) == "осужден елкин"
    assert len(normalise(text)) == len(text)


def test_abbreviations_and_initials_do_not_end_a_sentence():
    text = "Осужден по ч. 2 ст. 158 УК РФ к штрафу. Приговор обжалован А. Б. Ивановым в г. Энске."
    bounds = split_sentences(text)
    assert [text[lo:hi] for lo, hi in bounds] == [
        "Осужден по ч. 2 ст. 158 УК РФ к штрафу.",
        "Приговор обжалован А. Б. Ивановым в г. Энске.",
    ]


def test_sentence_and_clause_bounds_around_a_span():
    text = "Первое предложение. Судим к штрафу; осужден к лишению свободы. Третье."
    start = text.index("лишению")
    lo, hi = sentence_bounds(text, start, start + 7)
    assert text[lo:hi] == "Судим к штрафу; осужден к лишению свободы."
    clo, chi = clause_bounds(text, start, start + 7, lo, hi)
    assert text[clo:chi] == " осужден к лишению свободы."


def test_parse_case_type():
    assert corpus.parse_case_type("Статья 158 Часть 2 п. в") == ("158", "2")
    assert corpus.parse_case_type("Статья 158 Часть 2 п.в") == ("158", "2")
    assert corpus.parse_case_type("Статья 264.1") == ("264.1", "")
    assert corpus.parse_case_type("УПК РФ: Статья 125") is None


def test_fractions_are_nested_and_deterministic():
    ids = [f"doc{i}" for i in range(2000)]
    small = {i for i in ids if corpus.in_fraction(i, 0.1)}
    large = {i for i in ids if corpus.in_fraction(i, 0.5)}
    assert small <= large
    assert 120 < len(small) < 280 and 900 < len(large) < 1100
    assert all(corpus.in_fraction(i, 1.0) for i in ids)


def test_iter_documents(tmp_path):
    path = tmp_path / "corpus.jsonl"
    rows = [
        {"doc_id": "a", "region": "R", "court": "C", "case_number": "1-1/2020",
         "case_types": ["Статья 228 Часть 2"], "text": "текст"},
        {"doc_id": "b", "region": "R", "court": "C", "case_number": "1-1/2020",
         "case_types": [], "text": "текст"},
    ]
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    docs = list(corpus.iter_documents(path))
    assert [d.doc_id for d in docs] == ["a", "b"]
    assert docs[0].article_parts == (("228", "2"),)
    assert docs[0].group == docs[1].group  # one court case, two decisions
    assert [d.doc_id for d in corpus.iter_documents(path, doc_ids={"b"})] == ["b"]


def test_registration_year_of_a_case_number():
    from crimkg_assertions.corpus import registration_year

    assert registration_year("1-23/2015") == 2015
    assert registration_year("22-4567/13") == 2013
    assert registration_year("22К-12/2011 (22К-345/2010;)") == 2011
    assert registration_year("без номера") is None
