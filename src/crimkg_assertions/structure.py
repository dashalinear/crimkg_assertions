"""Structure of a court decision: type, instance level, parts and review outcome.

Everything here is a heuristic over the text of one decision. The heuristics follow the
structure prescribed by the Criminal Procedure Code of the Russian Federation (CPC RF):

* a decision ends with an operative part opened by a marker word: "приговорил" for a
  verdict (Art. 308), "постановил" for a court order, "определил(а)" for a court ruling
  (Art. 389.28 for appellate decisions);
* the introductory part is separated from the descriptive-motivational part by the marker
  "установил(а)";
* a decision issued on review names itself appellate, cassation or supervisory in its
  heading;
* the operative part of a review decision states one of the outcomes of Art. 389.20: the
  reviewed decision is upheld, modified or reversed.

The heuristics are evaluated against manual annotation in the thesis; they are not ground
truth.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from crimkg_assertions.textutil import normalise, split_sentences

# Types of a decision
VERDICT, ORDER, RULING, UNKNOWN = "VERDICT", "ORDER", "RULING", "UNKNOWN"
# Instance levels
FIRST, APPELLATE, CASSATION, SUPERVISORY = "FIRST", "APPELLATE", "CASSATION", "SUPERVISORY"
# Parts of a decision
INTRODUCTORY, DESCRIPTIVE, OPERATIVE = "INTRODUCTORY", "DESCRIPTIVE", "OPERATIVE"
# Outcomes of review
R_UPHELD, R_MODIFIED, R_REVERSED, R_OTHER, R_NA = "UPHELD", "MODIFIED", "REVERSED", "OTHER", "NA"

HEADER_CHARS = 1000

_LETTER = "А-Яа-яЁё"


def _marker(word: str) -> re.Pattern:
    """Pattern of a marker word, compact or typed with spaces between the letters.

    The feminine and plural endings ("определила", "постановили") are accepted. An optional
    colon is captured in the group `colon`.
    """
    compact = f"{word}[аи]?"
    spaced = r"\s+".join(word) + r"(?:\s+[аи])?"
    return re.compile(
        f"(?<![{_LETTER}])(?:(?P<spaced>{spaced})|(?P<compact>{compact}))(?![{_LETTER}])"
        r"(?P<colon>\s*:)?",
        re.IGNORECASE,
    )


_OPERATIVE_MARKERS = {
    VERDICT: _marker("приговорил"),
    ORDER: _marker("постановил"),
    RULING: _marker("определил"),
}
_ESTABLISHED = _marker("установил")

_HEADER_INSTANCE = (
    (APPELLATE, re.compile("апелляционн", re.IGNORECASE)),
    (CASSATION, re.compile("кассационн", re.IGNORECASE)),
    (SUPERVISORY, re.compile("надзорн|президиум", re.IGNORECASE)),
)

_REGIONAL_COURT = re.compile(
    r"областной суд|краевой суд|верховный суд|суд автономн|окружной военный суд"
    r"|(?:московский|санкт-петербургский|севастопольский) городской суд|^суд ",
    re.IGNORECASE,
)
_DISTRICT_COURT = re.compile(
    r"районный|городской|гарнизонный|межрайонный|мировой|участ", re.IGNORECASE
)

_DECISION_NOUN = re.compile(r"приговор|постановлени|определени|решени")
_OTHER_OBJECT = re.compile(
    r"мер[ау]\s+пресечения|условное\s+осуждение|арест|условно-досрочное\s+освобождение"
)
_UPHELD = re.compile(r"остав\w+\s+без\s+изменени")
_MODIFY = re.compile(r"\bизменить\b|\bизменив\b|\bвнести\s+(?:в\s+\w+\s+)?изменени")
_REVERSE = re.compile(r"\bотменить\b|\bотменив\b")


@dataclass(frozen=True)
class Structure:
    decision_type: str
    instance: str
    descriptive_start: int | None
    operative_start: int | None
    review_outcome: str = R_NA
    reviewed_decision: str = R_NA
    court_level: str = "unknown"
    length: int = 0

    def part_of(self, position: int) -> str | None:
        """Part of the decision that contains the character offset, None if unknown."""
        if self.operative_start is not None and position >= self.operative_start:
            return OPERATIVE
        if self.descriptive_start is None:
            return None
        if position < self.descriptive_start:
            return INTRODUCTORY
        return DESCRIPTIVE if self.operative_start is not None else None

    def part_start(self, position: int) -> int:
        """Offset at which the part containing `position` begins."""
        if self.operative_start is not None and position >= self.operative_start:
            return self.operative_start
        if self.descriptive_start is not None and position >= self.descriptive_start:
            return self.descriptive_start
        return 0

    def part_end(self, position: int) -> int:
        """Offset at which the part containing `position` ends."""
        for boundary in (self.descriptive_start, self.operative_start):
            if boundary is not None and position < boundary:
                return boundary
        return self.length

    @property
    def is_review(self) -> bool:
        """True for decisions issued on review, or presumed to be such.

        A decision of a regional-level court that is not a verdict is presumed to be a
        review decision even if its heading does not say so.
        """
        if self.instance != FIRST:
            return True
        return self.court_level == "regional" and self.decision_type != VERDICT


def court_level(court: str) -> str:
    """Level of the court by its name: 'regional', 'district' or 'unknown'."""
    if _REGIONAL_COURT.search(court.strip()):
        return "regional"
    if _DISTRICT_COURT.search(court):
        return "district"
    return "unknown"


def _is_marker(match: re.Match) -> bool:
    """A marker word counts if it is spaced, upper-case, or followed by a colon.

    A lower-case verb inside a sentence ("суд постановил взыскать") is not a marker.
    """
    if match.group("spaced") or match.group("colon"):
        return True
    return match.group("compact").isupper()


def _last_marker(pattern: re.Pattern, text: str, end: int | None = None) -> int | None:
    position = None
    for match in pattern.finditer(text, 0, len(text) if end is None else end):
        if _is_marker(match):
            position = match.start()
    return position


def _first_marker(pattern: re.Pattern, text: str, end: int) -> int | None:
    for match in pattern.finditer(text, 0, end):
        if _is_marker(match):
            return match.start()
    return None


def find_operative_marker(text: str) -> tuple[str, int] | None:
    """Return the type of the decision and the offset of the last operative-part marker."""
    best: tuple[str, int] | None = None
    for decision_type, pattern in _OPERATIVE_MARKERS.items():
        position = _last_marker(pattern, text)
        if position is not None and (best is None or position > best[1]):
            best = (decision_type, position)
    return best


def detect_instance(text: str) -> str:
    """Instance level named in the heading of the decision; first instance by default.

    If the heading names several instance levels, the one named first is taken, because the
    title of the decision precedes the description of what is being reviewed.
    """
    header = text[:HEADER_CHARS]
    best: tuple[int, str] | None = None
    for instance, pattern in _HEADER_INSTANCE:
        match = pattern.search(header)
        if match and (best is None or match.start() < best[0]):
            best = (match.start(), instance)
    return best[1] if best else FIRST


def _decision_object(clause: str, verb: re.Match) -> str | None:
    """Court decision to which the verb of a clause is applied, None if there is none.

    The nearest object named before the verb decides: "приговор ... отменить" concerns the
    verdict, "меру пресечения отменить" concerns no decision. A decision named right after
    the verb ("отменить приговор") also counts. Returns the noun stem that was found.
    """
    before = clause[: verb.start()]
    nouns = list(_DECISION_NOUN.finditer(before))
    others = [m.end() for m in _OTHER_OBJECT.finditer(before)]
    if nouns:
        if not others or nouns[-1].end() > others[-1]:
            return nouns[-1].group(0)
        return None
    if others:
        return None
    after = _DECISION_NOUN.search(clause, verb.end(), verb.end() + 80)
    return after.group(0) if after else None


def review_summary(operative_text: str) -> tuple[str, str]:
    """Outcome of review and kind of the reviewed decision, from the operative part.

    The outcome follows Art. 389.20 CPC RF. A decision that is reversed in part and left
    unchanged in the rest is reported as modified, because it stays in force with changes.
    The reviewed decision is VERDICT if any review verb is applied to a verdict, ORDER if
    it is applied only to court orders or rulings, and R_NA if no review verb is found.
    """
    found = {R_UPHELD: False, R_MODIFIED: False, R_REVERSED: False}
    objects: set[str] = set()
    verbs = ((R_UPHELD, _UPHELD), (R_MODIFIED, _MODIFY), (R_REVERSED, _REVERSE))
    for lo, hi in split_sentences(operative_text):
        for clause in normalise(operative_text[lo:hi]).split(";"):
            for outcome, pattern in verbs:
                for verb in pattern.finditer(clause):
                    noun = _decision_object(clause, verb)
                    if noun:
                        found[outcome] = True
                        objects.add(noun)
    if found[R_MODIFIED] or (found[R_REVERSED] and found[R_UPHELD]):
        outcome = R_MODIFIED
    elif found[R_REVERSED]:
        outcome = R_REVERSED
    elif found[R_UPHELD]:
        outcome = R_UPHELD
    else:
        outcome = R_OTHER
    if "приговор" in objects:
        reviewed = VERDICT
    elif objects:
        reviewed = ORDER
    else:
        reviewed = R_NA
    return outcome, reviewed


def detect_review_outcome(operative_text: str) -> str:
    """Outcome of review stated in the operative part: upheld, modified, reversed, other."""
    return review_summary(operative_text)[0]


def analyze(text: str, court: str = "") -> Structure:
    """Detect the structure of one decision.

    `court` is the court name from metadata. It is optional and is used only to correct the
    instance level: a district court does not act as a cassation or supervisory instance.
    """
    marker = find_operative_marker(text)
    decision_type, operative_start = marker if marker else (UNKNOWN, None)
    level = court_level(court)
    instance = detect_instance(text)
    if level == "district" and instance in (CASSATION, SUPERVISORY):
        instance = FIRST
    limit = operative_start if operative_start is not None else len(text)
    descriptive_start = _first_marker(_ESTABLISHED, text, limit)
    structure = Structure(
        decision_type, instance, descriptive_start, operative_start, R_NA, R_NA, level, len(text)
    )
    if not structure.is_review:
        return structure
    outcome, reviewed = R_OTHER, R_NA
    if operative_start is not None:
        outcome, reviewed = review_summary(text[operative_start:])
    return Structure(
        decision_type,
        instance,
        descriptive_start,
        operative_start,
        outcome,
        reviewed,
        level,
        len(text),
    )


def stratum_group(structure: Structure) -> str:
    """Group of decisions used as a sampling stratum and in descriptive tables."""
    if structure.instance == FIRST and structure.decision_type == VERDICT:
        return "FIRST_VERDICT"
    if structure.instance == APPELLATE and structure.decision_type == RULING:
        return "APPELLATE_RULING"
    if structure.instance == APPELLATE and structure.decision_type == ORDER:
        return "APPELLATE_ORDER"
    if structure.instance in (CASSATION, SUPERVISORY):
        return "CASSATION"
    return "OTHER"
