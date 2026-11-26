"""Character offsets and context windows.

The baseline pipeline computes offsets as Python string indices (Unicode code points). Neo4j
string functions count UTF-16 code units. The two coincide for Cyrillic and Latin text and
differ only after characters outside the Basic Multilingual Plane, which are rare in court
decisions but possible. The conversions below make the difference explicit.
"""

from __future__ import annotations

from dataclasses import dataclass


def utf16_len(text: str) -> int:
    """Length in UTF-16 code units (Java and Neo4j String.length semantics)."""
    return len(text.encode("utf-16-le")) // 2


def py_to_utf16(text: str, index: int) -> int:
    """Convert a code-point index into a UTF-16 code-unit index."""
    if not 0 <= index <= len(text):
        raise IndexError(index)
    return utf16_len(text[:index])


def utf16_to_py(text: str, index: int) -> int:
    """Convert a UTF-16 code-unit index into a code-point index.

    Raises ValueError if the index falls inside a surrogate pair.
    """
    if index < 0:
        raise IndexError(index)
    units = 0
    for i, ch in enumerate(text):
        if units == index:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
        if units > index:
            raise ValueError(f"UTF-16 index {index} splits a surrogate pair")
    if units == index:
        return len(text)
    raise IndexError(index)


@dataclass(frozen=True)
class Context:
    left: str
    span: str
    right: str
    start: int
    end: int


def context_window(text: str, start: int, end: int, left: int = 300, right: int = 300) -> Context:
    """Return the evidence span with up to `left` and `right` characters around it.

    Offsets are code-point indices, half-open: text[start:end] is the span.
    """
    if not 0 <= start <= end <= len(text):
        raise IndexError((start, end))
    lo = max(0, start - left)
    hi = min(len(text), end + right)
    return Context(text[lo:start], text[start:end], text[end:hi], start, end)
