"""Local page that shows one record at a time and exports the answers as CSV.

The page embeds court text and is written only into a folder inside `private`. It works
offline, keeps the answers in the browser storage and sends nothing anywhere.
"""

# ruff: noqa: E501  (the embedded page keeps its own line layout)

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path

from crimkg_assertions.io_utils import read_csv


def private_folder(folder: Path) -> Path:
    """Create a new folder inside `private`; an existing check is never overwritten."""
    if "private" not in {p.lower() for p in folder.resolve().parts}:
        raise SystemExit("the folder must be inside a folder named 'private'")
    if folder.exists() and any(folder.iterdir()):
        raise SystemExit("the folder is not empty; refusing to overwrite a check")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def text_page(title: str, text: str, start: int | None = None, end: int | None = None) -> str:
    """Full text of a decision with an optional highlighted span."""
    if start is None or end is None or not 0 <= start < end <= len(text):
        body = html.escape(text)
    else:
        body = (f"{html.escape(text[:start])}<mark id='span'>{html.escape(text[start:end])}</mark>"
                f"{html.escape(text[end:])}")
    return ("<!doctype html><html lang='ru'><head><meta charset='utf-8'>"
            f"<title>{html.escape(title)}</title><style>body{{max-width:60em;margin:2em auto;"
            "font:16px/1.6 Georgia,serif;padding:0 1em}mark{background:#ffd54f}</style></head>"
            f"<body><p>{body}</p></body></html>")


def write_page(path: Path, title: str, rows: list[dict], fields: list[dict], export: str) -> None:
    """Rows: id, question, lines, before, span, after, link. Fields: name, caption, options
    ([value, label] pairs; none for free text) and `when` ({field: [values]}), which hides a
    field until another field has one of the values."""
    ids = "|".join(r["id"] for r in rows)
    payload = json.dumps(
        {"title": title, "rows": rows, "fields": fields, "file": export,
         "key": "review-" + hashlib.sha256(f"{title}|{ids}".encode()).hexdigest()[:16]},
        ensure_ascii=False).replace("</", "<\\/")
    path.write_text(TEMPLATE.replace("/*DATA*/null", payload), encoding="utf-8")


def read_answers(path: Path, key: list[dict], fields: list[dict]) -> dict[str, dict]:
    """Exported answers by id; unknown ids, duplicates and invalid values are errors."""
    known = {r["id"] for r in key}
    out: dict[str, dict] = {}
    for row in read_csv(path):
        rid = row["id"]
        if rid not in known or rid in out:
            raise SystemExit(f"unknown or repeated id: {rid}")
        out[rid] = {f["name"]: (row.get(f["name"]) or "").strip() for f in fields}
        for f in fields:
            value = out[rid][f["name"]]
            if value and f.get("options") and value not in {o[0] for o in f["options"]}:
                raise SystemExit(f"invalid value of {f['name']} in {rid}")
    return out


TEMPLATE = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Проверка</title>
<style>body{max-width:62em;margin:1em auto;font:16px/1.55 sans-serif;padding:0 1em}mark{background:#ffd54f}
#text{white-space:pre-wrap;border:1px solid #ccc;padding:1em;margin:.8em 0;max-height:45vh;overflow:auto}
button{margin:.2em;padding:.45em .8em;font:inherit;cursor:pointer}button.on{background:#1a73e8;color:#fff}
#bar{color:#555}.line{margin:.2em 0}.field{margin:.6em 0}textarea{width:100%;font:inherit}</style></head><body>
<div id="bar"></div><h2 id="q"></h2><div id="lines"></div><div id="text"></div><a id="link" target="_blank">Полный текст акта</a>
<div id="fields"></div><p><button id="prev">Назад</button><button id="next">Дальше</button>
<button id="gap">К первой незаконченной</button><button id="save">Скачать ответы</button>
<label>Загрузить ответы: <input type="file" id="load" accept=".csv"></label></p><script>
const D=/*DATA*/null;let A={};try{A=JSON.parse(localStorage.getItem(D.key)||"{}")}catch(e){}let i=0;
const el=x=>document.getElementById(x);
const vis=(f,a)=>!f.when||Object.entries(f.when).every(([k,v])=>v.includes(a[k]));
const done=r=>{const a=A[r.id]||{};return D.fields.every(f=>f.optional||!vis(f,a)||a[f.name])};
const keep=()=>localStorage.setItem(D.key,JSON.stringify(A));
function bar(){el("bar").textContent=D.title+" | "+(i+1)+" из "+D.rows.length+" | готово: "+D.rows.filter(done).length}
function show(){const r=D.rows[i],a=A[r.id]=A[r.id]||{};bar();el("q").textContent=r.question;
const l=el("lines");l.textContent="";for(const s of r.lines||[]){const d=document.createElement("div");d.className="line";d.textContent=s;l.append(d)}
const t=el("text");t.textContent="";t.append(r.before||"");const m=document.createElement("mark");m.textContent=r.span||"";t.append(m,r.after||"");m.scrollIntoView({block:"nearest"});
el("link").style.display=r.link?"":"none";if(r.link)el("link").href=r.link;
const F=el("fields");F.textContent="";for(const f of D.fields){if(!vis(f,a))continue;const d=document.createElement("div");d.className="field";
const c=document.createElement("div");c.textContent=f.caption;d.append(c);
if(f.options)for(const[v,n]of f.options){const b=document.createElement("button");b.textContent=n;if(a[f.name]===v)b.className="on";
b.onclick=()=>{a[f.name]=v;for(const g of D.fields)if(!vis(g,a))delete a[g.name];keep();if(done(r)&&D.fields.every(g=>!g.optional||!vis(g,a))&&i<D.rows.length-1)i++;show()};d.append(b)}
else{const x=document.createElement("textarea");x.rows=2;x.value=a[f.name]||"";x.oninput=()=>{a[f.name]=x.value.trim();keep();bar()};d.append(x)}F.append(d)}}
const esc=s=>'"'+String(s||"").replace(/"/g,'""').replace(/[\\r\\n]+/g," ")+'"';
el("prev").onclick=()=>{if(i>0)i--;show()};el("next").onclick=()=>{if(i<D.rows.length-1)i++;show()};
el("gap").onclick=()=>{const j=D.rows.findIndex(r=>!done(r));if(j>=0)i=j;show()};
el("save").onclick=()=>{const n=D.fields.map(f=>f.name);const c="\\ufeff"+["id",...n].join(",")+"\\r\\n"+D.rows.map(r=>[r.id,...n.map(k=>esc((A[r.id]||{})[k]))].join(",")).join("\\r\\n")+"\\r\\n";
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([c],{type:"text/csv"}));a.download=D.file;a.click()};
function parse(s){const R=[];let r=[],x="",q=false;for(let k=0;k<s.length;k++){const c=s[k];if(q){if(c==='"'){if(s[k+1]==='"'){x+='"';k++}else q=false}else x+=c}
else if(c==='"')q=true;else if(c===","){r.push(x);x=""}else if(c==="\\n"){r.push(x.replace(/\\r$/,""));R.push(r);r=[];x=""}else x+=c}return R}
el("load").onchange=async e=>{const R=parse((await e.target.files[0].text()).replace(/^\\ufeff/,"")),h=R[0],ids=new Set(D.rows.map(r=>r.id));
if(h[0]!=="id"||!confirm("Заменить ответы на этой странице ответами из файла?"))return;for(const r of R.slice(1))if(ids.has(r[0])){const o={};h.slice(1).forEach((k,j)=>{if(r[j+1])o[k]=r[j+1].trim()});A[r[0]]=o}keep();show()};
show();</script></body></html>"""
