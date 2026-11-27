"""Text helpers shared by the rule-based methods: normalisation and sentence bounds.

Court decisions in the corpus are stored as one line with single spaces, so sentence
boundaries have to be found from punctuation. Legal texts are full of abbreviations
("ч. 2 ст. 158 УК РФ", "г. Москва", initials), therefore a full stop ends a sentence only if
the next word starts with an upper-case letter and the word before the full stop is neither
a known abbreviation nor a single letter.
"""

from __future__ import annotations

import re

ABBREVIATIONS = frozenset(
    "ст ч п пп г гг руб коп т д л др им ул обл р тыс млн млрд см абз ред стст чч зам кв с к "
    "н э вв в пр просп пер пос дер респ ком корп стр оф тел вх исх рег гос № ф и о ум род "
    "мин час сек мес нед кг гр мл км".split()
)

_BOUNDARY = re.compile(r"[.!?]+[\s\"»)]*\s+(?=[\"«(]?[А-ЯЁA-Z0-9])")
_LAST_WORD = re.compile(r"([А-ЯЁа-яёA-Za-z№]+)$")


def normalise(text: str) -> str:
    """Lower-case the text and replace ё by е without changing its length.

    Offsets in the normalised text are valid in the original text.
    """
    return text.lower().replace("ё", "е")


def _is_boundary(text: str, dot: int) -> bool:
    word = _LAST_WORD.search(text, max(0, dot - 12), dot)
    if not word:
        return True
    token = word.group(1)
    if len(token) == 1:
        return False
    return token.lower() not in ABBREVIATIONS


def sentence_bounds(text: str, start: int, end: int, max_chars: int = 1500) -> tuple[int, int]:
    """Return (lo, hi) of the sentence that contains text[start:end].

    The search is limited to `max_chars` on each side, which bounds the cost on documents
    without punctuation.
    """
    window_lo = max(0, start - max_chars)
    window_hi = min(len(text), end + max_chars)
    lo = window_lo
    for match in _BOUNDARY.finditer(text, window_lo, start):
        if _is_boundary(text, match.start()):
            lo = match.end()
    hi = window_hi
    for match in _BOUNDARY.finditer(text, end, window_hi):
        if _is_boundary(text, match.start()):
            hi = match.start() + 1
            break
    return lo, hi


def clause_bounds(text: str, start: int, end: int, lo: int, hi: int) -> tuple[int, int]:
    """Narrow sentence bounds (lo, hi) to the clause between semicolons around the span."""
    left = text.rfind(";", lo, start)
    right = text.find(";", end, hi)
    return (left + 1 if left != -1 else lo, right if right != -1 else hi)


def split_sentences(text: str) -> list[tuple[int, int]]:
    """Split a text into sentences and return their (lo, hi) offsets."""
    bounds: list[tuple[int, int]] = []
    lo = 0
    for match in _BOUNDARY.finditer(text):
        if _is_boundary(text, match.start()):
            bounds.append((lo, match.start() + 1))
            lo = match.end()
    if lo < len(text):
        bounds.append((lo, len(text)))
    return bounds
