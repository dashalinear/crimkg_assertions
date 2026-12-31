"""Exhaustive annotation of entities in 100 decisions and extraction metrics.

Recall needs every entity of a decision, therefore the page shows the text of a decision only
and gives no hint of what the pipeline has found. People, provisions and places are marked once
per decision; every mention of a penalty or an outcome is marked, whoever decided it, because
the status of a mention is measured on another gold standard.

An entity is correct when its type and its value or span agree. A relation of the graph links
the case with an entity, so it is correct when the label agrees as well: the role of a person,
the kind of a penalty or an outcome. Court and case type are copied from the court metadata
and are not evaluated here.

Usage:
    python -m crimkg_assertions.review.entities prepare --selection <gold100_selection.csv> \
        --corpus <corpus.jsonl> --folder annotation/private/gold100_v1
    python -m crimkg_assertions.review.entities evaluate --folder annotation/private/gold100_v1 \
        --corpus <corpus.jsonl> --predictions <predictions_gold100.jsonl> \
        --out results/<date>_extraction_v1.json
"""

# ruff: noqa: E501  (the embedded page keeps its own line layout)

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from crimkg_assertions.io_utils import (
    console_utf8,
    read_csv,
    read_json,
    safe_div,
    utc_now,
    write_csv,
    write_json,
)
from crimkg_assertions.offsets import utf16_to_py
from crimkg_assertions.review.page import private_folder
from crimkg_assertions.review.texts import load_documents

ANSWERS = "gold100_answers.json"
LABELS = {
    "Participation": [["DEFENDANT", "подсудимый / осуждённый"], ["DEFENDER", "защитник"],
                      ["PROSECUTOR", "прокурор / обвинитель"], ["JUDGE", "судья"],
                      ["SECRETARY", "секретарь / помощник"], ["VICTIM", "потерпевший"],
                      ["WITNESS", "свидетель"], ["OTHER", "другая роль"]],
    "LegalProvision": [["УК РФ", "УК РФ"], ["УПК РФ", "УПК РФ"], ["OTHER", "другой акт"]],
    "Location": [["LOCATION", "место"]],
    "CaseOutcome": [["CONVICTION", "признан виновным"], ["ACQUITTAL", "оправдан"],
                    ["TERMINATION", "дело прекращено"],
                    ["RETURN_TO_PROSECUTOR", "возвращено прокурору"], ["OTHER", "другой исход"]],
    "Sentence": [["IMPRISONMENT", "лишение свободы"], ["RESTRICTION_OF_FREEDOM", "ограничение свободы"],
                 ["FINE", "штраф"], ["COMPULSORY_LABOR", "обязательные работы"],
                 ["CORRECTIONAL_LABOR", "исправительные работы"], ["OTHER", "другое наказание"]],
}


def prepare(selection: list[dict], documents: dict[str, dict], folder: Path) -> int:
    private_folder(folder)
    rows, key = [], []
    order = sorted((r["document_id"] for r in selection),
                   key=lambda d: hashlib.sha256(f"gold100|{d}".encode()).hexdigest())
    for i, doc_id in enumerate(order, 1):
        d = documents[doc_id]
        rows.append({"id": f"G{i:03d}", "head": f"{d['court']} | {d['region']}", "text": d["text"]})
        key.append({"id": f"G{i:03d}", "doc_id": doc_id})
    write_csv(folder / "key.csv", ["id", "doc_id"], key)
    payload = json.dumps({"rows": rows, "labels": LABELS, "file": ANSWERS},
                         ensure_ascii=False).replace("</", "<\\/")
    (folder / "annotate.html").write_text(TEMPLATE.replace("/*DATA*/null", payload),
                                          encoding="utf-8")
    return len(rows)


def _part(value: str | None) -> str:
    return re.sub(r"[\s«»\"'().]+$|^[\s«»\"'().]+", "", (value or "").lower())


def _main_word(value: str) -> str:
    """The longest word of a name: a surname, a place or a placeholder with its number."""
    words = re.findall(r"[а-яa-z0-9]+", value.lower().replace("ё", "е"))
    word = max(words, key=len, default="")
    return word if len(word) > 2 else "".join(words)


def same_name(a: str, b: str) -> bool:
    """Equal up to a case ending; words with digits (placeholders) and short words exactly."""
    if a == b:
        return bool(a)
    shorter = min(len(a), len(b))
    if shorter < 4 or abs(len(a) - len(b)) > 3 or re.search(r"\d", a + b):
        return False
    common = next((i for i in range(shorter) if a[i] != b[i]), shorter)
    return common >= max(3, shorter - 2)


