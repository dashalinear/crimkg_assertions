"""Procedural stage of a decision, assigned to all participations of the decision.

The graph stores the constant TRIAL. The stage is derived here from the structure of the
decision: its instance level, its type and, for first-instance decisions that are not
verdicts, the subject of the hearing named at the beginning of the text. It is the stage of
the decision, not of an earlier event in which the person may also have taken part.
"""

from __future__ import annotations

import re

from crimkg_assertions.structure import (
    APPELLATE,
    CASSATION,
    SUPERVISORY,
    UNKNOWN,
    VERDICT,
    Structure,
)
from crimkg_assertions.textutil import normalise

TRIAL, PRETRIAL, EXECUTION = "TRIAL", "PRETRIAL_CONTROL", "EXECUTION"
APPEAL, CASSATION_STAGE, SUPERVISION = "APPEAL", "CASSATION", "SUPERVISION"
REVIEW_UNSPECIFIED, FIRST_OTHER, UNDETERMINED = (
    "REVIEW_UNSPECIFIED", "FIRST_INSTANCE_OTHER", "UNDETERMINED")
STAGES = (TRIAL, PRETRIAL, EXECUTION, APPEAL, CASSATION_STAGE, SUPERVISION,
          REVIEW_UNSPECIFIED, FIRST_OTHER, UNDETERMINED)

OPENING_CHARS = 2000

_EXECUTION = re.compile(
    r"условно-досрочн\w+\s+освобожд|\bст\.?\s*(?:396|397|399)\b"
    r"|отмен\w+\s+условного\s+осуждени|продлени\w+\s+испытательного\s+срока"
    r"|замен\w+\s+(?:не\s*отбыт\w+|наказани|штраф|исправительн|обязательн)"
    r"|приведени\w+\s+(?:приговор\w*\s+)?в\s+соответстви|сняти\w+\s+судимост"
    r"|перевод\w*\s+(?:\w+\s+){0,4}колони"
)
_PRETRIAL = re.compile(
    r"избрани\w+\s+(?:\w+\s+){0,3}меры\s+пресечени|продлени\w+\s+срока\s+(?:содержани|домашн)"
    r"|\bст\.?\s*(?:108|109|125|165)\b|производств\w+\s+обыск"
)


def detect_stage(text: str, structure: Structure) -> str:
    direct = {APPELLATE: APPEAL, CASSATION: CASSATION_STAGE, SUPERVISORY: SUPERVISION}
    if structure.instance in direct:
        return direct[structure.instance]
    if structure.is_review:
        return REVIEW_UNSPECIFIED
    if structure.decision_type == VERDICT:
        return TRIAL
    if structure.decision_type == UNKNOWN:
        return UNDETERMINED
    opening = normalise(text[:OPENING_CHARS])
    found = [(m.start(), stage) for stage, p in ((EXECUTION, _EXECUTION), (PRETRIAL, _PRETRIAL))
             if (m := p.search(opening))]
    return min(found)[1] if found else FIRST_OTHER
