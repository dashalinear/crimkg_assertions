"""Private sample for the manual check of the refinement rules, and its evaluation.

The sample has four tasks. For stages and locations the page asks for the class and does not
show the answer of the rule. For penalties and provisions it shows a value and asks whether it
is correct. Records are drawn by hash priority with a fixed quota per stratum. The page holds
court text, therefore the folder must be private; the exported answers hold no text.

Usage, after the answers are exported to <folder>/check_labels.csv:
    python -m crimkg_assertions.refine.sample <folder> --out results/<date>_refinement_check_v1.json
"""

# ruff: noqa: E501  (the embedded page keeps its own line layout)

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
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
from crimkg_assertions.refine import location, stage

SEED = "refinement-v1"
#: Records per stratum; a stratum with fewer records is taken whole.
QUOTAS = {"stage": 7, "location": 12, "penalty": 40, "provision": 40}
LABELS = "check_labels.csv"
OPTIONS = {
    "stage": (*stage.STAGES, "UNCLEAR"),
    "location": (*location.ROLES, "NOT_A_LOCATION", "UNCLEAR"),
    "penalty": ("YES", "NO", "UNCLEAR"),
    "provision": ("YES", "NO", "UNCLEAR"),
}


def candidate(doc_id: str, text: str, task: str, start: int, end: int, stratum: str,
              shown: str, rule: str) -> dict:
    """One record with its context; a stage record shows the beginning and the end."""
    priority = hashlib.sha256(f"{SEED}|{task}|{doc_id}|{start}|{end}|{shown}".encode()).hexdigest()
    if task == "stage":
        before, span, after = text[:1500], " [...] ", text[-700:] if len(text) > 1500 else ""
    else:
        before, span, after = text[max(0, start - 300) : start], text[start:end], text[end : end + 300]
    return {"priority": priority, "task": task, "stratum": stratum, "doc_id": doc_id,
            "start": start, "end": end, "shown": shown, "rule": rule,
            "before": before, "span": span, "after": after}


