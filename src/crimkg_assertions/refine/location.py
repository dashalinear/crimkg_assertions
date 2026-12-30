"""Contextual role of a location mention.

A place name inside the name of a court or an agency ("прокурор ... района") does not say
where an event took place. The role is read from the words next to the mention.
UNKNOWN_CONTEXT means that no cue was found; it is not an error.
"""

from __future__ import annotations

import re

from crimkg_assertions.textutil import normalise

INSTITUTION, COURT_SEAT, BIRTHPLACE, RESIDENCE, EVENT_PLACE, UNKNOWN_CONTEXT = (
    "INSTITUTION", "COURT_SEAT", "BIRTHPLACE", "RESIDENCE", "EVENT_PLACE", "UNKNOWN_CONTEXT")
ROLES = (INSTITUTION, COURT_SEAT, BIRTHPLACE, RESIDENCE, EVENT_PLACE, UNKNOWN_CONTEXT)

HEADER_CHARS = 600

_AGENCY = (
    r"(?:\bсуд(?:а|у|ом|е|ы|ов|ья|ьи|ей|ье)?\b|судебн\w+\s+(?:участ\w+|коллеги\w+|пристав\w+)"
    r"|\bпрокур\w+|\b[гу]*у?мвд\b|\bомвд\b|\b[ург]*овд\b|\bувд\b|\b[гу]*фсин\b|\bуфмс\b"
    r"|\bгибдд\b|\bфку\b|\bфкн\w*|\bуфскн\b|\bуфсб\b|\bск\s+р[фо]\w*|следственн\w+\s+\w+"
    r"|\bполици\w+|\bадвокат\w*|\bнотари\w+|\bуправлени\w+|\bминистерств\w+|\bотдел\w*"
    r"|\bинспекци\w+|\bадминистраци\w+|\bколони\w+|\bдепартамент\w*)"
)
_AGENCY_BEFORE = re.compile(_AGENCY + r"[^,;:()]{0,60}$")
_AGENCY_AFTER = re.compile(
    r"^\w*\s*(?:(?:районн|городск|областн|краев|межрайонн|гарнизонн|республиканск)\w+\s+)?"
    r"(?:суд(?:а|у|ом|е|ья|ьи)?\b|прокуратур|прокурор|отдел|коллеги\w+\s+адвокат)"
)
#: Cues on the left of the mention: role, pattern, maximum distance.
_CUES = (
    (BIRTHPLACE, re.compile(r"\bурожен\w+|\bродил\w+|\bмест\w+\s+рождени\w+"), 60),
    (RESIDENCE, re.compile(r"\bпрожива\w+|\bзарегистрирован\w*|\bжител\w+"
                           r"|\bмест\w+\s+жительств\w+"), 100),
    (EVENT_PLACE, re.compile(r"\bнаход(?:ясь|ил\w+|ящ\w+)|\bрасположенн\w+|\bсовершил\w*"
                             r"|\bпохитил\w*|\bприбыл\w*|\bприехал\w*|\bвозле\b|\bоколо\b"
                             r"|\bна\s+территории\b"), 100),
)
_ADDRESS = re.compile(r"\bпо\s+адресу\b[^;]{0,100}$")
_DATE = re.compile(r"\d{1,2}\s+[а-я]+\s+20\d\d|\d{1,2}\.\d{1,2}\.20\d\d")


def location_role(text: str, start: int, end: int) -> str:
    """Role of the mention text[start:end]; the cue nearest to it on the left decides."""
    before = normalise(text[max(0, start - 140) : start])
    after = normalise(text[end : end + 60])
    if _AGENCY_BEFORE.search(before) or _AGENCY_AFTER.match(after):
        return INSTITUTION
    found = [
        (match.end(), role)
        for role, pattern, reach in _CUES
        for match in pattern.finditer(before)
        if len(before) - match.end() <= reach and ";" not in before[match.end() :]
    ]
    if found:
        return max(found)[1]
    if _ADDRESS.search(before):
        return EVENT_PLACE
    if start < HEADER_CHARS and _DATE.search(before[-60:] + " | " + after):
        return COURT_SEAT
    return UNKNOWN_CONTEXT
