"""Apply the refinement rules to the whole corpus and count what they change.

Penalties are extracted by the baseline, which reproduces the graph. Participations,
locations and provisions are taken from an export of the graph with offsets and without
text: JSON Lines with the fields `case_id`, `kind` (PARTICIPATION, HAS_LOCATION,
MENTIONS_PROVISION), `target_id`, `start` and `end`. The graph is not changed.

The report contains counts only. They show how often a rule gives a value that differs from
the graph, not how often the rule is right; the accuracy is measured on a manually checked
sample. With `--sample` a private sample for this check is written (see
`crimkg_assertions.refine.sample`).

Usage:
    python -m crimkg_assertions.experiments.refine_corpus --corpus <corpus.jsonl> \
        --evidence <evidence.jsonl> --out results/<date>_refinement_v1.json \
        [--sample annotation/private/refinement_v1]
"""

from __future__ import annotations

import argparse
import os
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from crimkg_assertions import __version__, structure
from crimkg_assertions.assertions import PENALTY, extract_assertions
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.io_utils import code_revision, console_utf8, iter_jsonl, utc_now, write_json
from crimkg_assertions.refine import location, provision, sample, stage, values
from crimkg_assertions.textutil import normalise

KINDS = ("PARTICIPATION", "HAS_LOCATION", "MENTIONS_PROVISION")
MAX_WORKERS = 6


def split_provision(target_id: str) -> tuple[str, str, str, str]:
    """Act, article, part and point of a provision identifier of the graph."""
    parts = (target_id.split("|") + ["", "", "", ""])[:4]
    return parts[0], parts[1], parts[2], parts[3]


