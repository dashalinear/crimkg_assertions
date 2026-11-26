"""Baseline pipeline: outcome and penalty extraction of CrimKG-RU, loader v4.2.

The regular expressions and function bodies below are copied without changes from the
graph loader that populated the CrimKG-RU snapshot of 2026-11-03:

    court_graph_v4_2_loader.py
    SHA-256 c1fd4dd3ce48d1cdee5caba87fc58be5b56286216bdca02aa95ed9ba828ec209

Only the parts needed to reproduce outcome and penalty assertions are kept. The rest of the
loader (person and location extraction, Neo4j writes) is not part of this repository.
Unlike the loader, importing this module has no side effects: no NLP models are loaded, no
database connection or credentials are required.

Offsets are Python string indices into the cleaned decision text.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional

# Version strings written by the loader into assertion provenance.
EXTRACTOR_VERSION = "court_graph_v4.1"
PIPELINE_VERSION = "legalgraph_ru_v4.1"
SOURCE_SHA256 = "c1fd4dd3ce48d1cdee5caba87fc58be5b56286216bdca02aa95ed9ba828ec209"


# Identifiers --------------------------------------------------------------------------

def stable_id(*parts: Any) -> str:
    value = "||".join("" if part is None else str(part) for part in parts)
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


# Outcome and penalty patterns ---------------------------------------------------------

RE_OUTCOME_CONVICTION = re.compile(
    r"\bпризнать\s+(?:[А-ЯЁ][а-яё]+\s+){0,3}"
    r"виновн(?:ым|ой|ыми)\b"
    r"|\bобвинительный\s+приговор\b",
    re.IGNORECASE,
)

RE_OUTCOME_ACQUITTAL = re.compile(
    r"\bоправдать\b|\bоправдательный\s+приговор\b",
    re.IGNORECASE,
)

RE_OUTCOME_TERMINATION = re.compile(
    r"\bуголовное\s+дело\s+прекратить\b"
    r"|\bпрекратить\s+уголовное\s+дело\b",
    re.IGNORECASE,
)

RE_OUTCOME_RETURN = re.compile(
    r"\bвернуть\s+уголовное\s+дело\s+прокурор\w*\b",
    re.IGNORECASE,
)

RE_PRISON = re.compile(
    r"лишени[ея]\s+свободы"
    r"(?:\s+сроком)?\s+на\s+"
    r"(?P<years>\d+)\s*(?:год|года|лет)?"
    r"(?:\s+(?P<months>\d+)\s*(?:месяц|месяца|месяцев))?",
    re.IGNORECASE,
)

RE_FINE = re.compile(
    r"штраф(?:а|ом)?\s+"
    r"(?:в\s+размере\s+)?"
    r"(?P<amount>[\d\s]+)\s*(?:руб(?:лей|ля|ль)?\.?)",
    re.IGNORECASE,
)

RE_CORRECTIONAL_LABOR = re.compile(
    r"\bисправительных\s+работ\b",
    re.IGNORECASE,
)

RE_COMPULSORY_LABOR = re.compile(
    r"\bобязательных\s+работ\b",
    re.IGNORECASE,
)

RE_RESTRICTION_OF_FREEDOM = re.compile(
    r"\bограничени[ея]\s+свободы\b",
    re.IGNORECASE,
)

RE_SUSPENDED = re.compile(
    r"\bусловн(?:о|ым|ая|ое)\b",
    re.IGNORECASE,
)


# Extraction ---------------------------------------------------------------------------

def extract_case_outcome(text: str) -> Optional[Dict[str, Any]]:
    patterns = [
        ("ACQUITTAL", RE_OUTCOME_ACQUITTAL),
        ("TERMINATION", RE_OUTCOME_TERMINATION),
        ("RETURN_TO_PROSECUTOR", RE_OUTCOME_RETURN),
        ("CONVICTION", RE_OUTCOME_CONVICTION),
    ]

    for outcome_type, pattern in patterns:
        match = pattern.search(text)

        if match:
            return {
                "outcome_type": outcome_type,
                "raw_text": match.group(0),
                "char_start": match.start(),
                "char_end": match.end(),
                "extractor": "regex_case_outcome_v4",
                "extractor_version": EXTRACTOR_VERSION,
                "confidence": 0.65,
                "outcome_scope": "DOCUMENT_MENTION",
                "primary_outcome": False,
            }

    return None


def extract_sentences(text: str) -> List[Dict[str, Any]]:
    sentences = []

    for match in RE_PRISON.finditer(text):
        years = int(match.group("years") or 0)
        months = int(match.group("months") or 0)

        context_end = min(len(text), match.end() + 100)
        context = text[match.start():context_end]

        sentences.append(
            {
                "penalty_type": "IMPRISONMENT",
                "term_months": years * 12 + months,
                "fine_rub": None,
                "suspended": bool(RE_SUSPENDED.search(context)),
                "sentence_scope": "DOCUMENT_MENTION",
                "primary_sentence": False,
                "raw_text": match.group(0),
                "char_start": match.start(),
                "char_end": match.end(),
                "extractor": "regex_sentence_v4",
                "extractor_version": EXTRACTOR_VERSION,
                "confidence": 0.85,
            }
        )

    for match in RE_FINE.finditer(text):
        digits = re.sub(r"\D", "", match.group("amount") or "")
        fine_rub = int(digits) if digits else None

        sentences.append(
            {
                "penalty_type": "FINE",
                "term_months": None,
                "fine_rub": fine_rub,
                "suspended": False,
                "sentence_scope": "DOCUMENT_MENTION",
                "primary_sentence": False,
                "raw_text": match.group(0),
                "char_start": match.start(),
                "char_end": match.end(),
                "extractor": "regex_sentence_v4",
                "extractor_version": EXTRACTOR_VERSION,
                "confidence": 0.85,
            }
        )

    for penalty_type, pattern in [
        ("CORRECTIONAL_LABOR", RE_CORRECTIONAL_LABOR),
        ("COMPULSORY_LABOR", RE_COMPULSORY_LABOR),
        ("RESTRICTION_OF_FREEDOM", RE_RESTRICTION_OF_FREEDOM),
    ]:
        for match in pattern.finditer(text):
            context_end = min(len(text), match.end() + 100)
            context = text[match.start():context_end]

            sentences.append(
                {
                    "penalty_type": penalty_type,
                    "term_months": None,
                    "fine_rub": None,
                    "suspended": bool(RE_SUSPENDED.search(context)),
                    "sentence_scope": "DOCUMENT_MENTION",
                    "primary_sentence": False,
                    "raw_text": match.group(0),
                    "char_start": match.start(),
                    "char_end": match.end(),
                    "extractor": "regex_sentence_v4",
                    "extractor_version": EXTRACTOR_VERSION,
                    "confidence": 0.75,
                }
            )

    result = []
    seen = set()

    for item in sentences:
        key = (
            item["penalty_type"],
            item["char_start"],
            item["char_end"],
            item["raw_text"],
        )

        if key in seen:
            continue

        result.append(item)
        seen.add(key)

    return result


# Assertion identifiers as stored in the graph -----------------------------------------

def prepare_outcome(
    case_id: str,
    outcome: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    if not outcome:
        return None

    outcome_id = stable_id(
        "outcome",
        case_id,
        outcome["outcome_type"],
        outcome["char_start"],
        outcome["char_end"],
        outcome["raw_text"],
    )

    return {
        **outcome,
        "outcome_id": outcome_id,
    }


def prepare_sentences(
    case_id: str,
    sentences: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    result = []

    for item in sentences:
        sentence_id = stable_id(
            "sentence",
            case_id,
            item["penalty_type"],
            item["char_start"],
            item["char_end"],
            item["raw_text"],
        )

        result.append(
            {
                **item,
                "sentence_id": sentence_id,
            }
        )

    return result
