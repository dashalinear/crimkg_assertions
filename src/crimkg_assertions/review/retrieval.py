"""Relevance judgments for the pooled results of the retrieval runs, and their evaluation.

The pool holds the ten best documents of every system for each test query. The page shows the
pairs in the shuffled order of the pool and does not name the system that found a document.
Queries are approved on a separate page; a rejected query is left out of the evaluation.
Metrics have a cut-off of 10: nDCG with gain 2^g - 1, MRR, precision and recall within the
pool. Differences from the baseline are given with a paired bootstrap over queries.

Usage:
    python -m crimkg_assertions.review.retrieval prepare --pool <qrels_template.csv> \
        --queries <queries_test.csv> [<queries_dev.csv>] --corpus <corpus.jsonl> \
        --folder annotation/private/retrieval_v1
    python -m crimkg_assertions.review.retrieval evaluate --folder annotation/private/retrieval_v1 \
        --runs <folder with *_test50.csv> --out results/<date>_retrieval_v1.json
"""

from __future__ import annotations

import argparse
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from crimkg_assertions.io_utils import (
    console_utf8,
    read_csv,
    safe_div,
    utc_now,
    write_csv,
    write_json,
)
from crimkg_assertions.review.page import private_folder, read_answers, text_page, write_page
from crimkg_assertions.review.texts import load_documents

K = 10
BASELINE = "bm25"
METRICS = ("ndcg", "mrr", "precision", "recall_pooled")
QUERY_ANSWERS = "query_answers.csv"
PAIR_ANSWERS = "pair_answers.csv"
QUERY_FIELDS = [
    {"name": "approved", "caption": "Запрос понятен, и критерий ему соответствует?",
     "options": [["YES", "утвердить"], ["NO", "исключить"]]},
    {"name": "note", "caption": "Почему исключить (необязательно)", "optional": True,
     "when": {"approved": ["NO"]}},
]
PAIR_FIELDS = [
    {"name": "grade", "caption": "Насколько документ отвечает запросу?",
     "options": [["2", "2 — полностью"], ["1", "1 — частично"], ["0", "0 — не отвечает"]]},
]


def prepare(pool: list[dict], queries: list[dict], documents: dict[str, dict],
            folder: Path) -> tuple[int, int]:
    private_folder(folder)
    (folder / "docs").mkdir()
    write_page(folder / "queries.html", "Запросы",
               [{"id": q["query_id"], "question": q["query_text"],
                 "lines": ["Критерий: " + q["relevance_criteria"]]} for q in queries],
               QUERY_FIELDS, QUERY_ANSWERS)
    names = {d: f"D{i:04d}" for i, d in enumerate(sorted(documents), 1)}
    for doc_id, name in names.items():
        (folder / "docs" / f"{name}.html").write_text(
            text_page(name, documents[doc_id]["text"]), encoding="utf-8")
    page, key = [], []
    for i, r in enumerate(pool, 1):
        d = documents[r["doc_id"]]
        page.append({
            "id": f"Q{i:04d}", "question": r["query_text"],
            "lines": ["Критерий: " + r["relevance_criteria"],
                      f"Суд: {d['court']} | регион: {d['region']} | статьи по карточке суда: "
                      + "; ".join(d["case_types"])],
            "before": r["snippet"], "link": f"docs/{names[r['doc_id']]}.html"})
        key.append({"id": f"Q{i:04d}", "query_id": r["query_id"], "doc_id": r["doc_id"]})
    write_csv(folder / "key.csv", ["id", "query_id", "doc_id"], key)
    write_csv(folder / "queries.csv", ["id", "query_type"],
              [{"id": q["query_id"], "query_type": q["query_type"]} for q in queries])
    write_page(folder / "pairs.html", "Пары запрос — документ", page, PAIR_FIELDS, PAIR_ANSWERS)
    return len(queries), len(page)


def query_metrics(ranked: list[str], grades: dict[str, int]) -> dict[str, float]:
    """Metrics of one query that has at least one relevant document in the pool."""
    def dcg(values: list[int]) -> float:
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values))

    top = [grades.get(d, 0) for d in ranked[:K]]
    relevant = sum(g > 0 for g in grades.values())
    first = next((i for i, g in enumerate(top) if g > 0), None)
    return {"ndcg": dcg(top) / dcg(sorted(grades.values(), reverse=True)[:K]),
            "mrr": 0.0 if first is None else 1 / (first + 1),
            "precision": sum(g > 0 for g in top) / K,
            "recall_pooled": sum(g > 0 for g in top) / relevant}