def reduce(rows: list[dict]) -> list[dict]:
    """Keep the records with the smallest priorities in every stratum."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r["task"], r["stratum"]].append(r)
    return [r for (task, _), g in sorted(groups.items())
            for r in sorted(g, key=lambda x: x["priority"])[: QUOTAS[task]]]


def check_folder(folder: Path) -> None:
    if "private" not in {p.lower() for p in folder.resolve().parts}:
        raise SystemExit("the sample folder must be inside a folder named 'private'")
    if (folder / "key.csv").exists():
        raise SystemExit("the sample already exists; refusing to overwrite it")


def write(rows: list[dict], folder: Path) -> int:
    check_folder(folder)
    folder.mkdir(parents=True, exist_ok=True)
    order = {t: i for i, t in enumerate(OPTIONS)}
    # the order inside a task does not show the stratum
    rows = sorted(rows, key=lambda r: (order[r["task"]], shuffle_key(r["priority"])))
    for i, r in enumerate(rows, 1):
        r["check_id"] = f"R{i:03d}"
    write_csv(folder / "key.csv", ["check_id", "task", "stratum", "doc_id", "start", "end",
                                   "shown", "rule"],
              [{k: r[k] for k in ("check_id", "task", "stratum", "doc_id", "start", "end",
                                  "shown", "rule")} for r in rows])
    data = [{k: r[k] for k in ("check_id", "task", "shown", "before", "span", "after")}
            for r in rows]
    payload = json.dumps({"rows": data, "options": OPTIONS, "file": LABELS},
                         ensure_ascii=False).replace("</", "<\\/")
    (folder / "check.html").write_text(TEMPLATE.replace("/*DATA*/null", payload), encoding="utf-8")
    return len(rows)


def evaluate(key: list[dict], labels: dict[str, str]) -> dict:
    """Agreement of the rules with the checked answers, by task and stratum."""
    out: dict[str, dict] = {}
    for task in OPTIONS:
        rows = [(r, labels.get(r["check_id"], "")) for r in key if r["task"] == task]
        done = [(r, x) for r, x in rows if x and x != "UNCLEAR"]
        strata: dict[str, Counter] = defaultdict(Counter)
        for r, x in done:
            if task in ("stage", "location"):
                right = x == r["rule"]
            elif task == "provision" and r["stratum"] == "flagged":
                right = x == "NO"  # a flagged reference should be wrong in the graph
            else:
                right = x == "YES"
            strata[r["stratum"]]["right" if right else "wrong"] += 1
        out[task] = {
            "sampled": len(rows), "checked": len(done),
            "unclear": sum(x == "UNCLEAR" for _, x in rows),
            "strata": {s: {"n": sum(c.values()), "right": c["right"],
                           "share": safe_div(c["right"], sum(c.values()))}
                       for s, c in sorted(strata.items())},
        }
        if task == "penalty":
            kinds: dict[str, Counter] = defaultdict(Counter)
            for r, x in done:
                shown = [v.strip() for v in r["shown"].split(";")]
                flag = "conditional" if "conditional" in shown else "not_conditional"
                kinds[f"{shown[0]}:{flag}:{r['stratum']}"]["right" if x == "YES" else "wrong"] += 1
            out[task]["types"] = {k: {"n": sum(c.values()), "right": c["right"]}
                                  for k, c in sorted(kinds.items())}
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    labels = {r["check_id"]: (r["answer"] or "").strip() for r in read_csv(args.folder / LABELS)}
    key = read_csv(args.folder / "key.csv")
    bad = [i for i, x in labels.items()
           if x and x not in OPTIONS[next(r["task"] for r in key if r["check_id"] == i)]]
    if bad:
        raise SystemExit(f"invalid answers: {', '.join(bad)}")
    write_json(args.out, {"created_at": utc_now(), "tasks": evaluate(key, labels),
                          "note": "shares within strata of the sample, not corpus estimates"})
    print(f"written: {args.out}")
    return 0


TEMPLATE = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Проверка уточнений</title>
<style>body{max-width:60em;margin:1.5em auto;font:16px/1.55 sans-serif;padding:0 1em}
mark{background:#ffd54f}#text{white-space:pre-wrap;border:1px solid #ccc;padding:1em;margin:1em 0}
button{margin:.2em;padding:.5em .8em;font:inherit;cursor:pointer}button.on{background:#1a73e8;color:#fff}
#shown{font-weight:bold}#bar{color:#555}</style></head><body>
<div id="bar"></div><h2 id="q"></h2><div id="shown"></div><div id="text"></div><div id="opts"></div>
<p><button id="prev">Назад</button><button id="next">Дальше</button>
<button id="gap">К первой без ответа</button><button id="save">Скачать ответы</button></p>
<script>
const D=/*DATA*/null;
const Q={stage:"На какой стадии вынесен этот акт?",location:"Какую роль играет выделенное место?",
penalty:"Вид, срок, условность и роль наказания указаны верно?",
provision:"Норма (кодекс | статья | часть | пункт) указана верно?"};
const N={TRIAL:"суд первой инстанции, приговор",PRETRIAL_CONTROL:"досудебный контроль (арест, обыск, ст. 125)",
EXECUTION:"исполнение приговора",APPEAL:"апелляция",CASSATION:"кассация",SUPERVISION:"надзор",
REVIEW_UNSPECIFIED:"пересмотр, вид не ясен",FIRST_INSTANCE_OTHER:"первая инстанция, другое",UNDETERMINED:"не определить",
INSTITUTION:"часть названия суда или органа",COURT_SEAT:"место вынесения акта",BIRTHPLACE:"место рождения",
RESIDENCE:"место жительства",EVENT_PLACE:"место события",UNKNOWN_CONTEXT:"другая роль",
NOT_A_LOCATION:"это не место",YES:"да",NO:"нет",UNCLEAR:"неясно"};
const K="refinement-check-"+D.rows.length;let A=JSON.parse(localStorage.getItem(K)||"{}"),i=0;
const el=x=>document.getElementById(x);
function show(){const r=D.rows[i];el("bar").textContent=r.check_id+" | "+(i+1)+" из "+D.rows.length+" | с ответом: "+Object.keys(A).length;
el("q").textContent=Q[r.task];el("shown").textContent=r.shown;const t=el("text");t.textContent="";
t.append(r.before);const m=document.createElement("mark");m.textContent=r.span;t.append(m,r.after);
const o=el("opts");o.textContent="";for(const v of D.options[r.task]){const b=document.createElement("button");
b.textContent=N[v]||v;if(A[r.check_id]===v)b.className="on";b.onclick=()=>{A[r.check_id]=v;localStorage.setItem(K,JSON.stringify(A));if(i<D.rows.length-1)i++;show()};o.append(b)}}
el("prev").onclick=()=>{if(i>0)i--;show()};el("next").onclick=()=>{if(i<D.rows.length-1)i++;show()};
el("gap").onclick=()=>{const j=D.rows.findIndex(r=>!A[r.check_id]);if(j>=0)i=j;show()};
el("save").onclick=()=>{const c="\\ufeffcheck_id,answer\\r\\n"+D.rows.map(r=>r.check_id+","+(A[r.check_id]||"")).join("\\r\\n")+"\\r\\n";
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([c],{type:"text/csv"}));a.download=D.file;a.click()};
show();</script></body></html>"""


if __name__ == "__main__":
    raise SystemExit(main())
