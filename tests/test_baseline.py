"""Regression tests of the baseline pipeline on synthetic texts.

Tests named *_known_gap document current behaviour that motivates the thesis: the baseline
stores every mention as an assertion and never resolves its status. They protect against
silent changes of the baseline; they do not claim that the behaviour is correct.
"""

from crimkg_assertions.baseline import pipeline as bp

# Penalties ---------------------------------------------------------------------------


def test_years_and_months_converted_to_months():
    got = bp.extract_sentences("назначить наказание в виде лишения свободы сроком на 2 года")
    assert [(s["penalty_type"], s["term_months"]) for s in got] == [("IMPRISONMENT", 24)]
    got = bp.extract_sentences("лишения свободы на 1 год 6 месяцев")
    assert got[0]["term_months"] == 18


def test_fine_amount_in_roubles():
    got = bp.extract_sentences("назначить штраф в размере 15 000 рублей")
    assert [(s["penalty_type"], s["fine_rub"]) for s in got] == [("FINE", 15000)]


def test_conditional_flag_only_within_100_characters_after_mention():
    got = bp.extract_sentences("лишения свободы на 3 года условно с испытательным сроком 2 года")
    assert got[0]["suspended"] is True
    got = bp.extract_sentences("лишения свободы на 3 года. " + "x" * 150 + " условно")
    assert got[0]["suspended"] is False


def test_compulsory_labour_hours_not_converted_to_months():
    got = bp.extract_sentences("назначить обязательных работ на срок 200 часов")
    assert [(s["penalty_type"], s["term_months"]) for s in got] == [("COMPULSORY_LABOR", None)]


def test_several_episodes_give_several_penalties():
    text = "По эпизоду 1 назначить штраф 5000 рублей. По эпизоду 2 лишения свободы на 1 год."
    got = bp.extract_sentences(text)
    assert sorted(s["penalty_type"] for s in got) == ["FINE", "IMPRISONMENT"]


def test_offsets_point_to_raw_text():
    text = "Суд приговорил: назначить лишение свободы на 4 года."
    got = bp.extract_sentences(text)
    assert text[got[0]["char_start"]:got[0]["char_end"]] == got[0]["raw_text"]


def test_prosecutor_request_stored_as_penalty_known_gap():
    text = "Прокурор просил назначить наказание в виде лишения свободы на 2 года."
    got = bp.extract_sentences(text)
    assert len(got) == 1
    assert got[0]["sentence_scope"] == "DOCUMENT_MENTION"
    assert got[0]["primary_sentence"] is False


def test_negated_restriction_of_freedom_extracted_known_gap():
    got = bp.extract_sentences("лишения свободы на 2 года без ограничения свободы")
    assert "RESTRICTION_OF_FREEDOM" in {s["penalty_type"] for s in got}


# Outcomes ----------------------------------------------------------------------------


def test_conviction():
    got = bp.extract_case_outcome("Суд приговорил признать Петрова Ивана виновным")
    assert got["outcome_type"] == "CONVICTION"
    assert got["primary_outcome"] is False


def test_acquittal_takes_precedence_over_conviction():
    text = (
        "Суд приговорил: признать Иванова виновным по ч.1 ст.158 УК РФ, "
        "по ч.1 ст.119 УК РФ оправдать."
    )
    assert bp.extract_case_outcome(text)["outcome_type"] == "ACQUITTAL"


def test_only_one_outcome_per_text():
    text = "Уголовное дело прекратить. Признать Сидорова виновным."
    got = bp.extract_case_outcome(text)
    assert isinstance(got, dict)
    assert got["outcome_type"] == "TERMINATION"


def test_cancelled_lower_court_verdict_not_distinguished_known_gap():
    text = "Приговор, которым Иванов признан виновным, отменить. Уголовное дело прекратить."
    got = bp.extract_case_outcome(text)
    assert got["outcome_type"] == "TERMINATION"
    assert got["outcome_scope"] == "DOCUMENT_MENTION"


def test_upheld_verdict_has_no_outcome_known_gap():
    text = "Приговор оставить без изменения, апелляционную жалобу без удовлетворения."
    assert bp.extract_case_outcome(text) is None


def test_no_match_returns_none():
    assert bp.extract_case_outcome("Судебное заседание отложить.") is None


# Identifiers -------------------------------------------------------------------------


def test_stable_id_is_deterministic_and_order_sensitive():
    assert bp.stable_id("a", 1, None) == bp.stable_id("a", 1, None)
    assert bp.stable_id("a", "b") != bp.stable_id("b", "a")


def test_assertion_ids_depend_on_case_and_span():
    text = "назначить штраф в размере 15 000 рублей"
    items = bp.extract_sentences(text)
    first = bp.prepare_sentences("case-1", items)[0]["sentence_id"]
    other_case = bp.prepare_sentences("case-2", items)[0]["sentence_id"]
    assert first != other_case
    outcome = bp.prepare_outcome("case-1", bp.extract_case_outcome("признать Иванова виновным"))
    assert len(outcome["outcome_id"]) == 64
    assert bp.prepare_outcome("case-1", None) is None


def test_module_records_source_hash():
    assert len(bp.SOURCE_SHA256) == 64
