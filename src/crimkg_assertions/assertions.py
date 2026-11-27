"""Outcome and penalty assertions of one document, as produced by the baseline pipeline.

The baseline pipeline is deterministic, so running it on the corpus text reproduces the
assertions stored in the CrimKG-RU snapshot: on the snapshot of 2026-11-03 the counts of
outcome assertions, penalty assertions and documents with penalties coincide with the graph
(see the corpus statistics in results/).
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from crimkg_assertions.baseline import pipeline as bp

OUTCOME, PENALTY = "OUTCOME", "PENALTY"

_WITHOUT_BEFORE = re.compile(r"\bбез\s+$", re.IGNORECASE)


@dataclass(frozen=True)
class Assertion:
    assertion_id: str
    doc_id: str
    kind: str
    value_type: str
    char_start: int
    char_end: int
    term_months: int | None = None
    fine_rub: int | None = None
    conditional: bool = False

    def as_record(self) -> dict:
        return asdict(self)


def describe_value(record: dict | Assertion) -> str:
    """Short human-readable description of the extracted value, shown to the annotator."""
    r = record.as_record() if isinstance(record, Assertion) else record
    parts = [r["value_type"]]
    if r.get("term_months") not in (None, ""):
        parts.append(f"{r['term_months']} months")
    if r.get("fine_rub") not in (None, ""):
        parts.append(f"{r['fine_rub']} RUB")
    if r.get("conditional") in (True, "True"):
        parts.append("conditional")
    return ", ".join(parts)


def negation_cue(text: str, char_start: int) -> bool:
    """True if the evidence span is directly preceded by the word «без»."""
    return bool(_WITHOUT_BEFORE.search(text[max(0, char_start - 6) : char_start]))


def extract_assertions(doc_id: str, text: str) -> list[Assertion]:
    """Run the baseline pipeline and return its assertions in text order."""
    result: list[Assertion] = []
    outcome = bp.prepare_outcome(doc_id, bp.extract_case_outcome(text))
    if outcome:
        result.append(
            Assertion(
                assertion_id=outcome["outcome_id"],
                doc_id=doc_id,
                kind=OUTCOME,
                value_type=outcome["outcome_type"],
                char_start=outcome["char_start"],
                char_end=outcome["char_end"],
            )
        )
    for item in bp.prepare_sentences(doc_id, bp.extract_sentences(text)):
        result.append(
            Assertion(
                assertion_id=item["sentence_id"],
                doc_id=doc_id,
                kind=PENALTY,
                value_type=item["penalty_type"],
                char_start=item["char_start"],
                char_end=item["char_end"],
                term_months=item["term_months"],
                fine_rub=item["fine_rub"],
                conditional=item["suspended"],
            )
        )
    result.sort(key=lambda a: (a.char_start, a.char_end, a.kind))
    return result