def value_of(kind: str, text: str, label: str) -> tuple:
    if kind == "LegalProvision":
        act, article, part, point = ([*text.split("|"), "", "", ""])[:4]
        return act if act in ("УК РФ", "УПК РФ") else "OTHER", _part(article), _part(part), _part(point)
    if kind in ("Participation", "Location"):
        return (_main_word(text),)
    return (label,)


def gold_items(record: dict, text: str) -> list[dict]:
    out = []
    for m in record["marks"]:
        start, end = utf16_to_py(text, m["start"]), utf16_to_py(text, m["end"])
        shown = (f"{m['label']}|{m.get('article', '')}|{m.get('part', '')}|{m.get('point', '')}"
                 if m["type"] == "LegalProvision" else text[start:end])
        out.append({"type": m["type"], "label": m["label"], "start": start, "end": end,
                    "value": value_of(m["type"], shown, m["label"])})
    return out


def predicted_items(record: dict) -> list[dict]:
    out = []
    for e in record["entities"]:
        kind = e["entity_type"]
        if kind not in LABELS:
            continue
        shown = e["label"] if kind == "LegalProvision" else (
            str(e["evidence_text"] if kind == "Participation" else e["label"]))
        value = value_of(kind, shown, e["label"])
        out.append({"type": kind, "label": value[0] if kind == "LegalProvision" else (
                        "LOCATION" if kind == "Location" else e["label"]),
                    "start": e["char_start"], "end": e["char_end"], "value": value})
    return out


def _overlap(a: dict, b: dict) -> bool:
    return a["start"] < b["end"] and b["start"] < a["end"]


def match(gold: list[dict], predicted: list[dict], relation: bool) -> list[tuple[dict, dict]]:
    """One-to-one pairs of the same type; pairs with an equal label are taken first."""
    def score(g: dict, p: dict) -> int:
        if g["type"] != p["type"]:
            return 0
        if g["type"] in ("Participation", "Location"):
            same = same_name(g["value"][0], p["value"][0])
        else:
            same = g["value"] == p["value"]
        if g["type"] == "LegalProvision":
            return 1 if same else 0
        near = _overlap(g, p)
        # every mention of a penalty or an outcome counts, so the span has to agree
        ok = near if g["type"] in ("Sentence", "CaseOutcome") else near or same
        if not ok or (relation and g["label"] != p["label"]):
            return 0
        return 1 + 2 * (g["label"] == p["label"]) + near
    pairs = sorted(((score(g, p), -i, -j) for i, g in enumerate(gold)
                    for j, p in enumerate(predicted) if score(g, p)), reverse=True)
    used_g, used_p, out = set(), set(), []
    for _, i, j in pairs:
        if i not in used_g and j not in used_p:
            used_g.add(i)
            used_p.add(j)
            out.append((gold[-i], predicted[-j]))
    return out


def _scores(tp: float, pred: float, gold: float) -> tuple[float | None, float | None, float | None]:
    return safe_div(tp, pred), safe_div(tp, gold), safe_div(2 * tp, pred + gold)


