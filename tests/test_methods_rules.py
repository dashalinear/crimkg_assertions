"""Rule-based methods on synthetic decisions written for the tests (no court text)."""

import pytest

from crimkg_assertions.assertions import extract_assertions
from crimkg_assertions.methods import lexicon
from crimkg_assertions.methods.context_rules import ContextRules, RuleConfig
from crimkg_assertions.methods.simple import BaselineMethod, OperativePartRule
from crimkg_assertions.structure import analyze
from crimkg_assertions.typology import NOT_MAIN, Status

VERDICT = (
    "ПРИГОВОР Именем Российской Федерации г. Энск Энский районный суд в составе судьи П., "
    "с участием государственного обвинителя Р., подсудимого А., ранее судимого: 12.03.2015 "
    "Энским районным судом по ч. 1 ст. 158 УК РФ к обязательных работ на срок 200 часов; "
    "установил: А. совершил кражу. Государственный обвинитель просил назначить наказание "
    "в виде лишения свободы на 3 года. Санкция статьи предусматривает наказание в виде "
    "исправительных работ. Оснований для назначения дополнительного наказания в виде "
    "ограничения свободы суд не усматривает. приговорил: Признать А. виновным по п. «а» "
    "ч. 2 ст. 158 УК РФ и назначить наказание в виде лишения свободы на 1 год, по ч. 1 "
    "ст. 161 УК РФ в виде лишения свободы на 2 года. На основании ч. 2 ст. 69 УК РФ "
    "окончательно назначить лишение свободы на 2 года 6 месяцев без штрафа и без "
    "ограничения свободы."
)
APPEAL_MODIFIED = (
    "Судья П. Дело № 22-1 АПЕЛЛЯЦИОННОЕ ОПРЕДЕЛЕНИЕ г. Энск Судебная коллегия, рассмотрев "
    "жалобу на приговор Энского районного суда, которым А., ранее судимый 12.03.2015 к "
    "исправительных работ на 1 год, осужден по ч. 2 ст. 158 УК РФ к лишения свободы на 2 "
    "года, установила: В апелляционной жалобе осужденный просит назначить штраф в размере "
    "10 000 рублей. определила: приговор Энского районного суда г. Энска от 1 марта 2020 "
    "года в отношении А. изменить: смягчить наказание, назначить лишение свободы на 1 год. "
    "В остальной части приговор оставить без изменения."
)
APPEAL_UPHELD = (
    "Судья П. Дело № 22-2 АПЕЛЛЯЦИОННОЕ ПОСТАНОВЛЕНИЕ г. Энск Суд апелляционной инстанции, "
    "рассмотрев жалобу на приговор, которым Б. осужден к лишения свободы на 3 года, "
    "установил: приговор является законным. постановил: приговор Энского районного суда в "
    "отношении Б. оставить без изменения, жалобу без удовлетворения."
)
APPEAL_REVERSED = APPEAL_UPHELD.replace(
    "оставить без изменения, жалобу без удовлетворения",
    "отменить, уголовное дело передать на новое судебное разбирательство",
)
EXECUTION_ORDER = (
    "ПОСТАНОВЛЕНИЕ г. Энск Энский районный суд, рассмотрев представление начальника "
    "инспекции в отношении В., осужденного приговором от 01.02.2020 к исправительных работ "
    "на срок 1 год, установил: В. уклоняется от отбывания наказания. Назначен штраф в "
    "размере 500 рублей по ст. 20.21 КоАП РФ. постановил: представление удовлетворить, "
    "заменить В. неотбытую часть наказания в виде исправительных работ на лишение свободы "
    "на 2 месяца."
)


def resolve(text, court, method=None):
    structure = analyze(text, court)
    assertions = extract_assertions("doc", text)
    predictions = (method or ContextRules()).predict(text, structure, assertions)
    return [
        (a.value_type, text[a.char_start : a.char_end], p)
        for a, p in zip(assertions, predictions, strict=True)
    ]


def statuses(text, court, method=None):
    return [(kind, p.status) for kind, _, p in resolve(text, court, method)]


def test_first_instance_verdict():
    got = statuses(VERDICT, "Энский районный суд")
    assert got == [
        ("COMPULSORY_LABOR", Status.PRIOR_CONVICTION),
        ("IMPRISONMENT", Status.PARTY_POSITION),
        ("CORRECTIONAL_LABOR", Status.STATUTORY_NORM),
        ("RESTRICTION_OF_FREEDOM", Status.NEGATED),
        ("IMPRISONMENT", Status.IMPOSED),
        ("IMPRISONMENT", Status.IMPOSED),
        ("IMPRISONMENT", Status.IMPOSED),
        ("RESTRICTION_OF_FREEDOM", Status.NEGATED),
    ]


def test_final_penalty_is_the_aggregated_one():
    imposed = [
        (span, p.final)
        for _, span, p in resolve(VERDICT, "Энский районный суд")
        if p.status == Status.IMPOSED
    ]
    assert [final for _, final in imposed] == [False, False, True]
    assert imposed[-1][0].startswith("лишение свободы на 2")


def test_final_flags_for_statuses_of_another_method():
    structure = analyze(VERDICT, "Энский районный суд")
    assertions = extract_assertions("doc", VERDICT)
    rules = ContextRules()
    own = rules.predict(VERDICT, structure, assertions)
    flags = rules.final_flags(VERDICT, structure, assertions, [p.status for p in own])
    assert flags == [p.final for p in own]
    none_imposed = rules.final_flags(VERDICT, structure, assertions,
                                     [Status.UPHELD] * len(assertions))
    assert none_imposed == [None] * len(assertions)


