"""Streaming access to the local document corpus.

The corpus is a JSON Lines file with one court decision per line (schema in
docs/data_access.md). It contains personal data and is never part of the repository. The
functions below read it one document at a time, so memory use does not depend on the corpus
size, and they never print or log document text.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

CORPUS_ENV = "CRIMKG_CORPUS"

#: Year in a case number: four digits after a slash, else two digits after the last slash.
_CASE_YEAR = re.compile(r"/20(?P<year>[0-2]\d)(?!\d)")
_CASE_YEAR_SHORT = re.compile(r"/(?P<year>[0-2]\d)(?!\d)(?!.*/)")
_ARTICLE = re.compile(r"Статья\s+(?P<article>\d+(?:\.\d+)?)(?:\s+Часть\s+(?P<part>\d+(?:\.\d+)?))?")


@dataclass(frozen=True)
class Document:
    doc_id: str
    region: str
    court: str
    case_types: tuple[str, ...]
    text: str
    group: str
    year: int | None = None

    @property
    def article_parts(self) -> tuple[tuple[str, str], ...]:
        """(article, part) pairs of the Criminal Code from court metadata, part '' if absent."""
        return tuple(p for p in (parse_case_type(c) for c in self.case_types) if p)


def parse_case_type(case_type: str) -> tuple[str, str] | None:
    """Parse court metadata such as 'Статья 158 Часть 2 п. в' into ('158', '2').

    Entries that refer to the Criminal Procedure Code ('УПК РФ: Статья 125') are not
    articles of the Criminal Code and give None.
    """
    if "УПК" in case_type:
        return None
    match = _ARTICLE.search(case_type)
    if not match:
        return None
    return match.group("article"), match.group("part") or ""


def registration_year(case_number: str) -> int | None:
    """Year of registration in a case number: '1-23/2015' or '22-456/15' gives 2015.

    A case registered again keeps its earlier number in brackets ('1-12/2016 (1-345/2015;)');
    the first number is the current one.
    """
    number = case_number or ""
    match = _CASE_YEAR.search(number) or _CASE_YEAR_SHORT.search(number)
    return 2000 + int(match.group("year")) if match else None


def group_key(court: str, case_number: str) -> str:
    """Hashed identifier of a court case: decisions with one case number stay together."""
    return hashlib.sha256(f"{court}|{case_number}".encode()).hexdigest()[:16]


def corpus_path(explicit: str | os.PathLike | None = None) -> Path:
    """Path of the corpus file: the argument, or the CRIMKG_CORPUS environment variable."""
    value = explicit or os.environ.get(CORPUS_ENV)
    if not value:
        raise SystemExit(f"corpus path is not set: pass --corpus or set {CORPUS_ENV}")
    path = Path(value)
    if not path.is_file():
        raise SystemExit("corpus file not found")
    return path


def in_fraction(doc_id: str, fraction: float, seed: int = 0) -> bool:
    """Deterministic nested subsets: a document in the 10% subset is also in the 25% one."""
    if fraction >= 1:
        return True
    h = hashlib.sha256(f"{seed}|{doc_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64 < fraction


def iter_documents(
    path: Path, fraction: float = 1.0, seed: int = 0, doc_ids: set[str] | None = None
) -> Iterator[Document]:
    """Yield documents, optionally a deterministic fraction or a given set of identifiers."""
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():
                continue
            raw = json.loads(line)
            doc_id = raw["doc_id"]
            if doc_ids is not None and doc_id not in doc_ids:
                continue
            if not in_fraction(doc_id, fraction, seed):
                continue
            yield Document(
                doc_id=doc_id,
                region=raw.get("region") or "",
                court=raw.get("court") or "",
                case_types=tuple(raw.get("case_types") or ()),
                text=raw.get("text") or "",
                group=group_key(raw.get("court") or "", raw.get("case_number") or doc_id),
                year=registration_year(raw.get("case_number") or ""),
            )
