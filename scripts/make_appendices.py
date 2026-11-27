"""Write the generated appendices of the thesis from the code and the results files.

* Appendix C: trigger lexicon of the contextual rules (from the lexicon module) and the
  prompt template of the local LLM, shown on an artificial decision.
* Appendix E: documents by region and instance level (corpus statistics).

The drafts are written to thesis/ (local only). Run after the results are updated.

Usage:
    python scripts/make_appendices.py
"""

from __future__ import annotations

import json
from pathlib import Path

from crimkg_assertions.assertions import extract_assertions
from crimkg_assertions.methods import lexicon, llm

ROOT = Path(__file__).resolve().parents[1]
THESIS = ROOT / "thesis"
STATS = ROOT / "results" / "20261127_corpus_stats_v1.json"

ARTIFICIAL = (
    "ПРИГОВОР Именем Российской Федерации. Энский районный суд в составе председательствующего "
    "судьи П., рассмотрев уголовное дело в отношении А., ранее не судимого, установил: А. "
    "совершил кражу. Государственный обвинитель просил назначить наказание в виде лишения "
    "свободы на 2 года. приговорил: признать А. виновным в совершении преступления, "
    "предусмотренного п. «в» ч. 2 ст. 158 УК РФ, и назначить ему наказание в виде "
    "обязательных работ на срок 300 часов."
)


def esc(text: str) -> str:
    return text.replace("|", "\\|")


def appendix_c() -> str:
    lines = [
        "# APPENDIX C",
        "",
        "## Trigger lexicon of the contextual rules and prompt template of the local model",
        "",
        "Table C.1 lists the triggers of version 1 of the lexicon "
        "(`src/crimkg_assertions/methods/lexicon.py`; exported to "
        "`results/20261127_trigger_lexicon_v1.csv`). Patterns are regular expressions applied "
        "to normalised text; `before` triggers are searched before the evidence span, `after` "
        "triggers after it; the distance is the maximum number of characters between the "
        "trigger and the span. `_REVIEWED` marks a trigger whose status is resolved from the "
        "review outcome of the decision.",
        "",
        "Table C.1 – Trigger lexicon of the contextual rules",
        "",
        "| Name | Status | Direction | Distance | Restricted to | Pattern |",
        "|---|---|---|---|---|---|",
    ]
    for row in lexicon.export():
        lines.append(
            f"| {row['name']} | `{row['status']}` | {row['direction']} | {row['max_distance']} "
            f"| {esc(row['restricted_to']) or '—'} | `{esc(row['pattern'])}` |"
        )
    assertion = extract_assertions("example", ARTIFICIAL)[0]
    prompt = llm.build_prompt(ARTIFICIAL, assertion)
    lines += [
        "",
        "The prompt of the local LLM (version `" + llm.PROMPT_VERSION + "`) is shown below for "
        "the first penalty of an artificial verdict written for this appendix. The system "
        "message is:",
        "",
        "```text",
        llm.SYSTEM,
        "```",
        "",
        "The user message is:",
        "",
        "```text",
        prompt,
        "```",
        "",
    ]
    return "\n".join(lines)


def appendix_e() -> str:
    stats = json.loads(STATS.read_text(encoding="utf-8"))
    by_region = stats["documents_by_region"]
    by_instance = stats.get("documents_by_region_and_instance", {})
    lines = [
        "# APPENDIX E",
        "",
        "## Additional tables",
        "",
        "Table E.1 – Documents of the corpus by region and instance level (structural heuristics)",
        "",
        "| Region | Documents | First instance | Appellate | Cassation and supervisory |",
        "|---|---|---|---|---|",
    ]
    for region, n in by_region.items():
        inst = by_instance.get(region, {})
        lines.append(
            f"| {region} | {n:,} | {inst.get('FIRST', 0):,} | {inst.get('APPELLATE', 0):,} "
            f"| {inst.get('CASSATION', 0) + inst.get('SUPERVISORY', 0):,} |"
        )
    lines += [
        "",
        "<!-- Table E.1: results/20261127_corpus_stats_v1.json, documents_by_region and "
        "documents_by_region_and_instance -->",
        "",
        "Table E.2 – Per-status precision, recall and F1 of the multi-class methods on the test "
        "pool of the main regions",
        "",
        "| Status | Contextual rules P / R / F1 | Classifier P / R / F1 "
        "| Local LLM P / R / F1 | Support |",
        "|---|---|---|---|---|",
    ]
    for status in lexicon.PRIORITY[:-1] + ("IMPOSED",):
        mark = "[[PENDING-GOLD]]" if status == lexicon.PRIORITY[0] else ""
        lines.append(f"| `{status}` | {mark} | | | |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    (THESIS / "appendix_c.md").write_text(appendix_c(), encoding="utf-8")
    (THESIS / "appendix_e.md").write_text(appendix_e(), encoding="utf-8")
    print("written: thesis/appendix_c.md, thesis/appendix_e.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