def test_scenario_rows_take_statuses_of_another_method():
    from crimkg_assertions.experiments.scenarios import with_predictions

    rows = [{"assertion_id": "a", "context_rules": "IMPOSED", "final": "True"}]
    got = with_predictions(rows, [{"assertion_id": "a", "encoder": "UPHELD",
                                   "encoder_final": ""}])
    assert got == [{"assertion_id": "a", "context_rules": "UPHELD", "final": ""}]
    with pytest.raises(ValueError):
        with_predictions(rows, [])


def test_single_imposed_penalty_is_final():
    text = "ПРИГОВОР суд установил: вина доказана. приговорил: назначить штраф 5000 рублей."
    (_, _, prediction), = resolve(text, "Энский районный суд")
    assert (prediction.status, prediction.final) == (Status.IMPOSED, True)


def test_appeal_that_modifies_the_penalty():
    got = statuses(APPEAL_MODIFIED, "Энский областной суд")
    assert got == [
        ("CORRECTIONAL_LABOR", Status.PRIOR_CONVICTION),
        ("IMPRISONMENT", Status.MODIFIED_OR_REVERSED),
        ("FINE", Status.PARTY_POSITION),
        ("IMPRISONMENT", Status.IMPOSED),
    ]


def test_trigger_does_not_cross_into_operative_part():
    # "просит" stands in the descriptive part; the operative part opens with a lower-case
    # marker, so only the border of the part separates the two sentences.
    last = resolve(APPEAL_MODIFIED, "Энский областной суд")[-1][2]
    assert last.rule == "default:review_operative_imposes"


def test_appeal_that_upholds_and_reverses():
    assert statuses(APPEAL_UPHELD, "Энский областной суд") == [("IMPRISONMENT", Status.UPHELD)]
    assert statuses(APPEAL_REVERSED, "Энский областной суд") == [
        ("IMPRISONMENT", Status.MODIFIED_OR_REVERSED)
    ]


def test_execution_stage_order():
    got = statuses(EXECUTION_ORDER, "Энский районный суд")
    assert got == [
        ("CORRECTIONAL_LABOR", Status.EXECUTED_SENTENCE),
        ("FINE", Status.EXTRACTION_ERROR),
        ("CORRECTIONAL_LABOR", Status.EXECUTED_SENTENCE),
        ("IMPRISONMENT", Status.IMPOSED),
    ]


@pytest.mark.parametrize(
    ("fragment", "expected"),
    [
        ("назначить судебный штраф в размере 20 000 рублей", Status.EXTRACTION_ERROR),
        ("назначить лишение свободы на 2 года без ограничения свободы", Status.NEGATED),
        ("считает возможным не назначать наказание в виде ограничения свободы", Status.NEGATED),
        ("наказание в виде обязательных работ не назначается лицам", Status.STATUTORY_NORM),
        ("назначить наказание в виде исправительных работ", Status.IMPOSED),
    ],
)
def test_single_triggers_in_operative_part(fragment, expected):
    text = f"ПРИГОВОР суд установил: вина доказана. приговорил: {fragment}."
    got = resolve(text, "Энский районный суд")
    assert got[-1][2].status == expected


def test_criminal_record_scope_ends_at_the_current_conviction():
    text = (
        "АПЕЛЛЯЦИОННОЕ ОПРЕДЕЛЕНИЕ коллегия рассмотрела жалобу на приговор, которым Г., "
        "ранее судимый к лишения свободы на 1 год, осужден по ст. 158 УК РФ к лишения "
        "свободы на 4 года, установила: доводы несостоятельны. определила: приговор "
        "оставить без изменения."
    )
    assert [s for _, s in statuses(text, "Энский областной суд")] == [
        Status.PRIOR_CONVICTION,
        Status.UPHELD,
    ]
    config = RuleConfig(use_termination=False)
    without = [s for _, s in statuses(text, "Энский областной суд", ContextRules(config))]
    assert without == [Status.PRIOR_CONVICTION, Status.PRIOR_CONVICTION]


def test_ablation_switches():
    court = "Энский районный суд"
    no_triggers = statuses(VERDICT, court, ContextRules(RuleConfig(use_triggers=False)))
    assert no_triggers[0] == ("COMPULSORY_LABOR", Status.PRIOR_CONVICTION)  # introductory part
    assert no_triggers[-1] == ("RESTRICTION_OF_FREEDOM", Status.IMPOSED)
    no_negation = RuleConfig(disabled_statuses=frozenset({Status.NEGATED.value}))
    assert statuses(VERDICT, court, ContextRules(no_negation))[-1][1] == Status.IMPOSED
    no_structure = statuses(APPEAL_UPHELD, "", ContextRules(RuleConfig(use_structure=False)))
    assert no_structure == [("IMPRISONMENT", Status.IMPOSED)]
    assert ContextRules(no_negation).name == "context_rules[no_negated_triggers]"
    assert ContextRules().name == "context_rules"


def test_baseline_and_operative_rule():
    court = "Энский районный суд"
    assert {s for _, s in statuses(VERDICT, court, BaselineMethod())} == {Status.IMPOSED}
    got = [s for _, s in statuses(VERDICT, court, OperativePartRule())]
    assert got == [NOT_MAIN] * 4 + [Status.IMPOSED] * 4


def test_lexicon_is_consistent():
    names = [t.name for t in lexicon.TRIGGERS]
    assert len(names) == len(set(names))
    assert {str(t.status) for t in lexicon.TRIGGERS} <= {str(s) for s in lexicon.PRIORITY}
    assert lexicon.EXECUTION_TRIGGERS <= set(names)
    exported = lexicon.export()
    assert len(exported) == len(names) and all(row["pattern"] for row in exported)
