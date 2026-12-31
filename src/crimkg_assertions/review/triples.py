"""Manual check of the stratified sample of 1,000 graph triples and errors by pipeline stage.

The sample was drawn from the whole graph with a fixed quota per relation, so the precision
over the graph is the sum of the relation precisions weighted by the relation sizes. Intervals
are Wilson intervals per relation and a stratified normal interval for the weighted value.

Usage:
    python -m crimkg_assertions.review.triples prepare --sample <triple_sample.csv> \
        --corpus <corpus.jsonl> --folder annotation/private/triples_v1
    python -m crimkg_assertions.review.triples evaluate --folder annotation/private/triples_v1 \
        --out results/<date>_triple_precision_v1.json
"""

from __future__ import annotations

import argparse
import math
from collections import Counter
from pathlib import Path

from crimkg_assertions.io_utils import (
    console_utf8,
    read_csv,
    safe_div,
    shuffle_key,
    utc_now,
    write_csv,
    write_json,
)
from crimkg_assertions.review.page import private_folder, read_answers, text_page, write_page
from crimkg_assertions.review.texts import load_documents

ANSWERS = "triple_answers.csv"
STAGES = [
    ["ENTITY_DETECTION", "неверная сущность"],
    ["ROLE_ASSIGNMENT", "человек верный, роль неверная"],
    ["ACT_RESOLUTION", "неверный нормативный акт"],
    ["NORMALIZATION", "ошибка формы или значения"],
    ["CONTEXT_RESOLUTION", "верно прочитано, но это не решение этого суда"],
    ["RELATION_EXTRACTION", "ложная связь"],
    ["GRAPH_ASSERTION", "извлечено верно, в граф записано неверно"],
    ["OTHER", "другое"],
]
FIELDS = [
    {"name": "valid", "caption": "Тройка верна?",
     "options": [["YES", "да"], ["NO", "нет"], ["UNCLEAR", "неясно"]]},
    {"name": "stage", "caption": "На каком этапе ошибка?", "options": STAGES,
     "when": {"valid": ["NO"]}},
    {"name": "note", "caption": "Комментарий (необязательно, без имён)", "optional": True,
     "when": {"valid": ["NO", "UNCLEAR"]}},
]
QUESTIONS = {
    "HAS_PARTICIPATION": "Этот человек участвует в деле в указанной роли?",
    "MENTIONS_PROVISION": "Норма (кодекс | статья | часть | пункт) указана верно?",
    "HAS_LOCATION": "Это конкретное географическое место, связанное с делом?",
    "HAS_OUTCOME": "Это итоговое решение этого суда?",
    "HAS_SENTENCE": "Это наказание назначено этим судом, вид и срок верны?",
    "HEARS": "Дело рассмотрел этот суд?",
    "HAS_TYPE": "Дело действительно по этой статье?",
}
Z = 1.959963984540054


def prepare(sample: list[dict], documents: dict[str, dict], folder: Path) -> int:
    private_folder(folder)
    (folder / "docs").mkdir()
    # relations are mixed, so that a partial check is still a random subset
    rows = sorted(sample, key=lambda r: shuffle_key(r["priority"]))
    page, key = [], []
    for i, r in enumerate(rows, 1):
        rid = f"T{i:04d}"
        text = documents[r["case_id"]]["text"]
        exact = r["evidence_status"] == "MATCH_CODEPOINTS"
        start, end = (int(r["char_start"]), int(r["char_end"])) if exact else (None, None)
        if exact:
            before, after = text[max(0, start - 400) : start], text[end : end + 400]
            span = text[start:end]
        elif r["evidence"]:
            before, span, after = "", r["evidence"], ""
        else:
            before, span, after = text[:1500], "", ""
        (folder / "docs" / f"{rid}.html").write_text(
            text_page(rid, text, start, end), encoding="utf-8")
        page.append({"id": rid, "question": QUESTIONS[r["relation"]],
                     "lines": [f"{r['subject_label']}  —  {r['relation']}  —  {r['object_label']}"],
                     "before": before, "span": span, "after": after,
                     "link": f"docs/{rid}.html"})
        key.append({"id": rid, "sample_id": r["sample_id"], "relation": r["relation"],
                    "frame_size": r["frame_size"], "extractor": r["extractor"]})
    write_csv(folder / "key.csv", list(key[0]), key)
    write_page(folder / "check.html", "Тройки графа", page, FIELDS, ANSWERS)
    return len(page)


def wilson(k: int, n: int) -> list[float] | None:
    if n == 0:
        return None
    p, d = k / n, 1 + Z * Z / n
    centre = (p + Z * Z / (2 * n)) / d
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return [max(0.0, centre - half), min(1.0, centre + half)]


def evaluate(key: list[dict], answers: dict[str, dict]) -> dict:
    """Precision by relation and over the graph, and errors by stage."""
    relations: dict[str, dict] = {}
    for name in sorted({r["relation"] for r in key}):
        rows = [r for r in key if r["relation"] == name]
        given = [answers.get(r["id"], {}) for r in rows]
        valid = sum(a.get("valid") == "YES" for a in given)
        wrong = [a for a in given if a.get("valid") == "NO"]
        n = valid + len(wrong)
        relations[name] = {
            "sampled": len(rows), "checked": n,
            "unclear": sum(a.get("valid") == "UNCLEAR" for a in given),
            "valid": valid, "precision": safe_div(valid, n), "wilson_95": wilson(valid, n),
            "frame_size": int(rows[0]["frame_size"]),
            "errors_by_stage": dict(Counter(a.get("stage") or "NOT_GIVEN" for a in wrong)),
        }
    out = {"relations": relations, "checked": sum(r["checked"] for r in relations.values()),
           "sampled": len(key)}
    if all(r["checked"] for r in relations.values()):
        total = sum(r["frame_size"] for r in relations.values())
        p = sum(r["frame_size"] * r["precision"] for r in relations.values()) / total
        variance = sum(
            (r["frame_size"] / total) ** 2 * r["precision"] * (1 - r["precision"]) / r["checked"]
            for r in relations.values())
        half = Z * math.sqrt(variance)
        out["graph_precision_weighted"] = {
            "estimate": p, "ci_95": [max(0.0, p - half), min(1.0, p + half)]}
        out["macro_precision"] = sum(r["precision"] for r in relations.values()) / len(relations)
        stages: Counter = Counter()
        for r in relations.values():
            for stage, count in r["errors_by_stage"].items():
                stages[stage] += r["frame_size"] * count / r["checked"]
        errors = sum(stages.values())
        out["errors_by_stage_weighted_share"] = {
            s: safe_div(c, errors) for s, c in stages.most_common()}
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--sample", required=True, type=Path)
    p.add_argument("--corpus", required=True, type=Path)
    p.add_argument("--folder", required=True, type=Path)
    e = sub.add_parser("evaluate")
    e.add_argument("--folder", required=True, type=Path)
    e.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        sample = read_csv(args.sample)
        documents = load_documents(args.corpus, {r["case_id"]: r["text_sha256"] for r in sample})
        print(f"triples on the page: {prepare(sample, documents, args.folder)}")
        return 0
    key = read_csv(args.folder / "key.csv")
    result = evaluate(key, read_answers(args.folder / ANSWERS, key, FIELDS))
    note = "unclear and unchecked triples are left out of the precision"
    write_json(args.out, {"created_at": utc_now(), "note": note, **result})
    print(f"checked: {result['checked']} of {result['sampled']}; written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
