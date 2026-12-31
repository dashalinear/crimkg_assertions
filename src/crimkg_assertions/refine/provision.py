"""Check and completion of references to legal provisions.

* `declared_act` finds the code named after a list of articles ("ст. 307, 308 и 309 УПК РФ"),
  which the extractor does not attach to the first article of the list;
* `plausible` rejects article numbers that do not exist in the code;
* `repair_article` restores a decimal point lost in the text ("ст. 38913" is Art. 389.13);
* `points` reads all points of a reference ("п. «а», «в» ч. 2 ст. 158"), the extractor keeps
  one of them; `subpoint` reads the subpoint.
"""

from __future__ import annotations

import re

from crimkg_assertions.textutil import normalise

AGREES, CONFLICT, NOT_DECLARED = "AGREES", "CONFLICT", "NOT_DECLARED"

_RF = r"(?:\s*рф|\s+россии|\s+российской\s+федерации)?"
#: Short and full names; the longer names are tried first.
_ACTS = (
    ("УПК РФ", rf"упк{_RF}\b|уголовно\s*-\s*процессуальн\w+\s+кодекс\w*"),
    ("УИК РФ", rf"уик{_RF}\b|уголовно\s*-\s*исполнительн\w+\s+кодекс\w*"),
    ("УК РФ", rf"ук{_RF}\b|уголовн\w+\s+кодекс\w*"),
    ("КоАП РФ", rf"коап{_RF}\b|кодекс\w*\s+российской\s+федерации\s+об\s+административн\w+"),
    ("ГПК РФ", rf"гпк{_RF}\b|гражданск\w+\s+процессуальн\w+\s+кодекс\w*"),
    ("ГК РФ", rf"гк{_RF}\b|гражданск\w+\s+кодекс\w*"),
    ("НК РФ", rf"нк{_RF}\b|налогов\w+\s+кодекс\w*"),
    ("СК РФ", r"ск\s+рф\b|семейн\w+\s+кодекс\w*"),
    ("Constitution", r"конституци\w+"),
    ("Convention", r"(?:европейск\w+\s+)?конвенци\w+"),
    ("Federal law", r"(?:федеральн\w+\s+)?закон\w*\b|фз\b"),
)
_LIST = re.compile(
    r"^(?:\s+|,|\bи\b|\bили\b|\b(?:ст|ч|п|пп|подп)\.|\bстат\w+|\bчаст\w+|\bпункт\w*"
    r"|[«\"][а-я\d]+[»\"]|\d+(?:\.\d+)*|\b[а-я]\b)*"
)
_LIMITS = {"УК РФ": 361, "УПК РФ": 477, "ГК РФ": 1551}

_POINT = r"[«\"]?(?:[а-я]|\d{1,2}(?:\.\d)?)[»\"]?"
_POINTS = re.compile(
    rf"(?:\bп\.\s*п\.|\bпп\.|\bп\.|\bпункт\w*)\s*(?P<list>{_POINT}(?:\s*(?:,|и)\s*{_POINT})*)"
    r"\s*,?\s*$"
)
_SUBPOINT = re.compile(r"(?:\bподп\.|\bподпункт\w*)\s*[«\"]?(?P<s>[а-я]|\d{1,2})[»\"]?\s*$")
_CORE = re.compile(r"(?:\bч\.|\bчаст\w+|\bст\.|\bстат\w+)")


def declared_act(text: str, end: int, reach: int = 160) -> str | None:
    """Act named after the reference and the list of articles that continues it."""
    tail = normalise(text[end : end + reach])
    rest = tail[_LIST.match(tail).end() :]
    for name, pattern in _ACTS:
        if re.match(rf"(?:{pattern})", rest):
            return name
    return None


def plausible(act: str, article: str) -> bool:
    """False if the code has no article with this number."""
    if act == "КоАП РФ":
        return bool(re.fullmatch(r"\d{1,2}\.\d+(?:\.\d+)*", article))
    limit = _LIMITS.get(act)
    head = article.split(".", 1)[0]
    return limit is None or (head.isdigit() and 1 <= int(head) <= limit)


#: Articles with a decimal number: base article and the largest number after the point.
_DECIMAL = {
    "УПК РФ": {"25": 1, "125": 1, "226": 9, "317": 9, "389": 36, "401": 17, "412": 13, "446": 5},
    "УК РФ": {"53": 1, "72": 1, "76": 2, "104": 3, "116": 1, "127": 2, "145": 1, "151": 1,
              "158": 1, "159": 6, "171": 2, "174": 1, "185": 6, "205": 5, "222": 1, "223": 1,
              "226": 1, "228": 4, "229": 1, "242": 2, "264": 1, "282": 3, "291": 2, "327": 1},
}


def repair_article(act: str, article: str) -> str | None:
    """Article number with the lost decimal point restored; only for impossible numbers."""
    if plausible(act, article) or not article.isdigit():
        return None
    for base, last in _DECIMAL.get(act, {}).items():
        tail = article[len(base) :]
        if article.startswith(base) and tail and tail[0] != "0" and int(tail) <= last:
            return f"{base}.{tail}"
    return None


def named_act(text: str, start: int, end: int) -> str | None:
    """Act named inside the reference or after the list of articles that continues it."""
    inside = normalise(text[start:end])
    named = next((n for n, p in _ACTS if re.search(rf"\b(?:{p})", inside)), None)
    return named or declared_act(text, end)


def check_act(text: str, start: int, end: int, stored_act: str) -> str:
    """Compare the stored act with the act named in the text."""
    named = named_act(text, start, end)
    if named is None:
        return NOT_DECLARED
    return AGREES if named == stored_act else CONFLICT


def _point_region(text: str, start: int, end: int) -> str:
    inside = normalise(text[start:end])
    core = _CORE.search(inside)
    return normalise(text[max(0, start - 80) : start]) + (inside[: core.start()] if core else "")


def points(text: str, start: int, end: int) -> list[str]:
    """All points named before the part or the article of the reference."""
    match = _POINTS.search(_point_region(text, start, end))
    if not match:
        return []
    return re.findall(r"[а-я](?=[»\"\s,]|$)|\d+(?:\.\d)?", re.sub(r"\s+и\s+", ", ",
                                                                match.group("list")))


def subpoint(text: str, start: int, end: int) -> str | None:
    region = _point_region(text, start, end)
    match = _POINTS.search(region)
    found = _SUBPOINT.search(region[: match.start()] if match else region)
    return found.group("s") if found else None
