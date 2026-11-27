"""Build the reference list from the verified source records.

Inputs are the JSON records in references/sources/ (one file per search cluster). Each
record was checked against a DOI record, the publisher page or the journal site; the
fields `verified_at_url`, `vak_checked_at` and `scopus_wos_checked_at` say where.

Outputs:
    references/references.bib     BibTeX entries of all sources
    references/verification.csv   one row per source: how it was verified and its status
    references/gost.json          key -> reference formatted after GOST R 7.0.100-2018
    references/summary.json       counts and shares used in the self-assessment

Counting rules (also stated in summary.json):
* "recent" sources are scientific publications of 2022-2027; classics (cluster part B1),
  software or model cards, legal acts and policy documents are listed but not counted;
* a source counts as VAK only if the journal's own site or the official list states
  inclusion; a badge on an aggregator page is recorded as secondary evidence and not counted;
* a source counts as Scopus/WoS only if the indexing statement was opened on the journal
  or publisher site; "unverified" is not counted.

Usage:
    python scripts/build_references.py
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "references" / "sources"
OUT = ROOT / "references"
CLUSTERS = ["cluster_A", "cluster_B", "cluster_C1", "cluster_C2", "cluster_D", "cluster_F_tools"]
ACCESSED = "27.11.2026"

# Accepted for publication; not yet in IEEE Xplore (checked 2026-11-27, PROGRESS.md).
OWN_PAPER = {
    "key": "ryzhikova2026semantic",
    "type": "inproceedings",
    "authors": ["Ryzhikova, Daria"],
    "title": "Evaluating Semantic Validity in Legal Knowledge Graph Construction: "
    "Evidence from CrimKG-RU",
    "venue": "2026 IEEE International Multi-Conference on Engineering, Computer and "
    "Information Sciences (SIBIRCON 2026)",
    "publisher": "IEEE",
    "year": 2026,
    "volume": "",
    "issue": "",
    "pages": "",
    "doi": "",
    "url": "",
    "verified_at_url": "acceptance notice of the conference (paper ID 6840)",
    "verified_fields": "title, venue and status from the acceptance notice; co-authors to be "
    "checked by the author; DOI pending publication",
    "scopus_wos": "unverified",
    "scopus_wos_checked_at": "proceedings not yet published",
    "vak": "no",
    "language": "en",
    "note": "accepted for publication",
    "cluster": "own",
    "part": "",
}


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(str(v) for v in value)
    return str(value)


def vak_status(record: dict) -> str:
    """'yes', 'secondary' or 'no' for counting."""
    raw = _text(record.get("vak")).lower()
    if not raw.startswith("yes"):
        return "no"
    evidence = _text(record.get("vak_checked_at")).lower()
    if "secondary" in raw or ("cyberleninka" in evidence and "jour" not in evidence):
        return "secondary"
    return "yes"


def scopus_status(record: dict) -> str:
    raw = _text(record.get("scopus_wos")).lower()
    return "yes" if raw.startswith("yes") else ("unverified" if "unverified" in raw else "no")


def is_recent(record: dict) -> bool:
    year = int(record.get("year") or 0)
    if record.get("part") == "B1" or record.get("type") in ("misc", "book"):
        return False
    return 2022 <= year <= 2027


# -- author names ----------------------------------------------------------------------

_INITIAL = re.compile(r"^(?:[A-ZА-ЯЁ][a-zа-яё]?\.)+$")


def _initials(tokens: list[str]) -> str:
    out = []
    for token in tokens:
        for piece in re.findall(r"[A-ZА-ЯЁ][a-zа-яё]?(?=\.|$)|[A-ZА-ЯЁ][a-zа-яё]+", token):
            if "-" in token and not _INITIAL.match(token):
                out.append("-".join(t[0] + "." for t in token.split("-") if t))
                break
            out.append(piece[:2] + "." if _INITIAL.match(token) else piece[0] + ".")
    return " ".join(out)


def split_name(name: str) -> tuple[str, str]:
    """Return (surname, initials) from 'Surname, Given', 'Фамилия И.О.' or 'И. О. Фамилия'."""
    name = name.strip()
    if "," in name:
        surname, given = (part.strip() for part in name.split(",", 1))
        return surname, _initials(given.split())
    tokens = name.replace(".", ". ").split()
    words = [t for t in tokens if not _INITIAL.match(t)]
    if not words:
        return name, ""
    surname = words[-1] if len(words) > 1 else words[0]
    rest = [t for t in tokens if t is not surname]
    return surname, _initials(rest)


def name_inverted(name: str) -> str:
    surname, initials = split_name(name)
    return f"{surname}, {initials}" if initials else surname


def name_direct(name: str) -> str:
    surname, initials = split_name(name)
    return f"{initials} {surname}".strip()


# -- GOST R 7.0.100-2018 ---------------------------------------------------------------

def _pages(pages: str, russian: bool) -> str:
    pages = _text(pages).replace("--", "–").replace("-", "–")
    if not pages:
        return ""
    if re.fullmatch(r"e?\d+", pages):
        return ("Ст. " if russian else "Art. ") + pages
    return ("С. " if russian else "P. ") + pages


def gost(record: dict) -> str:
    russian = record.get("language") == "ru" or bool(re.search("[А-Яа-я]", record["title"]))
    authors = [a for a in record.get("authors") or [] if a]
    title = record["title"].rstrip(".")
    title_en = record.get("title_en") or record.get("title_en_own") or ""
    if russian and title_en and title_en.lower() != title.lower():
        title = f"{title} [{title_en.rstrip('.')}]"
    if len(authors) <= 3 and authors:
        head = name_inverted(authors[0]) + ". " + title
        resp = ", ".join(name_direct(a) for a in authors)
    else:
        head = title
        shown = authors if len(authors) == 4 else authors[:3]
        resp = ", ".join(name_direct(a) for a in shown)
        if len(authors) > 4:
            resp += " [и др.]" if russian else " [et al.]"
    parts = [f"{head} / {resp}" if resp else head]
    year = str(record.get("year") or "")
    venue = _text(record.get("venue"))
    kind = record.get("type")
    vol, issue = _text(record.get("volume")), _text(record.get("issue"))
    if kind == "book":
        place = record.get("publisher") or ""
        parts.append(f". – {place}, {year}." if place else f". – {year}.")
    elif kind in ("preprint",) or venue.lower().startswith("arxiv"):
        parts.append(f". – {year}. – {venue or 'arXiv'}.")
    elif kind in ("inproceedings", "incollection"):
        publisher = record.get("publisher") or ""
        tail = f" // {venue}. – {publisher + ', ' if publisher else ''}{year}."
        pages = _pages(record.get("pages"), russian)
        parts.append(tail + (f" – {pages}." if pages else ""))
    elif kind == "misc":
        parts.append(f" // {venue}. – {year}." if venue else f". – {year}.")
    else:
        tail = f" // {venue}. – {year}."
        numbering = []
        if vol:
            numbering.append(("Т. " if russian else "Vol. ") + vol)
        if issue:
            numbering.append(("№ " if russian else "No. ") + issue)
        if numbering:
            tail += " – " + ", ".join(numbering) + "."
        pages = _pages(record.get("pages"), russian)
        if pages:
            tail += f" – {pages}."
        parts.append(tail)
    text = "".join(parts)
    if record.get("note") == "accepted for publication":
        text += " – Accepted for publication."
    doi = _text(record.get("doi"))
    url = _text(record.get("url"))
    if doi:
        text += f" – DOI: {doi}."
    elif url:
        accessed = "дата обращения" if russian else "accessed"
        text += f" – URL: {url} ({accessed}: {ACCESSED})."
    return re.sub(r"\.\.+", ".", text.replace(". .", "."))


def gost_act(record: dict) -> str:
    title = record["title_ru"].rstrip(".")
    en = re.sub(r"\s*\(own translation\)", "", record.get("title_en_own") or "").rstrip(".")
    date = record.get("date") or ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        y, m, d = date.split("-")
        date = f"{d}.{m}.{y}"
    number = record.get("number") or ""
    doc_type = record.get("document_type_ru") or ""
    if number and re.fullmatch(r"[\w\-–]+", number):
        doc = f"{doc_type} от {date} № {number}"
    else:
        doc = f"{doc_type} от {date}" if date else doc_type
    edition = _text(record.get("current_edition"))
    match = re.search(r"[Ee]dition of (\d{2}\.\d{2}\.\d{4})", edition)
    ed = f" : ред. от {match.group(1)}" if match else ""
    url = record.get("official_url") or ""
    if not url.startswith("http"):
        url = _first_url(record.get("verified_at_url"))
    text = f"{title} [{en}] : {doc}{ed}."
    if url:
        text += f" – URL: {url} (дата обращения: {ACCESSED})."
    return text


def _first_url(value) -> str:
    for item in value if isinstance(value, list) else [value]:
        if isinstance(item, str) and item.startswith("http"):
            return item.split()[0]
    return ""


# -- BibTeX ------------------------------------------------------------------------------

def _bib_escape(value: str) -> str:
    return value.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")


def bibtex(record: dict) -> str:
    kind = {"preprint": "misc", "incollection": "incollection"}.get(record["type"], record["type"])
    fields = {
        "author": " and ".join(record.get("authors") or []),
        "title": record["title"],
        "year": str(record.get("year") or ""),
        "doi": _text(record.get("doi")),
        "url": _text(record.get("url")),
        "volume": _text(record.get("volume")),
        "number": _text(record.get("issue")),
        "pages": _text(record.get("pages")).replace("-", "--"),
        "publisher": _text(record.get("publisher")),
        "note": record.get("note", ""),
        "language": record.get("language", ""),
    }
    venue = _text(record.get("venue"))
    if kind == "article":
        fields["journal"] = venue
    elif kind in ("inproceedings", "incollection"):
        fields["booktitle"] = venue
    elif venue:
        fields["howpublished"] = venue
    if record.get("title_en"):
        fields["titleaddon"] = record["title_en"]
    body = ",\n".join(
        f"  {k} = {{{_bib_escape(v)}}}" for k, v in fields.items() if v and k != "url"
    )
    if fields["url"]:
        body += f",\n  url = {{{fields['url']}}}"
    return f"@{kind}{{{record['key']},\n{body}\n}}\n"


def bibtex_act(record: dict) -> str:
    return (
        f"@misc{{{record['key']},\n  title = {{{record['title_ru']}}},\n"
        f"  note = {{{record.get('document_type_ru', '')}, {record.get('number', '')}, "
        f"{record.get('date', '')}}},\n  url = {{{record.get('official_url', '')}}}\n}}\n"
    )


# -- main --------------------------------------------------------------------------------

def load() -> tuple[list[dict], list[dict]]:
    records: list[dict] = []
    for name in CLUSTERS:
        for record in json.loads((SOURCES / f"{name}.json").read_text(encoding="utf-8-sig")):
            record["cluster"] = name.removeprefix("cluster_")
            records.append(record)
    records.append(dict(OWN_PAPER))
    # The same work found by two searches is kept once, under the first key.
    seen: dict[str, str] = {}
    unique = []
    for record in records:
        doi = _text(record.get("doi")).lower()
        if doi and doi in seen:
            print(f"duplicate DOI: {record['key']} -> kept {seen[doi]}")
            continue
        if doi:
            seen[doi] = record["key"]
        unique.append(record)
    records = unique
    acts = json.loads((SOURCES / "cluster_E_policy.json").read_text(encoding="utf-8-sig"))
    keys = [r["key"] for r in records] + [a["key"] for a in acts]
    duplicates = {k for k in keys if keys.count(k) > 1}
    if duplicates:
        raise SystemExit(f"duplicate keys: {sorted(duplicates)}")
    return records, acts


def main() -> int:
    records, acts = load()
    rows = []
    for r in records:
        rows.append(
            {
                "key": r["key"],
                "cluster": r["cluster"],
                "category": "recent" if is_recent(r) else (
                    "own" if r["cluster"] == "own" else "classic_or_tool"
                ),
                "year": r.get("year"),
                "type": r.get("type"),
                "language": r.get("language"),
                "title": r["title"],
                "venue": _text(r.get("venue")),
                "doi": _text(r.get("doi")),
                "url": _text(r.get("url")),
                "verified_at": _text(r.get("verified_at_url")),
                "verified_fields": _text(r.get("verified_fields")),
                "vak": vak_status(r),
                "vak_evidence": _text(r.get("vak_checked_at")),
                "scopus_wos": scopus_status(r),
                "scopus_wos_evidence": _text(r.get("scopus_wos_checked_at")),
            }
        )
    for a in acts:
        rows.append(
            {
                "key": a["key"], "cluster": "E", "category": "legal_or_policy",
                "year": (a.get("date") or "")[:4], "type": a.get("type"), "language": "ru",
                "title": a["title_ru"], "venue": a.get("document_type_ru", ""), "doi": "",
                "url": a.get("official_url", ""), "verified_at": _text(a.get("verified_at_url")),
                "verified_fields": _text(a.get("verified_fields")), "vak": "", "vak_evidence": "",
                "scopus_wos": "", "scopus_wos_evidence": "",
            }
        )
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    (OUT / "verification.csv").write_text("﻿" + buf.getvalue(), encoding="utf-8")

    bib = "".join(bibtex(r) + "\n" for r in records) + "".join(bibtex_act(a) + "\n" for a in acts)
    (OUT / "references.bib").write_text(bib, encoding="utf-8")

    formatted = {r["key"]: gost(r) for r in records}
    formatted.update({a["key"]: gost_act(a) for a in acts})
    (OUT / "gost.json").write_text(
        json.dumps(formatted, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    recent = [row for row in rows if row["category"] == "recent"]
    n = len(recent)
    vak = sum(row["vak"] == "yes" for row in recent)
    scopus = sum(row["scopus_wos"] == "yes" for row in recent)
    summary = {
        "rules": __doc__.split("Counting rules (also stated in summary.json):")[1]
        .split("Usage:")[0].strip(),
        "sources_total": len(rows),
        "recent_scientific_2022_2027": n,
        "classics_tools_own": sum(row["category"] in ("classic_or_tool", "own") for row in rows),
        "legal_and_policy": len(acts),
        "vak_confirmed": vak,
        "vak_secondary_evidence_only": sum(row["vak"] == "secondary" for row in recent),
        "vak_share": vak / n if n else None,
        "scopus_wos_confirmed": scopus,
        "scopus_wos_unverified": sum(row["scopus_wos"] == "unverified" for row in recent),
        "scopus_wos_share": scopus / n if n else None,
        "recent_by_cluster": {
            c: sum(row["cluster"] == c for row in recent) for c in ("A", "B", "C1", "C2", "D")
        },
        "recent_by_language": {
            lang: sum(row["language"] == lang for row in recent) for lang in ("en", "ru")
        },
        "preprints_among_recent": sum(row["type"] == "preprint" for row in recent),
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "rules"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