def evaluate(documents: list[tuple[list[dict], list[dict]]], resamples: int = 2000,
             seed: int = 20261231) -> dict:
    """Micro precision, recall and F1 with intervals from a bootstrap over decisions."""
    counts: dict[str, np.ndarray] = defaultdict(lambda: np.zeros((len(documents), 3)))
    roles: Counter = Counter()
    for i, (gold, predicted) in enumerate(documents):
        for level in ("entity", "relation"):
            pairs = match(gold, predicted, relation=level == "relation")
            for column, items in ((0, [g for g, _ in pairs]), (1, predicted), (2, gold)):
                for x in items:
                    for name in ("ALL", x["type"]):
                        counts[f"{level}:{name}"][i, column] += 1
                    if level == "relation" and x["type"] != "Location":
                        counts[f"label:{x['type']}:{x['label']}"][i, column] += 1
            if level == "entity":
                roles.update(f"{g['label']}->{p['label']}" for g, p in pairs
                             if g["type"] == "Participation" and g["label"] != p["label"])
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(documents), size=(resamples, len(documents)))
    out: dict = {"documents": len(documents), "entity": {}, "relation": {}, "label": {},
                 "role_confusions_gold_to_predicted": dict(roles.most_common())}
    for name, table in sorted(counts.items()):
        level, rest = name.split(":", 1)
        samples = [_scores(*row) for row in table[draws].sum(axis=1)]
        row = {"tp": int(table[:, 0].sum()), "predicted": int(table[:, 1].sum()),
               "gold": int(table[:, 2].sum())}
        for j, metric in enumerate(("precision", "recall", "f1")):
            values = [s[j] for s in samples if s[j] is not None]
            row[metric] = _scores(*table.sum(axis=0))[j]
            row[f"{metric}_ci_95"] = [float(x) for x in np.quantile(values, [0.025, 0.975])] if values else None
        out[level][rest] = row
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "evaluate"):
        p = sub.add_parser(name)
        p.add_argument("--corpus", required=True, type=Path)
        p.add_argument("--folder", required=True, type=Path)
        if name == "prepare":
            p.add_argument("--selection", required=True, type=Path)
        else:
            p.add_argument("--predictions", required=True, type=Path)
            p.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        selection = read_csv(args.selection)
        documents = load_documents(args.corpus, {r["document_id"] for r in selection})
        print(f"decisions on the page: {prepare(selection, documents, args.folder)}")
        return 0
    key = {r["id"]: r["doc_id"] for r in read_csv(args.folder / "key.csv")}
    answers = read_json(args.folder / ANSWERS)
    done = {key[i]: a for i, a in answers.items() if a.get("state") == "DONE"}
    excluded = sum(a.get("state") == "EXCLUDED" for a in answers.values())
    if not done:
        raise SystemExit("no decision is marked as finished")
    with open(args.predictions, encoding="utf-8-sig") as f:
        predictions = {r["document_id"]: r for r in map(json.loads, f)}
    documents = load_documents(args.corpus, {d: predictions[d]["text_sha256"] for d in done})
    result = evaluate([(gold_items(a, documents[d]["text"]), predicted_items(predictions[d]))
                       for d, a in sorted(done.items())])
    write_json(args.out, {"created_at": utc_now(), "selected": len(key), "excluded": excluded,
                          "note": "only decisions marked as finished are used", **result})
    print(f"decisions used: {len(done)} of {len(key)}; written: {args.out}")
    return 0


