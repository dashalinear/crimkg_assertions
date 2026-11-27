"""Typology of assertion statuses and the annotation schema.

An assertion status describes how an extracted case outcome or penalty relates to the court
decision it was extracted from. The statuses are mutually exclusive and are assigned in the
order of the decision tree in `DECISION_ORDER`: the first question answered "yes" gives the
status. Definitions, Russian marker phrases and borderline rules are given in
docs/typology.md and in the annotation guidelines.

The version is a pilot version until the pilot annotation is finished; the typology is then
fixed as 1.0.
"""

from __future__ import annotations

from enum import StrEnum

TYPOLOGY_VERSION = "0.2-pilot"


class Status(StrEnum):
    IMPOSED = "IMPOSED"
    UPHELD = "UPHELD"
    MODIFIED_OR_REVERSED = "MODIFIED_OR_REVERSED"
    EXECUTED_SENTENCE = "EXECUTED_SENTENCE"
    PRIOR_CONVICTION = "PRIOR_CONVICTION"
    PARTY_POSITION = "PARTY_POSITION"
    STATUTORY_NORM = "STATUTORY_NORM"
    OTHER_PERSON = "OTHER_PERSON"
    NEGATED = "NEGATED"
    EXTRACTION_ERROR = "EXTRACTION_ERROR"


#: The status of a main assertion: the only status counted by scenario queries.
MAIN = Status.IMPOSED

#: Pseudo-label used by binary methods for every assertion that is not a main assertion.
NOT_MAIN = "NOT_MAIN"

#: Label an annotator may use when the status cannot be decided; resolved at adjudication
#: and never predicted by a method.
UNCLEAR = "UNCLEAR"

#: Order in which the questions of the decision tree are asked.
DECISION_ORDER: tuple[Status, ...] = (
    Status.EXTRACTION_ERROR,
    Status.NEGATED,
    Status.STATUTORY_NORM,
    Status.OTHER_PERSON,
    Status.PARTY_POSITION,
    Status.PRIOR_CONVICTION,
    Status.EXECUTED_SENTENCE,
    Status.MODIFIED_OR_REVERSED,
    Status.UPHELD,
    Status.IMPOSED,
)

DEFINITIONS: dict[Status, str] = {
    Status.IMPOSED: (
        "The court that issued the decision decides this outcome or imposes this penalty in "
        "the decision itself, including a new penalty imposed on review."
    ),
    Status.UPHELD: (
        "The outcome or penalty belongs to the decision under review and stays in force "
        "unchanged after the review."
    ),
    Status.MODIFIED_OR_REVERSED: (
        "The outcome or penalty belongs to the decision under review and no longer stands "
        "after the review: it is changed, excluded, or the decision is reversed."
    ),
    Status.EXECUTED_SENTENCE: (
        "The outcome or penalty belongs to the verdict whose execution the current decision "
        "deals with (parole, replacement of the penalty, revocation of a conditional "
        "conviction and similar matters)."
    ),
    Status.PRIOR_CONVICTION: (
        "The outcome or penalty comes from an earlier conviction of the same person in "
        "another case and is mentioned as part of the criminal record."
    ),
    Status.PARTY_POSITION: (
        "The outcome or penalty is requested, proposed or argued by a party or another "
        "participant of the proceedings."
    ),
    Status.STATUTORY_NORM: (
        "The penalty or outcome is named as part of a legal norm or an explanation of the "
        "law, not as a decision about a person."
    ),
    Status.OTHER_PERSON: (
        "The outcome or penalty concerns a person who is not a defendant or convicted "
        "person in the current decision."
    ),
    Status.NEGATED: (
        "The text states that the penalty is not imposed or that the outcome does not take "
        "place."
    ),
    Status.EXTRACTION_ERROR: (
        "The evidence span does not denote a criminal penalty or a case outcome."
    ),
}

RUSSIAN_NAMES: dict[Status, str] = {
    Status.IMPOSED: "назначено (принято) этим судом",
    Status.UPHELD: "оставлено без изменения при пересмотре",
    Status.MODIFIED_OR_REVERSED: "изменено или отменено при пересмотре",
    Status.EXECUTED_SENTENCE: "исполняемый приговор",
    Status.PRIOR_CONVICTION: "прежняя судимость",
    Status.PARTY_POSITION: "позиция стороны",
    Status.STATUTORY_NORM: "норма закона, разъяснение закона",
    Status.OTHER_PERSON: "другое лицо",
    Status.NEGATED: "не назначено (отрицание)",
    Status.EXTRACTION_ERROR: "ошибка извлечения",
}

#: Coarse grouping used when a method or a metric does not distinguish all statuses.
COARSE: dict[Status, str] = {
    Status.IMPOSED: "MAIN",
    Status.UPHELD: "REVIEWED",
    Status.MODIFIED_OR_REVERSED: "REVIEWED",
    Status.EXECUTED_SENTENCE: "EARLIER_DECISION",
    Status.PRIOR_CONVICTION: "EARLIER_DECISION",
    Status.PARTY_POSITION: "REPORTED",
    Status.OTHER_PERSON: "REPORTED",
    Status.STATUTORY_NORM: "NOT_A_FACT",
    Status.NEGATED: "NOT_A_FACT",
    Status.EXTRACTION_ERROR: "NOT_A_FACT",
}

#: Columns filled by an annotator and their allowed values. `status` is the assertion
#: status; the other columns are auxiliary attributes of the assertion (`value_correct`,
#: `final_penalty`) and of the decision (`part`, `decision_type`, `instance`,
#: `review_outcome`) used to evaluate the structural heuristics.
ANNOTATION_FIELDS: dict[str, tuple[str, ...]] = {
    "status": (
        "IMPOSED",
        "UPHELD",
        "MODIFIED_OR_REVERSED",
        "EXECUTED_SENTENCE",
        "PRIOR_CONVICTION",
        "PARTY_POSITION",
        "STATUTORY_NORM",
        "OTHER_PERSON",
        "NEGATED",
        "EXTRACTION_ERROR",
        UNCLEAR,
    ),
    "part": ("INTRODUCTORY", "DESCRIPTIVE", "OPERATIVE", UNCLEAR),
    "value_correct": ("YES", "NO", "NA"),
    "final_penalty": ("YES", "NO", "NA"),
    "decision_type": ("VERDICT", "ORDER", "RULING", "OTHER"),
    "instance": ("FIRST", "APPELLATE", "CASSATION", "SUPERVISORY", UNCLEAR),
    "review_outcome": ("UPHELD", "MODIFIED", "REVERSED", "OTHER", "NA"),
}
FREE_TEXT_FIELDS: tuple[str, ...] = ("comment",)


def parse_status(value: str) -> Status:
    """Parse a label typed by an annotator; raises ValueError for an unknown label."""
    cleaned = value.strip().upper().replace(" ", "_").replace("-", "_")
    return Status(cleaned)


def to_binary(label: str) -> str:
    """Map any status label to the binary task: main assertion or not."""
    return MAIN.value if label == MAIN.value else NOT_MAIN
