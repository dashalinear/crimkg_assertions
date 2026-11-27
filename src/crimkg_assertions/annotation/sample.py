"""Draw a stratified sample of assertions and prepare files for manual annotation.

The output directory receives files with court text and must stay local. To make an
accidental commit unlikely, the directory path has to contain a folder named `private`
(ignored by git in this repository).

Files written to the output directory:

    annotation.csv   one row per assertion for the annotator: extracted value, evidence span
                     with context, a link to the full text, and empty annotation columns.
                     Rows are shuffled; strata and heuristics are not shown, so that the
                     annotation is blind to them.
    key.csv          sample_id -> assertion identifiers, stratum, design weight and the
                     heuristic structure of the decision. Not for the annotator.
    texts/*.html     full text of each sampled decision with the evidence span highlighted.
    manifest.json    configuration, seed and frame sizes per stratum. Counts only, no text.

Usage:
    python -m crimkg_assertions.annotation.sample --corpus <corpus.jsonl> \
        --config configs/pilot_v1.json --out-dir annotation/private/pilot_v1
"""

from __future__ import annotations

import argparse
import hashlib
import html
from pathlib import Path

from crimkg_assertions import structure
from crimkg_assertions.annotation.splits import pool_of, scenario_flag
from crimkg_assertions.assertions import PENALTY, describe_value, extract_assertions, negation_cue
from crimkg_assertions.corpus import iter_documents
from crimkg_assertions.io_utils import (
    console_utf8,
    read_csv,
    read_json,
    sha256_file,
    utc_now,
    write_csv,
    write_json,
)
from crimkg_assertions.offsets import context_window
from crimkg_assertions.sampling import stratified_sample
from crimkg_assertions.typology import ANNOTATION_FIELDS, FREE_TEXT_FIELDS, TYPOLOGY_VERSION

SHOWN_FIELDS = [
    "sample_id",
    "kind",
    "extracted_value",
    "context_before",
    "evidence",
    "context_after",
    "full_text_file",
]
ANNOTATION_COLUMNS = SHOWN_FIELDS + list(ANNOTATION_FIELDS) + list(FREE_TEXT_FIELDS)
KEY_COLUMNS = [
    "sample_id",
    "assertion_id",
    "doc_id",
    "kind",
    "value_type",
    "term_months",
    "fine_rub",
    "conditional",
    "char_start",
    "char_end",
    "stratum",
    "priority",
    "inclusion_probability",
    "design_weight",
    "pool",
    "scen",
    "group",
    "negation_cue",
    "h_decision_type",
    "h_instance",
    "h_part",
    "h_review_outcome",
    "region",
    "region_role",
    "court",
    "case_types",
    "scenario",
    "case_group",
]


def stratum_of(record: dict, fields: list[str] | None = None) -> str:
    """Stratum of a record.

    By default penalties are stratified by group of decisions and by the presence of the
    cue «без» before the span, outcomes by group of decisions. A configuration may name
    other record fields in `stratum_fields`; their values are joined with "|".
    """
    if fields:
        return "|".join(str(record[f]) for f in fields)
    if record["kind"] == PENALTY:
        cue = "negcue" if record["negation_cue"] else "plain"
        return f"{record['kind']}|{record['group']}|{cue}"
    return f"{record['kind']}|{record['group']}"


def scenario_of(article_parts: tuple[tuple[str, str], ...], articles: list[str]) -> str:
    """Scenario cell of a document: the first listed article and part it is charged with."""
    present = {f"{a}-{p}" for a, p in article_parts}
    for cell in articles:
        if cell in present:
            return cell
    return "none"


def excel_safe(value: str) -> str:
    """Keep Excel from reading a text cell that starts with =, +, - or @ as a formula."""
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def build_frame(corpus: Path, config: dict) -> tuple[list[dict], int]:
    """First pass: assertion records without text."""
    records: list[dict] = []
    n_docs = 0
    split = config.get("split")
    heldout = set((split or {}).get("heldout_regions", config.get("heldout_regions", ())))
    articles = list(config.get("scenario_articles", ()))
    scenario = config.get("scenario")
    for doc in iter_documents(corpus):
        n_docs += 1
        s = structure.analyze(doc.text, doc.court)
        group = structure.stratum_group(s)
        pool = pool_of(doc.region, doc.group, split)
        scen = scenario_flag(doc.article_parts, doc.region, scenario)
        for assertion in extract_assertions(doc.doc_id, doc.text):
            record = assertion.as_record()
            cue = assertion.kind == PENALTY and negation_cue(doc.text, assertion.char_start)
            record.update(
                pool=pool,
                scen=scen,
                cue="negcue" if cue else "plain",
                group=group,
                negation_cue=cue,
                h_decision_type=s.decision_type,
                h_instance=s.instance,
                h_part=s.part_of(assertion.char_start) or "UNKNOWN",
                h_review_outcome=s.review_outcome,
                region=doc.region,
                region_role="heldout" if doc.region in heldout else "main",
                court=doc.court,
                case_types="; ".join(doc.case_types),
                scenario=scenario_of(doc.article_parts, articles),
                case_group=doc.group,
            )
            records.append(record)
    return records, n_docs


