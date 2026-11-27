import pytest

from crimkg_assertions import structure as st

VERDICT_TEXT = (
    "ПРИГОВОР Именем Российской Федерации. Районный суд в составе судьи Иванова, "
    "рассмотрев уголовное дело в отношении Петрова, УСТАНОВИЛ: Петров совершил кражу. "
    "Прокурор просил назначить лишение свободы на 3 года. "
    "ПРИГОВОРИЛ: признать Петрова виновным и назначить лишение свободы на 2 года."
)

APPEAL_TEXT = (
    "АПЕЛЛЯЦИОННОЕ ОПРЕДЕЛЕНИЕ. Судебная коллегия по уголовным делам областного суда "
    "у с т а н о в и л а: приговором районного суда Сидоров осужден к лишению свободы "
    "на 4 года. Суд первой инстанции обоснованно постановил приговор. "
    "о п р е д е л и л а: приговор оставить без изменения."
)


def test_verdict_parts():
    s = st.analyze(VERDICT_TEXT)
    assert s.decision_type == st.VERDICT
    assert s.instance == st.FIRST
    assert s.part_of(5) == st.INTRODUCTORY
    assert s.part_of(VERDICT_TEXT.index("Прокурор просил")) == st.DESCRIPTIVE
    assert s.part_of(VERDICT_TEXT.index("на 2 года")) == st.OPERATIVE


def test_appellate_ruling_with_spaced_feminine_markers():
    s = st.analyze(APPEAL_TEXT)
    assert s.decision_type == st.RULING
    assert s.instance == st.APPELLATE
    assert s.part_of(APPEAL_TEXT.index("на 4 года")) == st.DESCRIPTIVE
    assert s.part_of(APPEAL_TEXT.index("оставить без изменения")) == st.OPERATIVE


def test_verb_inside_sentence_is_not_a_marker():
    text = "Суд первой инстанции постановил взыскать издержки и определил порядок исполнения."
    s = st.analyze(text)
    assert s.decision_type == st.UNKNOWN
    assert s.operative_start is None
    assert s.part_of(10) is None


def test_last_marker_wins():
    text = (
        "ПОСТАНОВЛЕНИЕ. Суд УСТАНОВИЛ: приговором суд ПРИГОВОРИЛ: назначить штраф. "
        "Осужденный ходатайствует об условно-досрочном освобождении. "
        "ПОСТАНОВИЛ: ходатайство удовлетворить."
    )
    s = st.analyze(text)
    assert s.decision_type == st.ORDER
    assert s.operative_start == text.rindex("ПОСТАНОВИЛ:")


@pytest.mark.parametrize(
    "marker",
    ["ПОСТАНОВИЛ:", "ПОСТАНОВИЛ", "постановил:", "Постановил:", "П О С Т А Н О В И Л :",
     "п о с т а н о в и л", "ПОСТАНОВИЛА:", "ПОСТАНОВИЛИ:"],
)
def test_marker_forms(marker):
    text = f"Суд, рассмотрев материалы, {marker} ходатайство удовлетворить."
    assert st.find_operative_marker(text) == (st.ORDER, text.index(marker))


def test_marker_not_matched_inside_longer_word():
    assert st.find_operative_marker("ПОСТАНОВИЛСЯ ОПРЕДЕЛИЛОСЬ") is None


def test_descriptive_part_unknown_without_operative_marker():
    text = "Суд УСТАНОВИЛ: Иванов совершил кражу. Текст обрывается."
    s = st.analyze(text)
    assert s.part_of(3) == st.INTRODUCTORY
    assert s.part_of(len(text) - 5) is None


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("КАССАЦИОННОЕ ОПРЕДЕЛЕНИЕ судебная коллегия", st.CASSATION),
        ("ПОСТАНОВЛЕНИЕ президиума областного суда", st.SUPERVISORY),
        ("Суд апелляционной инстанции в составе", st.APPELLATE),
        ("ПРИГОВОР Именем Российской Федерации", st.FIRST),
    ],
)
def test_instance_from_header(header, expected):
    assert st.detect_instance(header + " " + "текст " * 300) == expected


def test_instance_words_outside_header_are_ignored():
    text = "ПРИГОВОР " + "текст " * 200 + "может быть обжалован в апелляционном порядке"
    assert st.detect_instance(text) == st.FIRST