def load_evidence(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = defaultdict(lambda: {k: [] for k in KINDS})
    for r in iter_jsonl(path):
        if r["kind"] in KINDS:
            target = r["target_id"] if r["kind"] == "MENTIONS_PROVISION" else ""
            out[r["case_id"]][r["kind"]].append((target, r["start"], r["end"]))
    return dict(out)


def refine_document(doc_id: str, text: str, court: str, evidence: dict,
                    draw: bool) -> tuple[Counter, list[dict]]:
    """Counts for one document and, if `draw`, the candidates of the check sample."""
    c: Counter = Counter()
    rows: list[dict] = []
    norm = normalise(text)

    def candidate(task: str, start: int, end: int, stratum: str, shown: str, rule: str) -> None:
        if draw:
            rows.append(sample.candidate(doc_id, text, task, start, end, stratum, shown, rule))

    s = structure.analyze(text, court)
    st = stage.detect_stage(text, s)
    c["documents", "all"] += 1
    c["documents_by_stage", st] += 1
    c["participations_by_stage", st] += len(evidence.get("PARTICIPATION", ()))
    candidate("stage", 0, 0, st, "", st)

    for a in extract_assertions(doc_id, text):
        if a.kind != PENALTY:
            continue
        v = values.refine(text, a.value_type, a.char_start, a.char_end, norm)
        c["penalties", a.value_type] += 1
        if v.role == values.ADDITIONAL:
            c["penalties_additional", a.value_type] += 1
        if a.value_type == "FINE":
            continue
        if v.duration is not None:
            c["penalties_with_duration", a.value_type] += 1
        old = a.term_months
        if a.value_type == "IMPRISONMENT":
            new = v.duration.months if v.duration else None
            change = "same" if new == old else ("not_read" if new is None else "changed")
            c["imprisonment_term", change] += 1
            if change == "changed" and new == old // 12:
                c["imprisonment_term_change", "months_read_as_years"] += 1
            elif change == "changed":
                dropped = old < new < old + 12
                c["imprisonment_term_change", "months_dropped" if dropped else "other"] += 1
        c["conditional", f"{a.conditional}->{v.conditional}"] += 1
        changed = a.conditional != v.conditional or (
            a.value_type == "IMPRISONMENT" and v.duration is not None and v.duration.months != old)
        shown = f"{a.value_type}; {v.duration.show() if v.duration else 'term not stated'}; " \
                f"{'conditional' if v.conditional else 'not conditional'}; {v.role}"
        candidate("penalty", a.char_start, a.char_end, "changed" if changed else "other", shown,
                  shown)
    for name, _, _ in values.missed_additional(norm):
        c["additional_mentions_not_in_graph", name] += 1

    for _, start, end in evidence.get("HAS_LOCATION", ()):
        if not 0 <= start < end <= len(text):
            c["locations", "NO_OFFSETS"] += 1
            continue
        role = location.location_role(text, start, end)
        c["locations", role] += 1
        candidate("location", start, end, role, "", role)

    for target, start, end in evidence.get("MENTIONS_PROVISION", ()):
        act, article, _, point = split_provision(target)
        c["provisions", "all"] += 1
        if not 0 <= start < end <= len(text):
            c["provisions", "no_offsets"] += 1
            continue
        verdict = provision.check_act(text, start, end, act)
        c["provision_act_check", verdict] += 1
        ok = provision.plausible(act, article)
        if not ok:
            c["provision_implausible_article", act] += 1
            if provision.repair_article(act, article):
                c["provision_article_repaired", act] += 1
        if verdict == provision.CONFLICT:
            named = provision.named_act(text, start, end)
            c["provision_act_conflict", f"{act}->{named}"] += 1
        found = provision.points(text, start, end)
        if len(found) > 1:
            c["provisions", "several_points"] += 1
        if found and not point:
            c["provisions", "point_missing_in_graph"] += 1
        if provision.subpoint(text, start, end):
            c["provisions", "with_subpoint"] += 1
        flagged = verdict == provision.CONFLICT or not ok
        candidate("provision", start, end, "flagged" if flagged else "other",
                  target.replace("|", " | "), verdict if ok else "IMPLAUSIBLE")
    return c, rows


def _batch(args: tuple) -> tuple[Counter, list[dict]]:
    total: Counter = Counter()
    rows: list[dict] = []
    for item in args:
        c, r = refine_document(*item)
        total.update(c)
        rows.extend(r)
    return total, sample.reduce(rows)


def _batches(corpus: Path, evidence: dict, draw: bool, size: int = 100):
    batch = []
    for doc in iter_documents(corpus):
        batch.append((doc.doc_id, doc.text, doc.court, evidence.get(doc.doc_id, {}), draw))
        if len(batch) == size:
            yield tuple(batch)
            batch = []
    if batch:
        yield tuple(batch)


def run(corpus: Path, evidence: dict, draw: bool, workers: int) -> tuple[Counter, list[dict]]:
    total: Counter = Counter()
    rows: list[dict] = []
    pending: list = []

    def collect(future) -> None:
        nonlocal rows
        c, r = future.result()
        total.update(c)
        rows = sample.reduce(rows + r)

    with ProcessPoolExecutor(workers) as pool:
        for batch in _batches(corpus, evidence, draw):
            pending.append(pool.submit(_batch, batch))
            if len(pending) > 3 * workers:  # keeps few documents in memory
                collect(pending.pop(0))
        for future in pending:
            collect(future)
    return total, rows


def as_tables(total: Counter) -> dict:
    out: dict[str, dict] = {}
    for (table, key), n in sorted(total.items(), key=lambda x: (x[0][0], -x[1])):
        out.setdefault(table, {})[key] = n
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--sample", type=Path, help="private folder for the check sample")
    parser.add_argument("--workers", type=int,
                        default=min(MAX_WORKERS, max(1, (os.cpu_count() or 2) // 2)))
    args = parser.parse_args(argv)
    if args.sample:
        sample.check_folder(args.sample)
    evidence = load_evidence(args.evidence)
    total, rows = run(args.corpus, evidence, bool(args.sample), args.workers)
    write_json(args.out, {
        "created_at": utc_now(),
        "code_version": __version__,
        "code_revision": code_revision(),
        "note": "counts of rule outputs, not accuracy; the rules are not validated yet",
        "tables": as_tables(total),
        "command": "python -m crimkg_assertions.experiments.refine_corpus --corpus <corpus> "
        f"--evidence <evidence> --out {args.out.as_posix()}",
    })
    print(f"written: {args.out}")
    if args.sample:
        print(f"check sample: {sample.write(rows, args.sample)} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
