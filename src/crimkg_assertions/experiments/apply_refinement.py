"""Apply the refinement rules accepted after the manual check, as a layer beside the graph.

Three rules are applied:

* the term of imprisonment is replaced by the term read from the text; a term that the rule
  cannot read keeps the value of the graph;
* a provision is excluded when the text names another act or the code has no such article;
* a location is excluded when it is a part of the name of a court or an agency.

The conditional flag, the stage of the proceedings, the other roles of locations and the
additional penalties are not applied. Nothing is written to the graph or deleted: the layer
is a local table with identifiers, offsets, old and new values and no text. The report holds
counts before and after; accuracy on the checked sample is in the file of the manual check.

Usage:
    python -m crimkg_assertions.experiments.apply_refinement --corpus <corpus.jsonl> \
        --evidence <evidence.jsonl> --layer build/refinement_layer_v1.csv \
        --out results/<date>_refinement_applied_v1.json
"""

from __future__ import annotations

import argparse
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from crimkg_assertions import __version__, structure
from crimkg_assertions.assertions import extract_assertions
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.experiments.refine_corpus import MAX_WORKERS, load_evidence, split_provision
from crimkg_assertions.io_utils import (
    code_revision,
    console_utf8,
    safe_div,
    utc_now,
    write_csv,
    write_json,
)
from crimkg_assertions.methods.context_rules import ContextRules
from crimkg_assertions.refine import location, provision, values
from crimkg_assertions.textutil import normalise
from crimkg_assertions.typology import MAIN

FIELDS = ["doc_id", "kind", "start", "end", "old", "new", "action", "reason"]
TERM, PROVISION, LOCATION = "IMPRISONMENT_TERM", "PROVISION", "LOCATION"


def apply_to_document(doc_id: str, text: str, court: str, evidence: dict) -> list[dict]:
    """One row per value that a rule covers; `action` is KEEP, REPLACE or EXCLUDE."""
    rows: list[dict] = []

    def add(kind, start, end, old, new, action, reason="", main=False) -> None:
        rows.append({"doc_id": doc_id, "kind": kind, "start": start, "end": end, "old": old,
                     "new": new, "action": action, "reason": reason, "main": main})

    assertions = extract_assertions(doc_id, text)
    if any(a.value_type == "IMPRISONMENT" for a in assertions):
        norm = normalise(text)
        statuses = ContextRules().predict(text, structure.analyze(text, court), assertions)
        for a, p in zip(assertions, statuses, strict=True):
            if a.value_type != "IMPRISONMENT":
                continue
            duration = values.refine(text, a.value_type, a.char_start, a.char_end, norm).duration
            old = a.term_months
            read = duration.months if duration else None  # None also for a term without months
            new = old if read is None else read
            reason = "not_read" if read is None else ""
            add(TERM, a.char_start, a.char_end, old, new, "KEEP" if new == old else "REPLACE",
                reason, p.status == MAIN)
    for target, start, end in evidence.get("MENTIONS_PROVISION", ()):
        act, article, _, _ = split_provision(target)
        reason = ""
        if not provision.plausible(act, article):
            reason = "no_such_article"
        elif 0 <= start < end <= len(text) and (
                provision.check_act(text, start, end, act) == provision.CONFLICT):
            reason = "another_act_named"
        add(PROVISION, start, end, target, "" if reason else target,
            "EXCLUDE" if reason else "KEEP", reason)
    for _, start, end in evidence.get("HAS_LOCATION", ()):
        inside = 0 <= start < end <= len(text)
        out = inside and location.location_role(text, start, end) == "INSTITUTION"
        add(LOCATION, start, end, "", "", "EXCLUDE" if out else "KEEP",
            "institution_name" if out else "")
    return rows


def _batch(items: tuple) -> list[dict]:
    return [r for item in items for r in apply_to_document(*item)]


def _batches(corpus: Path, evidence: dict, size: int = 100):
    batch = []
    for d in iter_documents(corpus):
        batch.append((d.doc_id, d.text, d.court, evidence.get(d.doc_id, {})))
        if len(batch) == size:
            yield tuple(batch)
            batch = []
    if batch:
        yield tuple(batch)


def run(corpus: Path, evidence: dict, workers: int) -> list[dict]:
    rows: list[dict] = []
    pending: list = []
    with ProcessPoolExecutor(workers) as pool:
        for batch in _batches(corpus, evidence):
            pending.append(pool.submit(_batch, batch))
            if len(pending) > 3 * workers:  # keeps few documents in memory
                rows.extend(pending.pop(0).result())
        for future in pending:
            rows.extend(future.result())
    return rows


def _terms(months: list) -> dict:
    known = np.array([m for m in months if m is not None], dtype=float)
    if not len(known):
        return {"values": 0}
    return {"values": len(known), "mean_months": float(known.mean()),
            "median_months": float(np.median(known)),
            "longer_than_30_years": int((known > 360).sum())}


def summary(rows: list[dict]) -> dict:
    terms = [r for r in rows if r["kind"] == TERM]
    main = [r for r in terms if r["main"]]
    out: dict = {"imprisonment_terms": {
        "assertions": len(terms), "replaced": sum(r["action"] == "REPLACE" for r in terms),
        "not_read_kept_from_graph": sum(r["reason"] == "not_read" for r in terms),
        "before": _terms([r["old"] for r in terms]), "after": _terms([r["new"] for r in terms]),
        "imposed_by_the_issuing_court": {
            "assertions": len(main), "replaced": sum(r["action"] == "REPLACE" for r in main),
            "before": _terms([r["old"] for r in main]),
            "after": _terms([r["new"] for r in main])}}}
    for kind, name in ((PROVISION, "provisions"), (LOCATION, "locations")):
        part = [r for r in rows if r["kind"] == kind]
        kept = [r for r in part if r["action"] == "KEEP"]
        out[name] = {
            "before": len(part), "after": len(kept),
            "excluded_share": safe_div(len(part) - len(kept), len(part)),
            "excluded_by_reason": dict(Counter(r["reason"] for r in part if r["reason"])),
            "documents_before": len({r["doc_id"] for r in part}),
            "documents_after": len({r["doc_id"] for r in kept})}
    out["provisions"]["distinct_before"] = len({r["old"] for r in rows if r["kind"] == PROVISION})
    out["provisions"]["distinct_after"] = len(
        {r["old"] for r in rows if r["kind"] == PROVISION and r["action"] == "KEEP"})
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("corpus", "evidence", "layer", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--workers", type=int,
                        default=min(MAX_WORKERS, max(1, (os.cpu_count() or 2) // 2)))
    args = parser.parse_args(argv)
    rows = run(args.corpus, load_evidence(args.evidence), args.workers)
    write_csv(args.layer, FIELDS, [{k: r[k] for k in FIELDS} for r in rows
                                   if r["action"] != "KEEP"])
    write_json(args.out, {
        "created_at": utc_now(), "code_version": __version__, "code_revision": code_revision(),
        "note": "values after the accepted rules; the graph is not changed; not accuracy",
        "applied": ["imprisonment_term", "provision_check", "institution_names"],
        "not_applied": ["conditional_flag", "stage", "other_location_roles",
                        "additional_penalties"],
        **summary(rows)})
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
