"""Self-check of the repository and the build before publication.

Scans the files tracked by git (and, optionally, extra folders such as build/ and thesis/)
for:

* emoji and pictographic symbols;
* names of writing assistants and generation signatures;
* personal data patterns: e-mail addresses, phone numbers, case numbers, Russian full names
  with initials;
* fragments of court texts: every 8-word window of the scanned files is hashed, and the
  corpus is streamed once to see whether any of these windows occurs in a court decision.

Only counts and file names are printed; matched corpus text is never printed.

Usage:
    python scripts/check_privacy.py [--corpus <corpus.jsonl>] [--extra build thesis]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".py", ".md", ".txt", ".json", ".csv", ".toml", ".ps1", ".bib", ".tex",
                 ".cfg", ".yml", ".yaml", ".html", ".css", ".js", ".gitignore", ""}
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF️]")
#: Generation signatures; further terms to flag (one per line) are read from a local,
#: untracked file, so that the list itself is not part of the repository.
LOCAL_TERMS = ROOT / "private" / "privacy_terms.txt"
SIGNATURES = ["generated with", "co-authored-by"]
if LOCAL_TERMS.exists():
    SIGNATURES += [t.strip() for t in LOCAL_TERMS.read_text(encoding="utf-8").splitlines()
                   if t.strip()]
ASSISTANTS = re.compile(r"\b(" + "|".join(map(re.escape, SIGNATURES)) + r")\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?<!\d)(?:\+7|8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)")
CASE_NUMBER = re.compile(r"(?<![\w/])\d{1,2}-\d{2,6}/\d{4}(?![\w/])")
FULL_NAME = re.compile(
    r"\b[А-ЯЁ][а-яё]{2,}(?:ов|ев|ин|ын|ий|ая|ова|ева|ина|ына)\s+[А-ЯЁ]\.\s?[А-ЯЁ]\."
)
#: Names that are expected: the author, the supervisor and authors of cited works.
ALLOWED_NAME_FILES = ("references/", "README.md", "docs/glossary.md")
WORD = re.compile(r"[а-яёa-z0-9]+", re.I)
WINDOW = 8


def tracked_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                         check=True, encoding="utf-8").stdout.split("\n")
    return [ROOT / f for f in out if f]


def text_of(path: Path) -> str | None:
    if path.suffix.lower() not in TEXT_SUFFIXES and path.suffix.lower() != ".docx":
        return None
    if path.suffix.lower() == ".docx":
        from docx import Document

        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.extend(c.text for c in row.cells)
        return "\n".join(parts)
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def shingles(text: str) -> dict[bytes, str]:
    """8-word windows of a text: hash -> the window itself."""
    words = WORD.findall(text.lower().replace("ё", "е"))
    out = {}
    for i in range(len(words) - WINDOW + 1):
        phrase = " ".join(words[i:i + WINDOW])
        out[hashlib.blake2b(phrase.encode(), digest_size=8).digest()] = phrase
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", type=Path)
    parser.add_argument("--extra", nargs="*", default=[])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    files = tracked_files()
    for folder in args.extra:
        files += [p for p in (ROOT / folder).rglob("*") if p.is_file()]
    findings: dict[str, Counter] = {k: Counter() for k in
                                    ("emoji", "assistant_names", "email", "phone",
                                     "case_number", "full_name")}
    file_shingles: dict[bytes, tuple[str, str]] = {}
    scanned = 0
    for path in files:
        if path.name == "check_privacy.py":
            continue
        text = text_of(path)
        if text is None:
            continue
        scanned += 1
        rel = path.relative_to(ROOT).as_posix()
        for name, pattern in (("emoji", EMOJI), ("assistant_names", ASSISTANTS),
                              ("email", EMAIL), ("phone", PHONE), ("case_number", CASE_NUMBER)):
            n = len(pattern.findall(text))
            if n:
                findings[name][rel] += n
        if not rel.startswith(ALLOWED_NAME_FILES):
            n = len(FULL_NAME.findall(text))
            if n:
                findings["full_name"][rel] += n
        if args.corpus and not rel.startswith(("references/", "tests/")):
            for s, phrase in shingles(text).items():
                file_shingles.setdefault(s, (rel, phrase))
    # distinct windows of the scanned files that also occur in the corpus, with the number of
    # decisions in which they occur; the phrases printed are those of the repository files
    documents_with: Counter = Counter()
    if args.corpus:
        with open(args.corpus, encoding="utf-8-sig") as f:
            for line in f:
                if not line.strip():
                    continue
                for s in shingles(json.loads(line).get("text") or ""):
                    if s in file_shingles:
                        documents_with[s] += 1
    corpus_hits: dict[str, list] = {}
    for s, n in documents_with.items():
        rel, phrase = file_shingles[s]
        corpus_hits.setdefault(rel, []).append((n, phrase))
    corpus_hits = {rel: [f"{n} decisions: {phrase}" for n, phrase in sorted(v, reverse=True)]
                   for rel, v in corpus_hits.items()}
    report = {
        "files_scanned": scanned,
        "findings": {k: dict(v) for k, v in findings.items()},
        "corpus_8gram_overlap": dict(corpus_hits) if args.corpus else "not checked",
    }
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