def render_html(sample_id: str, value: str, text: str, start: int, end: int) -> str:
    return (
        "<!doctype html><html lang='ru'><head><meta charset='utf-8'>"
        f"<title>{html.escape(sample_id)}</title>"
        "<style>body{max-width:60em;margin:2em auto;font:16px/1.6 Georgia,serif;padding:0 1em}"
        "mark{background:#ffd54f;padding:0 .15em}header{font:14px sans-serif;color:#555;"
        "border-bottom:1px solid #ccc;margin-bottom:1em;padding-bottom:.5em}</style></head>"
        f"<body><header>{html.escape(sample_id)} | {html.escape(value)} | "
        "<a href='#span'>to the evidence span</a></header><p>"
        f"{html.escape(text[:start])}<mark id='span'>{html.escape(text[start:end])}</mark>"
        f"{html.escape(text[end:])}</p></body></html>"
    )


def run(corpus: Path, config: dict, out_dir: Path, exclude: set[str]) -> dict:
    seed = int(config["seed"])
    quotas = dict(config["quotas"])
    records, n_docs = build_frame(corpus, config)
    fields = config.get("stratum_fields")
    selected, summary = stratified_sample(
        records,
        key=lambda r: r["assertion_id"],
        stratum=lambda r: stratum_of(r, fields),
        quotas=quotas,
        seed=seed,
        exclude=exclude,
        document=lambda r: r["doc_id"],
        max_per_document=config.get("max_per_document"),
    )

    def order(r: dict) -> str:
        return hashlib.sha256(f"{seed}|order|{r['assertion_id']}".encode()).hexdigest()

    selected.sort(key=order)
    width = max(3, len(str(len(selected))))
    prefix = config.get("sample_id_prefix", "S")
    for i, r in enumerate(selected, 1):
        r["sample_id"] = f"{prefix}{i:0{width}d}"

    by_doc: dict[str, list[dict]] = {}
    for r in selected:
        by_doc.setdefault(r["doc_id"], []).append(r)
    texts_dir = out_dir / "texts"
    texts_dir.mkdir(parents=True, exist_ok=True)
    rows: dict[str, dict] = {}
    for doc in iter_documents(corpus, doc_ids=set(by_doc)):
        for r in by_doc.get(doc.doc_id, ()):
            text = doc.text
            ctx = context_window(
                text,
                r["char_start"],
                r["char_end"],
                left=int(config["context_before"]),
                right=int(config["context_after"]),
            )
            value = describe_value(r)
            name = f"{r['sample_id']}.html"
            (texts_dir / name).write_text(
                render_html(r["sample_id"], value, text, r["char_start"], r["char_end"]),
                encoding="utf-8",
            )
            rows[r["sample_id"]] = {
                "sample_id": r["sample_id"],
                "kind": r["kind"],
                "extracted_value": value,
                "context_before": excel_safe(ctx.left),
                "evidence": excel_safe(ctx.span),
                "context_after": excel_safe(ctx.right),
                "full_text_file": f"texts/{name}",
            }
    missing = [r["sample_id"] for r in selected if r["sample_id"] not in rows]
    if missing:
        raise RuntimeError(f"documents not found on the second pass for {len(missing)} samples")

    write_csv(out_dir / "annotation.csv", ANNOTATION_COLUMNS,
              (rows[r["sample_id"]] for r in selected))
    write_csv(out_dir / "key.csv", KEY_COLUMNS, selected)
    manifest = {
        "created_at": utc_now(),
        "typology_version": TYPOLOGY_VERSION,
        "config": config,
        "corpus_sha256": sha256_file(corpus),
        "documents_in_corpus": n_docs,
        "assertions_in_frame": len(records),
        "excluded_keys_given": len(exclude),
        "selected": len(selected),
        "documents_selected": len(by_doc),
        "strata": {
            name: {
                "frame_size": s.frame_size,
                "quota": s.quota,
                "selected": s.selected,
                "deficit": s.deficit,
                "excluded": s.excluded,
                "inclusion_probability": s.inclusion_probability,
            }
            for name, s in summary.items()
        },
        "annotation_columns": {k: list(v) for k, v in ANNOTATION_FIELDS.items()},
    }
    write_json(out_dir / "manifest.json", manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--exclude-key-csv", type=Path, action="append", default=[],
                        help="key.csv of an earlier sample whose assertions must not be drawn")
    parser.add_argument("--manifest-copy", type=Path,
                        help="also write the manifest (counts only) to this path")
    args = parser.parse_args(argv)
    if "private" not in {p.lower() for p in args.out_dir.resolve().parts}:
        parser.error("--out-dir must be inside a folder named 'private' (court text stays local)")
    if (args.out_dir / "annotation.csv").exists():
        parser.error("annotation.csv already exists in --out-dir; refusing to overwrite it")
    exclude: set[str] = set()
    for path in args.exclude_key_csv:
        exclude.update(row["assertion_id"] for row in read_csv(path))
    manifest = run(args.corpus, read_json(args.config), args.out_dir, exclude)
    if args.manifest_copy:
        write_json(args.manifest_copy, manifest)
    print(f"selected {manifest['selected']} assertions "
          f"from {manifest['documents_selected']} documents")
    for name, s in manifest["strata"].items():
        print(f"  {name}: {s['selected']}/{s['quota']} of {s['frame_size']}")
    print(f"written to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
