"""Build the preprint PDF with a bibliography of the cited sources in Latin script.

The bibliography is generated from the verified records in references/sources/: Russian
authors, venues and legal acts are given by the English fields of the records and marked
"in Russian" where the source itself is in Russian. The preprint text is a local draft; the
output is build/preprint/main.pdf. Needs a LaTeX distribution with pdflatex and bibtexu.

Usage:
    python scripts/build_preprint.py [--bin <folder with pdflatex>]
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
from pathlib import Path

from build_references import _text, bibtex, load

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "thesis" / "preprint"
OUT = ROOT / "build" / "preprint"

CYRILLIC = re.compile(r"[А-Яа-яЁё]")
MONTHS = ("Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.",
          "Nov.", "Dec.")


def cited_keys(tex: str) -> set[str]:
    tex = re.sub(r"(?<!\\)%.*", "", tex)
    return {k.strip() for m in re.findall(r"\\cite\{([^}]*)\}", tex) for k in m.split(",")}


def latin_record(record: dict) -> dict:
    """Copy of a record with the English fields in place of the Cyrillic ones."""
    out = dict(record)
    if any(CYRILLIC.search(a) for a in record.get("authors") or []):
        out["authors"] = record["authors_en"]
    # "Surname I." without a comma would be read by BibTeX as a surname "I."
    out["authors"] = [re.sub(r"^([^\s,]+)\s+((?:[A-Z]\.\s*)+)$", r"\1, \2", a).strip()
                      for a in out.get("authors") or []]
    if CYRILLIC.search(record["title"]):
        bracketed = re.search(r"\[([^\]]+)\]\s*$", record["title"])
        out["title"] = bracketed.group(1) if bracketed else record["title_en"]
        out["note"] = "in Russian"
    if CYRILLIC.search(_text(record.get("venue"))):
        out["venue"] = record["venue_en"]
    out["title"] = "{" + out["title"] + "}"  # keeps the capitals of names
    if out.get("doi"):
        out["url"] = ""  # the DOI is enough
    out["title_en"] = out["language"] = ""
    return out


def latin_act(act: dict) -> str:
    title = re.sub(r"\s*\(own translation\)", "", act["title_en_own"])
    year, month, day = act["date"].split("-")
    number = act["number"].replace("ФЗ", "FZ")
    return (
        f"@misc{{{act['key']},\n  title = {{{{{title}}}}},\n"
        f"  howpublished = {{Federal Law No. {number} of {MONTHS[int(month) - 1]} {int(day)}, "
        f"{year}}},\n  note = {{in Russian}},\n  url = {{{act['official_url']}}}\n}}\n"
    )


def bibliography(keys: set[str]) -> str:
    records, acts = load()
    entries = {r["key"]: bibtex(latin_record(r)) for r in records if r["key"] in keys}
    entries |= {a["key"]: latin_act(a) for a in acts if a["key"] in keys}
    missing = keys - set(entries)
    if missing:
        raise SystemExit(f"cited keys without a verified record: {sorted(missing)}")
    text = "\n".join(entries[k] for k in sorted(entries))
    if CYRILLIC.search(text):
        bad = [k for k, e in entries.items() if CYRILLIC.search(e)]
        raise SystemExit(f"entries with Cyrillic text: {bad}")
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bin", type=Path, help="folder with pdflatex and bibtexu")
    args = parser.parse_args(argv)
    path = os.pathsep.join(filter(None, [str(args.bin or ""), os.environ["PATH"]]))
    tools = {t: shutil.which(t, path=path) for t in ("pdflatex", "bibtexu")}
    if not all(tools.values()):
        raise SystemExit("pdflatex or bibtexu not found: pass --bin")
    OUT.mkdir(parents=True, exist_ok=True)
    tex = (SOURCE / "main.tex").read_text(encoding="utf-8")
    (OUT / "main.tex").write_text(tex, encoding="utf-8")
    (OUT / "references.bib").write_text(bibliography(cited_keys(tex)), encoding="utf-8")
    latex = [tools["pdflatex"], "-interaction=nonstopmode", "main.tex"]
    for command in (latex, [tools["bibtexu"], "main"], latex, latex):
        subprocess.run(command, cwd=OUT, capture_output=True, check=False)
    log = (OUT / "main.log").read_text(encoding="utf-8", errors="replace")
    problems = re.findall(r"^!.*|^.*undefined.*$|^Missing character.*|^Overfull.*", log, re.M)
    print("\n".join(dict.fromkeys(problems)))
    written = re.search(r"Output written on .*?\((\d+) pages", log, re.S)
    print(f"pages: {written.group(1) if written else 'no PDF'}")
    return 1 if not written or any(p.startswith("!") for p in problems) else 0


if __name__ == "__main__":
    raise SystemExit(main())
