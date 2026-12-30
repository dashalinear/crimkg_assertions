"""Value of a penalty: duration, unit, conditional sentence, main or additional penalty.

The baseline reads the number after "лишения свободы на" as years even if it is followed by
"месяцев", stores no duration for the other penalties, and searches for the word "условно" in
a fixed window, so that parole ("условно-досрочное освобождение") counts as a conditional
sentence. The functions below read the value again from the text around the evidence span.
Main and additional penalties follow Art. 45 of the Criminal Code.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from crimkg_assertions.textutil import clause_bounds, normalise, sentence_bounds

MAIN, ADDITIONAL = "MAIN", "ADDITIONAL"
#: Penalties of the extractor that Art. 45(2) CC RF also allows as additional ones.
MAY_BE_ADDITIONAL = frozenset({"FINE", "RESTRICTION_OF_FREEDOM"})

_WORDS = {
    "один": 1, "одного": 1, "одна": 1, "два": 2, "двух": 2, "две": 2, "три": 3, "трех": 3,
    "четыре": 4, "четырех": 4, "пять": 5, "пяти": 5, "шесть": 6, "шести": 6, "семь": 7,
    "семи": 7, "восемь": 8, "восьми": 8, "девять": 9, "девяти": 9, "десять": 10,
    "десяти": 10, "одиннадцать": 11, "одиннадцати": 11, "двенадцать": 12, "двенадцати": 12,
}
_NUM = r"(?:\d{1,4}|" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r")"
_UNIT = r"(?:год\w{0,2}|лет|месяц\w{0,2}|дн(?:я|ей)|день|суток|сутки|час\w{0,2})"
_ITEM = rf"(?P<n>{_NUM})\s*(?:\([^)]{{1,40}}\)\s*)?(?P<u>{_UNIT})\b"
_ITEM_RE = re.compile(_ITEM)
_PLAIN_ITEM = re.sub(r"\?P<\w>", "?:", _ITEM)
_DURATION = rf"{_PLAIN_ITEM}(?:\s*(?:,|и)?\s*{_PLAIN_ITEM}){{0,2}}"
_NOUN = re.compile(
    r"^(?:лишени[ея]\s+свободы|ограничени[ея]\s+свободы|исправительных\s+работ"
    r"|обязательных\s+работ)"
)
_AFTER = re.compile(rf"^\s*(?:сроком\s+)?(?:на\s+)?(?:срок\s+)?(?:в\s+)?(?P<d>{_DURATION})")
_BEFORE = re.compile(rf"(?P<d>{_DURATION})\s*$")

_CONDITIONAL = re.compile(r"\bусловн(?:о|ым|ой|ое|ая|ую)\b(?!\s*-?\s*досрочн)(?!\s+осужденн)")
_NEW_PENALTY = re.compile(r"\bназнач(?:ить|ив)\b|\bпризнать\b|\bприговорить\b")
_ADDITIONAL_BEFORE = re.compile(
    r"(?:\bсо?\s+|\bс\s+назначением\s+|дополнительн\w+\s+наказани\w+\s*(?:-|–|в\s+виде)?\s*)$"
)

#: Additional penalties the baseline does not extract.
_MISSED = {
    "DEPRIVATION_OF_RIGHT": re.compile(
        r"\bлишени\w+\s+права\s+(?:заним|управл|осуществл)\w+"
        r"|\bлишить\s+права\s+(?:заним|управл|осуществл)\w+"
    ),
    "DEPRIVATION_OF_RANK": re.compile(
        r"\bлишени\w+\s+(?:специального|воинского|почетного)\s+(?:\w+\s+)?звани"
    ),
    "RESTRICTION_OF_FREEDOM": re.compile(r"\bс\s+ограничением\s+свободы\b"),
}


@dataclass(frozen=True)
class Duration:
    months: int | None = None
    days: int | None = None
    hours: int | None = None

    def show(self) -> str:
        parts = [f"{v} {k}" for k, v in vars(self).items() if v is not None]
        return " ".join(parts) or "not stated"


@dataclass(frozen=True)
class PenaltyValue:
    duration: Duration | None
    conditional: bool
    role: str


def parse_duration(fragment: str) -> Duration | None:
    """Read "1 год 6 (шесть) месяцев" or "200 часов" from a normalised fragment."""
    months = days = hours = None
    for match in _ITEM_RE.finditer(fragment):
        raw, unit = match.group("n"), match.group("u")
        number = int(raw) if raw.isdigit() else _WORDS[raw]
        if unit.startswith(("год", "лет")):
            months = (months or 0) + 12 * number
        elif unit.startswith("месяц"):
            months = (months or 0) + number
        elif unit.startswith("час"):
            hours = (hours or 0) + number
        else:
            days = (days or 0) + number
    if months is days is hours is None:
        return None
    return Duration(months, days, hours)


def find_duration(norm: str, start: int) -> Duration | None:
    """Duration that follows the penalty noun or stands directly before it."""
    noun = _NOUN.match(norm[start : start + 40])
    if noun is None:
        return None
    end = start + noun.end()
    after = _AFTER.match(norm[end : end + 160])
    if after:
        return parse_duration(after.group("d"))
    before = _BEFORE.search(norm[max(0, start - 100) : start])
    return parse_duration(before.group("d")) if before else None


def is_conditional(text: str, norm: str, start: int, end: int, reach: int = 400) -> bool:
    """True if the penalty is declared conditional in its sentence or in the next one.

    The search stops where another penalty is imposed.
    """
    _, hi = sentence_bounds(text, start, end)
    if hi < len(text):
        _, hi = sentence_bounds(text, min(hi + 1, len(text)), min(hi + 2, len(text)))
    tail = norm[end : min(hi, end + reach)]
    stop = _NEW_PENALTY.search(tail)
    return bool(_CONDITIONAL.search(tail[: stop.start()] if stop else tail))


def penalty_role(text: str, norm: str, start: int, end: int, penalty_type: str) -> str:
    """ADDITIONAL if the penalty is attached to another one by its wording, else MAIN."""
    if penalty_type not in MAY_BE_ADDITIONAL:
        return MAIN
    lo, _ = clause_bounds(text, start, end, *sentence_bounds(text, start, end))
    if _ADDITIONAL_BEFORE.search(norm[max(lo, start - 60) : start]):
        return ADDITIONAL
    return MAIN


def refine(text: str, penalty_type: str, start: int, end: int, norm: str | None = None
           ) -> PenaltyValue:
    norm = normalise(text) if norm is None else norm
    return PenaltyValue(
        find_duration(norm, start) if penalty_type != "FINE" else None,
        is_conditional(text, norm, start, end) if penalty_type != "FINE" else False,
        penalty_role(text, norm, start, end, penalty_type),
    )


def missed_additional(norm: str) -> list[tuple[str, int, int]]:
    """Mentions of additional penalties that the baseline does not extract."""
    return sorted(
        ((name, m.start(), m.end()) for name, p in _MISSED.items() for m in p.finditer(norm)),
        key=lambda x: x[1],
    )
