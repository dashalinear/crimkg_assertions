"""Refinement rules on artificial phrases."""

import pytest

from crimkg_assertions import structure
from crimkg_assertions.refine import location, provision, stage, values
from crimkg_assertions.textutil import normalise


def span(text, part):
    start = text.index(part)
    return start, start + len(part)


@pytest.mark.parametrize("text, noun, shown", [
    ("в виде лишения свободы на 6 месяцев.", "лишения свободы", "6 months"),
    ("в виде лишения свободы сроком на 3 (три) года 6 (шесть) месяцев.", "лишения свободы",
     "42 months"),
    ("лишения свободы на срок два года.", "лишения свободы", "24 months"),
    ("в виде 200 (двухсот) часов обязательных работ.", "обязательных работ", "200 hours"),
    ("ограничения свободы на 1 год и 3 месяца.", "ограничения свободы", "15 months"),
    ("исправительных работ на 1 год 2 месяца 5 дней", "исправительных работ", "14 months 5 days"),
])
def test_duration(text, noun, shown):
    assert values.find_duration(normalise(text), text.index(noun)).show() == shown


def test_duration_is_none_when_not_stated():
    text = "наказание в виде ограничения свободы не назначать"
    assert values.find_duration(normalise(text), text.index("ограничения")) is None


def refined(text, part, kind="IMPRISONMENT"):
    return values.refine(text, kind, *span(text, part))


def test_conditional_sentence_and_parole():
    text = "Назначить лишения свободы на 2 года. Наказание считать условным с испытательным сроком."
    assert refined(text, "лишения свободы на 2 года").conditional
    parole = "Отбывает лишения свободы на 2 года, просит об условно-досрочном освобождении."
    assert not refined(parole, "лишения свободы на 2 года").conditional
    adverb = "лишения свободы на 2 года, освобожден условно-досрочно."
    assert not refined(adverb, "лишения свободы на 2 года").conditional


def test_conditional_does_not_cross_another_penalty():
    text = "Назначить лишения свободы на 2 года, назначить лишения свободы на 1 год условно."
    assert not refined(text, "лишения свободы на 2 года").conditional
    assert refined(text, "лишения свободы на 1 год").conditional


def test_additional_penalty():
    text = "Назначить лишения свободы на 3 года со штрафом в размере 5000 рублей."
    assert refined(text, "штрафом в размере 5000 рублей", "FINE").role == values.ADDITIONAL
    main = "Назначить наказание в виде штрафа в размере 5000 рублей."
    assert refined(main, "штрафа в размере 5000 рублей", "FINE").role == values.MAIN


def test_missed_additional_penalties():
    text = "лишения свободы с ограничением свободы и лишением права управлять автомобилем"
    assert [m[0] for m in values.missed_additional(text)] == [
        "RESTRICTION_OF_FREEDOM", "DEPRIVATION_OF_RIGHT"]


@pytest.mark.parametrize("text, court, expected", [
    ("ПРИГОВОР суд УСТАНОВИЛ: ... ПРИГОВОРИЛ: признать", "районный суд", stage.TRIAL),
    ("АПЕЛЛЯЦИОННОЕ ОПРЕДЕЛЕНИЕ ... ОПРЕДЕЛИЛА: оставить", "областной суд", stage.APPEAL),
    ("Постановление об условно-досрочном освобождении ... ПОСТАНОВИЛ: отказать", "районный суд",
     stage.EXECUTION),
    ("Постановление об избрании меры пресечения ... ПОСТАНОВИЛ: избрать", "районный суд",
     stage.PRETRIAL),
    ("Постановление ... ПОСТАНОВИЛ: прекратить", "районный суд", stage.FIRST_OTHER),
    ("Постановление ... ПОСТАНОВИЛ: изменить", "областной суд", stage.REVIEW_UNSPECIFIED),
    ("Текст без маркеров", "районный суд", stage.UNDETERMINED),
])
def test_stage(text, court, expected):
    assert stage.detect_stage(text, structure.analyze(text, court)) == expected


@pytest.mark.parametrize("text, part, expected", [
    ("с участием прокурора Энского района", "Энского района", location.INSTITUTION),
    ("судья Энского районного суда города Энска", "города Энска", location.INSTITUTION),
    ("Энский районный суд рассмотрел", "Энский", location.INSTITUTION),
    ("уроженца города Энска, гражданина РФ", "города Энска", location.BIRTHPLACE),
    ("проживающего по адресу: город Энск", "город Энск", location.RESIDENCE),
    ("уроженца села Энское, проживающего в городе Энске", "городе Энске", location.RESIDENCE),
    ("находясь в городе Энске, похитил", "городе Энске", location.EVENT_PLACE),
    ("город Энск 12 мая 2015 года", "город Энск", location.COURT_SEAT),
    ("поставка в город Энск", "город Энск", location.UNKNOWN_CONTEXT),
])
def test_location_role(text, part, expected):
    assert location.location_role(text, *span(text, part)) == expected


def test_act_after_a_list_of_articles():
    text = "руководствуясь ст. 307, 308 и 309 УПК РФ, суд"
    assert provision.check_act(text, *span(text, "ст. 307"), "УК РФ") == provision.CONFLICT
    assert provision.check_act(text, *span(text, "ст. 307"), "УПК РФ") == provision.AGREES


