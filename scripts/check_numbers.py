"""Check the numbers of the thesis drafts against the registry of results.

A number in the text is linked to the registry by an HTML comment placed right after the
sentence that contains it:

    ... only 3,397 of 31,871 penalty assertions <!-- num: penalties_appellate_operative,
    penalties_appellate_total -->

For every key in a comment the check requires that the key exists in
results/<date>_thesis_numbers_v1.json and that its value, written in the usual format
(thousands separated by commas, decimals with a point), occurs in the text of the same
paragraph before the comment. It also lists numbers of three or more digits that are not
covered by any comment (years, article numbers and citations excluded) so that they can be
reviewed by hand, and counts the [[PENDING-...]] markers.

The LaTeX preprint (thesis/preprint/*.tex) is checked in the same way: a comment
"% num: key, key" or "% design: path" at the end of a line plays the role of the HTML comment,
and \\pending{...} is counted as a marker.

The output table (claim - key - value - source file - formula) is written to
build/claims_table_v1.csv (local, it quotes the drafts); it is the table checked by OSA.Edu.

Usage:
    python scripts/check_numbers.py [--strict]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THESIS = ROOT / "thesis"
REGISTRY = ROOT / "results" / "20261127_thesis_numbers_v1.json"
CLAIMS = ROOT / "build" / "claims_table_v1.csv"  # contains sentences of the drafts: local only

COMMENT = re.compile(r"<!--\s*num:\s*(?P<keys>[^>]*?)\s*-->")
#: Constants of the code or of the design, cited with the file that defines them.
CODE = re.compile(r"<!--\s*(?:code|design|source):\s*(?P<path>[^>]*?)\s*-->")
PENDING = re.compile(r"\[\[PENDING-[A-Z]+:[^\]]*\]\]")
NUMBER = re.compile(
    r"(?<![\w.@/-])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])"
    r"|(?<![\w.@/-])\d{3,}(?:\.\d+)?(?![\w])"
)
IGNORE_CONTEXT = re.compile(
    r"Art\.|Article|Arts\.|No\.|Decree|Law|Federal|ст\.|№|Table|Figure|Section|Chapter"
)


def formats(value) -> set[str]:
    if isinstance(value, bool) or value is None:
        return set()
    if isinstance(value, int):
        return {str(value), f"{value:,}"}
    if isinstance(value, float):
        out = {str(value), f"{value:,}", f"{value:.1f}", f"{value:.2f}", f"{value:.3f}"}
        if value.is_integer():
            out |= {str(int(value)), f"{int(value):,}"}
        return out
    return {str(value)}


def paragraphs(text: str) -> list[str]:
    return [p for p in re.split(r"\n\s*\n", text) if p.strip()]


TEX_NUM = re.compile(r"(?<!\\)%\s*(num|code|design|source):\s*(.*)$", re.M)
TEX_COMMENT = re.compile(r"(?<!\\)%.*$", re.M)
TEX_PENDING = re.compile(r"\\pending\{")


def tex_to_checkable(text: str) -> str:
    """Turn the line comments of a LaTeX file into the HTML comments used by the drafts."""
    text = TEX_NUM.sub(lambda m: f" <!-- {m.group(1)}: {m.group(2).strip()} -->", text)
    return TEX_COMMENT.sub("", text)


def sources() -> list[Path]:
    return sorted(THESIS.glob("*.md")) + sorted(THESIS.glob("preprint/*.tex"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--strict", action="store_true", help="fail on uncovered numbers")
    args = parser.parse_args(argv)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    problems, uncovered, claims, literature = [], [], [], 0
    pending_total = 0
    for path in sources():
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".tex":
            pending_total += len(TEX_PENDING.findall(text))
            text = tex_to_checkable(text)
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        pending_total += len(PENDING.findall(text))
        name = path.relative_to(THESIS).as_posix()
        for para in paragraphs(text):
            covered: set[str] = set()
            last = 0
            for match in COMMENT.finditer(para):
                before = para[last : match.start()]
                plain = COMMENT.sub("", before).replace("−", "-")  # typographic minus
                for key in (k.strip() for k in match.group("keys").split(",") if k.strip()):
                    entry = registry.get(key)
                    if entry is None:
                        problems.append(f"{name}: unknown key {key}")
                        continue
                    shown = formats(entry["value"])
                    found = next((s for s in sorted(shown, key=len, reverse=True)
                                  if s and s in plain), None)
                    if shown and found is None:
                        problems.append(f"{name}: {key}={entry['value']} not in sentence")
                    if found:
                        covered.add(found)
                    sentence = re.sub(r"\s+", " ", plain.strip())[-220:]
                    claims.append({"file": f"thesis/{name}", "claim": sentence, "key": key,
                                   "value": entry["value"], "source": f"results/{entry['source']}"
                                   if not entry["source"].startswith("..") else
                                   entry["source"].removeprefix("../"),
                                   "formula": entry["formula"]})
                last = match.end()
            last = 0
            for match in CODE.finditer(para):
                segment = COMMENT.sub("", CODE.sub("", para[last : match.start()]))
                for number in NUMBER.finditer(segment):
                    covered.add(number.group(0))
                    claims.append({"file": f"thesis/{name}",
                                   "claim": re.sub(r"\s+", " ", segment.strip())[-220:],
                                   "key": "(constant)", "value": number.group(0),
                                   "source": match.group("path"), "formula": "defined in source"})
                last = match.end()
            body = CODE.sub("", COMMENT.sub("", para))
            if body.lstrip().startswith(("#", "|", "Table ", "Figure ")):
                continue
            for number in NUMBER.finditer(body):
                token = number.group(0)
                if token in covered:
                    continue
                if IGNORE_CONTEXT.search(body[max(0, number.start() - 30) : number.start()]):
                    continue
                if re.fullmatch(r"(19|20)\d\d", token):
                    continue
                window = body[max(0, number.start() - 300) : number.end() + 600]
                if "[@" in window or "\\cite{" in window:
                    literature += 1  # a figure reported by a cited source
                    continue
                context = body[max(0, number.start() - 60) : number.end() + 20]
                uncovered.append(f"{name}: {token} | {context!r}")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["file", "claim", "key", "value", "source", "formula"],
                            lineterminator="\n")
    writer.writeheader()
    writer.writerows(claims)
    CLAIMS.write_text("﻿" + buf.getvalue(), encoding="utf-8")
    print(f"claims checked: {len(claims)}; problems: {len(problems)}; "
          f"numbers attributed to cited sources: {literature}; "
          f"uncovered numbers: {len(uncovered)}; PENDING markers: {pending_total}")
    for line in problems + (["-- uncovered --"] + uncovered if uncovered else []):
        print(line)
    return 1 if problems or (args.strict and uncovered) else 0


if __name__ == "__main__":
    raise SystemExit(main())