def evaluate(runs: dict[str, dict[str, list[str]]], judged: dict[str, dict[str, int]],
             pool_sizes: dict[str, int], types: dict[str, str], resamples: int = 2000,
             seed: int = 20261231) -> dict:
    """Only queries whose pool is judged completely are used."""
    complete = sorted(q for q, n in pool_sizes.items() if len(judged.get(q, {})) == n)
    used = [q for q in complete if any(judged[q].values())]
    out: dict = {"queries_in_evaluation": len(pool_sizes), "queries_judged": len(complete),
                 "queries_without_relevant_documents": len(complete) - len(used),
                 "queries_used": len(used), "systems": {}, "difference_from_baseline": {}}
    if not used:
        return out
    table = {}
    for system, ranked in sorted(runs.items()):
        values = [query_metrics(ranked.get(q, []), judged[q]) for q in used]
        table[system] = np.array([[v[m] for m in METRICS] for v in values])
        shown = sum(len(ranked.get(q, [])[:K]) for q in used)
        known = sum(d in judged[q] for q in used for d in ranked.get(q, [])[:K])
        by_type = {
            t: dict(zip(METRICS, table[system][[types[q] == t for q in used]].mean(axis=0),
                        strict=True))
            for t in sorted({types[q] for q in used})}
        out["systems"][system] = {
            **dict(zip(METRICS, table[system].mean(axis=0), strict=True)),
            "judged_share": safe_div(known, shown), "by_query_type": by_type}
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(used), size=(resamples, len(used)))
    for system, values in table.items():
        if system == BASELINE or BASELINE not in table:
            continue
        diff = values - table[BASELINE]
        low, high = np.quantile(diff[draws].mean(axis=1), [0.025, 0.975], axis=0)
        out["difference_from_baseline"][system] = {
            m: {"estimate": diff[:, j].mean(), "ci_95": [low[j], high[j]]}
            for j, m in enumerate(METRICS)}
    return out


def _plain(value):
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return float(value) if isinstance(value, np.floating) else value


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--pool", required=True, type=Path)
    p.add_argument("--queries", required=True, type=Path, nargs="+")
    p.add_argument("--corpus", required=True, type=Path)
    p.add_argument("--folder", required=True, type=Path)
    e = sub.add_parser("evaluate")
    e.add_argument("--folder", required=True, type=Path)
    e.add_argument("--runs", required=True, type=Path)
    e.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        pool = read_csv(args.pool)
        queries = [q for path in args.queries for q in read_csv(path)]
        documents = load_documents(args.corpus, {r["doc_id"] for r in pool})
        counts = prepare(pool, queries, documents, args.folder)
        print(f"queries: {counts[0]}; pairs: {counts[1]}")
        return 0
    key, queries = read_csv(args.folder / "key.csv"), read_csv(args.folder / "queries.csv")
    approved = {q for q, a in read_answers(args.folder / QUERY_ANSWERS, queries,
                                           QUERY_FIELDS).items() if a["approved"] == "YES"}
    grades = read_answers(args.folder / PAIR_ANSWERS, key, PAIR_FIELDS)
    judged: dict[str, dict[str, int]] = defaultdict(dict)
    sizes: dict[str, int] = defaultdict(int)
    for r in key:
        if r["query_id"] not in approved:
            continue
        sizes[r["query_id"]] += 1
        if grades.get(r["id"], {}).get("grade"):
            judged[r["query_id"]][r["doc_id"]] = int(grades[r["id"]]["grade"])
    runs = {}
    for path in sorted(args.runs.glob("*_test50.csv")):
        ranked: dict[str, list[str]] = defaultdict(list)
        for r in sorted(read_csv(path), key=lambda r: int(r["rank"])):
            ranked[r["query_id"]].append(r["doc_id"])
        runs[path.stem.removesuffix("_test50")] = ranked
    result = evaluate(runs, judged, sizes, {q["id"]: q["query_type"] for q in queries})
    note = "runs use the graph before the resolution of statuses; recall is relative to the pool"
    write_json(args.out, {"created_at": utc_now(), "cutoff": K, "note": note, **_plain(result)})
    print(f"queries used: {result['queries_used']}; written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