def test_act_is_not_taken_from_the_next_phrase():
    text = "по ст. 158, руководствуясь УПК РФ"
    assert provision.check_act(text, *span(text, "ст. 158"), "УК РФ") == provision.NOT_DECLARED


def test_act_inside_the_reference_and_other_codes():
    text = "в силу ст. 175 УИК РФ и ст. 79 УК РФ"
    assert provision.check_act(text, *span(text, "ст. 175"), "УК РФ") == provision.CONFLICT
    assert provision.check_act(text, *span(text, "ст. 79 УК РФ"), "УК РФ") == provision.AGREES


@pytest.mark.parametrize("act, article, ok", [
    ("УК РФ", "158", True), ("УК РФ", "389.20", False), ("УПК РФ", "389.20", True),
    ("УК РФ", "228.1", True), ("КоАП РФ", "158", False), ("КоАП РФ", "7.27", True),
])
def test_plausible(act, article, ok):
    assert provision.plausible(act, article) is ok


@pytest.mark.parametrize("act, article, expected", [
    ("УПК РФ", "38913", "389.13"), ("УПК РФ", "3899", "389.9"), ("УК РФ", "2281", "228.1"),
    ("УПК РФ", "38999", None), ("УК РФ", "1064", None), ("УК РФ", "228", None),
    ("УПК РФ", "389.13", None),
])
def test_repair_article(act, article, expected):
    assert provision.repair_article(act, article) == expected


def test_points_and_subpoint():
    text = "по п. «а», «в» и «г» ч. 2 ст. 158 УК РФ"
    assert provision.points(text, *span(text, "ч. 2 ст. 158 УК РФ")) == ["а", "в", "г"]
    one = "по п. «б» ч. 2 ст. 158 УК РФ"
    assert provision.points(one, *span(one, "п. «б» ч. 2 ст. 158 УК РФ")) == ["б"]
    assert provision.points("по ч. 2 ст. 158", 3, 15) == []
    sub = "подп. «а» п. 2 ст. 10"
    assert provision.subpoint(sub, *span(sub, "п. 2 ст. 10")) == "а"


def test_corpus_run_and_check_sample(tmp_path):
    import json

    from crimkg_assertions.experiments import refine_corpus
    from crimkg_assertions.refine import sample

    text = ("ПРИГОВОР город Энск 12 мая 2015 года Энский районный суд УСТАНОВИЛ: кража. "
            "ПРИГОВОРИЛ: назначить лишения свободы на 6 месяцев, ст. 307, 308 УПК РФ.")
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(json.dumps({"doc_id": "d1", "court": "Энский районный суд", "text": text},
                                 ensure_ascii=False) + "\n", encoding="utf-8")
    s, e = span(text, "ст. 307")
    evidence = tmp_path / "evidence.jsonl"
    evidence.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [
        {"case_id": "d1", "kind": "MENTIONS_PROVISION", "target_id": "УК РФ|307||", "start": s,
         "end": e},
        {"case_id": "d1", "kind": "PARTICIPATION", "target_id": "x", "start": 0, "end": 1},
        {"case_id": "d1", "kind": "HAS_LOCATION", "target_id": "y", "start": -1, "end": -1},
    ]), encoding="utf-8")
    out, folder = tmp_path / "report.json", tmp_path / "private" / "check"
    assert refine_corpus.main(["--corpus", str(corpus), "--evidence", str(evidence), "--out",
                               str(out), "--sample", str(folder), "--workers", "1"]) == 0
    tables = json.loads(out.read_text(encoding="utf-8"))["tables"]
    assert tables["participations_by_stage"] == {"TRIAL": 1}
    assert tables["imprisonment_term"] == {"changed": 1}
    assert tables["provision_act_conflict"] == {"УК РФ->УПК РФ": 1}
    assert tables["locations"] == {"NO_OFFSETS": 1}
    page = (folder / "check.html").read_text(encoding="utf-8")
    assert "/*DATA*/" not in page and "CONFLICT" not in page
    with pytest.raises(SystemExit):
        sample.check_folder(folder)
    with pytest.raises(SystemExit):
        sample.check_folder(tmp_path / "public")


def test_evaluation_of_the_check_sample():
    from crimkg_assertions.refine import sample

    key = [
        {"check_id": "R1", "task": "stage", "stratum": "TRIAL", "rule": "TRIAL"},
        {"check_id": "R2", "task": "provision", "stratum": "flagged", "rule": "CONFLICT"},
        {"check_id": "R3", "task": "penalty", "stratum": "changed", "rule": "x",
         "shown": "FINE; term not stated; not conditional; MAIN"},
        {"check_id": "R4", "task": "penalty", "stratum": "changed", "rule": "x",
         "shown": "FINE; term not stated; not conditional; MAIN"},
    ]
    result = sample.evaluate(key, {"R1": "APPEAL", "R2": "NO", "R3": "YES", "R4": "UNCLEAR"})
    assert result["stage"]["strata"]["TRIAL"]["share"] == 0
    assert result["provision"]["strata"]["flagged"]["share"] == 1
    assert result["penalty"]["checked"] == 1 and result["penalty"]["unclear"] == 1
    assert result["penalty"]["types"] == {"FINE:not_conditional:changed": {"n": 1, "right": 1}}