TEMPLATE = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Gold100</title>
<style>body{margin:0;font:16px/1.5 sans-serif;display:grid;grid-template-columns:1fr 27em;height:100vh}
#text{white-space:pre-wrap;overflow:auto;padding:1em 2em;font:17px/1.65 Georgia,serif}#side{overflow:auto;border-left:1px solid #ccc;padding:1em}
button{margin:.12em;padding:.3em .55em;font:inherit;font-size:14px;cursor:pointer}button.on{background:#1a73e8;color:#fff}
mark{border-radius:3px}.Participation{background:#bbdefb}.LegalProvision{background:#ffe082}.Location{background:#c8e6c9}.CaseOutcome{background:#e1bee7}.Sentence{background:#ffccbc}
h4{margin:.7em 0 .1em}.item{border-bottom:1px solid #eee;font-size:14px;padding:.2em 0}input[type=text]{width:3.6em;font:inherit}#msg{color:#b00020;min-height:1.4em}#bar{color:#555}</style></head><body>
<div id="text"></div><div id="side"><div id="bar"></div><div id="head"></div>
<p><button id="prev">Назад</button><button id="next">Дальше</button><button id="gap">К незаконченному</button></p>
<div>Выделите фрагмент в тексте и нажмите тип. Люди, нормы и места: один раз на акт. Наказания и исходы: каждое упоминание.</div>
<div id="msg"></div><div id="types"></div><h4>Отмечено</h4><div id="items"></div>
<h4>Акт</h4><button id="done">Размечен полностью</button><button id="excl">Исключить из набора</button>
<p><button id="save">Скачать разметку</button><br><label>Загрузить разметку: <input type="file" id="load" accept=".json"></label></p></div>
<script>
const D=/*DATA*/null,K="gold100-"+D.rows.length;let A={};try{A=JSON.parse(localStorage.getItem(K)||"{}")}catch(e){}let i=0,sel=null;
const el=x=>document.getElementById(x),T=el("text"),rec=()=>A[D.rows[i].id]=A[D.rows[i].id]||{state:"",marks:[]};
const keep=()=>{try{localStorage.setItem(K,JSON.stringify(A))}catch(e){el("msg").textContent="Память браузера полна: скачайте разметку"}};
function off(node,o){const r=document.createRange();r.selectNodeContents(T);r.setEnd(node,o);return r.toString().length}
document.addEventListener("selectionchange",()=>{const s=getSelection();if(!s.rangeCount||s.isCollapsed)return;const r=s.getRangeAt(0);
if(!T.contains(r.startContainer)||!T.contains(r.endContainer))return;let a=off(r.startContainer,r.startOffset),b=off(r.endContainer,r.endOffset);const t=D.rows[i].text;
while(a<b&&/\\s/.test(t[a]))a++;while(b>a&&/\\s/.test(t[b-1]))b--;if(a<b){sel=[a,b];el("msg").textContent=""}});
function paint(){const t=D.rows[i].text,m=[...rec().marks].sort((x,y)=>x.start-y.start);T.textContent="";let p=0;
for(const x of m){if(x.start<p)continue;T.append(t.slice(p,x.start));const e=document.createElement("mark");e.className=x.type;e.textContent=t.slice(x.start,x.end);T.append(e);p=x.end}T.append(t.slice(p))}
function side(){const r=rec();el("bar").textContent=D.rows[i].id+" | "+(i+1)+" из "+D.rows.length+" | закончено: "+D.rows.filter(d=>(A[d.id]||{}).state).length;el("head").textContent=D.rows[i].head;
el("done").className=r.state==="DONE"?"on":"";el("excl").className=r.state==="EXCLUDED"?"on":"";const L=el("items");L.textContent="";
for(const x of r.marks){const d=document.createElement("div");d.className="item";const n=(D.labels[x.type].find(o=>o[0]===x.label)||[])[1];
const h=document.createElement("span");h.textContent=n+": "+D.rows[i].text.slice(x.start,x.end).slice(0,70)+" ";d.append(h);
if(x.type==="LegalProvision")for(const[k,c]of[["article","ст."],["part","ч."],["point","п."]]){const q=document.createElement("input");q.type="text";q.placeholder=c;q.title=c;q.value=x[k]||"";q.oninput=()=>{x[k]=q.value.trim();r.state="";keep()};d.append(q)}
const b=document.createElement("button");b.textContent="убрать";b.onclick=()=>{r.marks.splice(r.marks.indexOf(x),1);r.state="";keep();draw()};d.append(b);L.append(d)}}
function draw(){const y=T.scrollTop;paint();side();T.scrollTop=y}
const NAMES={Participation:"Люди",LegalProvision:"Нормы",Location:"Места",CaseOutcome:"Исход",Sentence:"Наказание"};
for(const[t,o]of Object.entries(D.labels)){const h=document.createElement("h4");h.textContent=NAMES[t];el("types").append(h);for(const[v,n]of o){const b=document.createElement("button");b.className=t;b.textContent=n;
b.onmousedown=e=>e.preventDefault();b.onclick=()=>{if(!sel){el("msg").textContent="Сначала выделите фрагмент";return}const r=rec();const[a,z]=sel;
if(r.marks.some(x=>x.type===t&&x.label===v&&x.start===a&&x.end===z)){el("msg").textContent="Уже отмечено";return}
const x={type:t,label:v,start:a,end:z};if(t==="LegalProvision"){const s=D.rows[i].text.slice(a,z),g=q=>(s.match(q)||[])[1]||"";x.article=g(/ст(?:\\.|ать\\S*)\\s*(\\d+(?:[.-]\\d+)*)/i);x.part=g(/ч(?:\\.|аст\\S*)\\s*(\\d+(?:\\.\\d+)?)/i);x.point=g(/п(?:\\.|ункт\\S*)\\s*[«"']?([а-я]|\\d+(?:\\.\\d+)?)(?![а-я])/i)}
r.marks.push(x);r.state="";sel=null;getSelection().removeAllRanges();keep();draw()};el("types").append(b)}}
const go=n=>{if(n>=0&&n<D.rows.length){i=n;sel=null;T.scrollTop=0;el("msg").textContent="";draw();T.scrollTop=0}};
el("prev").onclick=()=>go(i-1);el("next").onclick=()=>go(i+1);el("gap").onclick=()=>go(D.rows.findIndex(d=>!(A[d.id]||{}).state));
el("done").onclick=()=>{const r=rec(),bad=r.marks.filter(x=>x.type==="LegalProvision"&&!x.article).length;if(bad){el("msg").textContent="Не указана статья: "+bad;return}r.state=r.state==="DONE"?"":"DONE";keep();side()};
el("excl").onclick=()=>{const r=rec();r.state=r.state==="EXCLUDED"?"":"EXCLUDED";keep();side()};
el("save").onclick=()=>{const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(A)],{type:"application/json"}));a.download=D.file;a.click()};
el("load").onchange=async e=>{const B=JSON.parse(await e.target.files[0].text());if(!confirm("Заменить разметку на этой странице разметкой из файла?"))return;A=B;keep();draw()};
draw();</script></body></html>"""


if __name__ == "__main__":
    raise SystemExit(main())
