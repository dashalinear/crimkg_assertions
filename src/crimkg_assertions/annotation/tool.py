"""Local HTML page for annotating a sample folder in a browser.

The page shows one assertion at a time with its context, the evidence span highlighted and a
link to the full text, offers the allowed values of every label column, checks the rules of
the guidelines while the annotator works, saves the work in the browser storage and exports
the labels as a CSV file without any text (sample_id, label columns and comment).

The page embeds court text, so it is written into the private sample folder and is never
committed. It works offline and sends nothing anywhere.

Usage:
    python -m crimkg_assertions.annotation.tool annotation/private/pilot_v2
    # open annotation/private/pilot_v2/annotate.html, export -> annotation_labels.csv
    python -m crimkg_assertions.evaluation.gold annotation/private/pilot_v2 \
        --labels-file annotation_labels.csv
"""

# ruff: noqa: E501  (the embedded HTML and JavaScript template keeps its own line layout)

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from crimkg_assertions.io_utils import console_utf8, read_csv
from crimkg_assertions.typology import (
    ANNOTATION_FIELDS,
    DECISION_ORDER,
    RUSSIAN_NAMES,
    TYPOLOGY_VERSION,
    UNCLEAR,
)

OUTPUT = "annotate.html"
LABELS = "annotation_labels.csv"
#: Answers of a training sample (see `training.py`); real samples have no such file.
ANSWERS = "answers.json"
SHOWN = ("sample_id", "kind", "extracted_value", "context_before", "evidence",
         "context_after", "full_text_file")

#: Questions of the decision tree (section 3 of the guidelines), in the order of DECISION_ORDER.
QUESTIONS = {
    "EXTRACTION_ERROR": "Отрезок вообще не уголовное наказание и не исход дела?",
    "NEGATED": "Сказано, что это наказание не назначается или исход не наступает?",
    "STATUTORY_NORM": "Это часть нормы закона или разъяснения закона?",
    "OTHER_PERSON": "Речь о лице, которое не является подсудимым или осуждённым по этому акту?",
    "PARTY_POSITION": "Это просьба, предложение или довод участника процесса?",
    "PRIOR_CONVICTION": "Это прежняя судимость по другому делу?",
    "EXECUTED_SENTENCE": "Это приговор, исполнение которого решает этот акт?",
    "MODIFIED_OR_REVERSED": "Это пересматриваемое решение, в этой части изменённое или отменённое?",
    "UPHELD": "Это пересматриваемое решение, в этой части оставленное в силе?",
    "IMPOSED": "Иначе: решает этот суд.",
}

#: Russian captions of the auxiliary columns and of their values.
CAPTIONS = {
    "part": "Часть акта, где стоит отрезок",
    "value_correct": "Вид и размер извлечены верно?",
    "final_penalty": "Окончательное наказание (только IMPOSED-наказание)?",
    "decision_type": "Тип акта",
    "instance": "Инстанция",
    "review_outcome": "Итог пересмотра (для апелляции и кассации)",
}
VALUE_HINTS = {
    "INTRODUCTORY": "вводная: до «установил(а)»",
    "DESCRIPTIVE": "описательно-мотивировочная",
    "OPERATIVE": "резолютивная: после «приговорил / постановил / определил(а)»",
    "YES": "да", "NO": "нет", "NA": "не применимо",
    "VERDICT": "приговор", "ORDER": "постановление", "RULING": "определение",
    "OTHER": "другое",
    "FIRST": "первая", "APPELLATE": "апелляция", "CASSATION": "кассация",
    "SUPERVISORY": "надзор",
    "UPHELD": "оставлено без изменения", "MODIFIED": "изменено (или отменено в части)",
    "REVERSED": "отменено", UNCLEAR: "неясно",
}


def page(rows: list[dict], prefilled: dict[str, dict], signature: str,
         answers: dict[str, dict] | None = None) -> str:
    data = [{k: r.get(k, "") for k in SHOWN} for r in rows]
    config = {
        "signature": signature,
        "version": TYPOLOGY_VERSION,
        "order": [str(s) for s in DECISION_ORDER],
        "questions": QUESTIONS,
        "names": {str(k): v for k, v in RUSSIAN_NAMES.items()},
        "fields": {k: list(v) for k, v in ANNOTATION_FIELDS.items()},
        "captions": CAPTIONS,
        "hints": VALUE_HINTS,
        "labelsFile": LABELS,
    }
    payload = json.dumps({"rows": data, "prefilled": prefilled, "config": config,
                          "answers": answers or {}},
                         ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.replace("/*DATA*/null", payload)


def build(folder: Path, pool: str | None = None, limit: int | None = None) -> Path:
    """Write the page; `pool` and `limit` give a page with the first rows of one pool."""
    rows = read_csv(folder / "annotation.csv")
    if pool:
        pools = {k["sample_id"]: k["pool"] for k in read_csv(folder / "key.csv")}
        rows = [r for r in rows if pools[r["sample_id"]] == pool]
    rows = rows[:limit]
    columns = [*ANNOTATION_FIELDS, "comment"]
    prefilled = {}
    for source in (folder / "annotation.csv", folder / LABELS):
        if source.exists():
            for r in read_csv(source):
                values = {c: (r.get(c) or "").strip() for c in columns}
                if any(values.values()):
                    prefilled[r["sample_id"]] = values
    ids = "|".join(r["sample_id"] for r in rows)
    signature = hashlib.sha256(f"{folder.resolve().name}|{ids}".encode()).hexdigest()[:16]
    name = OUTPUT if not (pool or limit) else f"annotate_{pool or 'all'}_{len(rows)}.html"
    out = folder / name
    answers_file = folder / ANSWERS
    answers = (json.loads(answers_file.read_text(encoding="utf-8"))
               if answers_file.exists() else None)
    out.write_text(page(rows, prefilled, signature, answers), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="sample folder with annotation.csv")
    parser.add_argument("--pool", choices=("dev", "test", "heldout"))
    parser.add_argument("--limit", type=int, help="only the first N rows")
    args = parser.parse_args(argv)
    if "private" not in args.folder.resolve().parts:
        raise SystemExit("the page embeds court text: the folder must be under a private/ path")
    out = build(args.folder, args.pool, args.limit)
    print(f"written: {out} (open it in a browser; export saves {LABELS})")
    return 0


TEMPLATE = r"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Разметка статусов</title>
<style>
:root { --ink:#1f1f1e; --muted:#5f5e5a; --line:#d3d1c7; --bg:#fbfbfa; --accent:#2a78d6;
        --warn:#a2470b; --ok:#1d7a52; --mark:#ffe58a; }
body { font: 15px/1.5 system-ui, sans-serif; color: var(--ink); background: var(--bg);
       margin: 0; }
header { position: sticky; top: 0; background: #fff; border-bottom: 1px solid var(--line);
         padding: 8px 16px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
main { display: grid; grid-template-columns: minmax(0, 3fr) minmax(320px, 2fr); gap: 16px;
       padding: 16px; max-width: 1400px; margin: 0 auto; }
@media (max-width: 900px) { main { grid-template-columns: 1fr; } }
section { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; }
.context { white-space: pre-wrap; font-family: Georgia, serif; font-size: 16px; }
mark { background: var(--mark); padding: 0 2px; font-weight: 600; }
.meta { color: var(--muted); font-size: 13px; }
.status label { display: block; padding: 4px 6px; border-radius: 6px; cursor: pointer; }
.status label:hover { background: #f1efe8; }
.status input { margin-right: 6px; }
.q { color: var(--muted); font-size: 13px; margin-left: 24px; }
.key { display: inline-block; min-width: 18px; text-align: center; border: 1px solid var(--line);
       border-radius: 4px; font-size: 12px; margin-right: 4px; }
.field { margin: 8px 0; }
.field select, textarea { width: 100%; font: inherit; padding: 4px; }
.warn { color: var(--warn); font-size: 13px; }
.ok { color: var(--ok); font-size: 13px; }
button { font: inherit; padding: 4px 10px; border: 1px solid var(--line); border-radius: 6px;
         background: #fff; cursor: pointer; }
button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
progress { width: 160px; }
</style></head><body>
<header>
  <button id="prev">&larr; Назад</button>
  <strong id="pos"></strong>
  <button id="next">Вперёд &rarr;</button>
  <button id="nextEmpty">К следующей пустой</button>
  <progress id="progress" max="1" value="0"></progress><span id="done" class="meta"></span>
  <input id="jump" placeholder="P001" size="6"><button id="go">Перейти</button>
  <span style="flex:1"></span>
  <button class="primary" id="export">Сохранить файл меток</button>
  <label class="meta"><input type="file" id="import" accept=".csv" hidden>
    <button id="importBtn">Загрузить метки</button></label>
</header>
<main>
  <section>
    <div class="meta" id="info"></div>
    <p><strong>Извлечённое значение:</strong> <span id="value"></span></p>
    <div class="context" id="context"></div>
    <p><a id="full" target="_blank">Открыть полный текст акта (выделенный отрезок)</a></p>
  </section>
  <section>
    <div class="status" id="status"></div>
    <div id="aux"></div>
    <div class="field"><label>Комментарий (обязателен для UNCLEAR, удобен для всего
      необычного)<textarea id="comment" rows="3"></textarea></label></div>
    <div id="checks"></div>
    <div id="answer"></div>
    <p class="meta">Клавиши: 1–9, 0 — статус по порядку дерева решений, U — UNCLEAR;
      &rarr; / &larr; — следующая / предыдущая. Работа сохраняется в браузере автоматически;
      файл меток сохраняйте кнопкой вверху хотя бы раз в час.</p>
  </section>
</main>
<script>
const DATA = /*DATA*/null;
const C = DATA.config, ROWS = DATA.rows, STORE = "crimkg-annotation-" + C.signature;
const COLS = [...Object.keys(C.fields), "comment"];
let labels = {};
try { labels = JSON.parse(localStorage.getItem(STORE) || "{}"); } catch (e) { labels = {}; }
for (const [id, v] of Object.entries(DATA.prefilled)) if (!labels[id]) labels[id] = v;
let i = 0, first = {};
try { first = JSON.parse(localStorage.getItem(STORE + "-first") || "{}"); } catch (e) { first = {}; }
const $ = (id) => document.getElementById(id);
const esc = (s) => s.replace(/[&<>]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
function cur() { const id = ROWS[i].sample_id; return labels[id] || (labels[id] = {}); }
function save() { try { localStorage.setItem(STORE, JSON.stringify(labels)); } catch (e) {} }
function sameDocument(field) {
  const f = ROWS[i].full_text_file;
  for (const r of ROWS) if (r.full_text_file === f && r.sample_id !== ROWS[i].sample_id) {
    const v = (labels[r.sample_id] || {})[field]; if (v) return v; }
  return "";
}
function rules(row, lab) {
  const w = [], s = lab.status || "";
  if (!s) return w;
  for (const c of Object.keys(C.fields)) if (c !== "status" && !lab[c]) w.push("Не заполнено: " + C.captions[c]);
  const imposedPenalty = s === "IMPOSED" && row.kind === "PENALTY";
  if (imposedPenalty && !["YES","NO"].includes(lab.final_penalty)) w.push("У назначенного наказания укажите, окончательное ли оно (YES / NO).");
  if (!imposedPenalty && ["YES","NO"].includes(lab.final_penalty)) w.push("Окончательное наказание отмечается только у IMPOSED-наказания; здесь NA.");
  if (s === "EXTRACTION_ERROR" && lab.value_correct && lab.value_correct !== "NA") w.push("Для ошибки извлечения «верно ли извлечено» = NA.");
  if (s !== "EXTRACTION_ERROR" && lab.value_correct === "NA") w.push("NA в «верно ли извлечено» — только для ошибки извлечения.");
  if (lab.instance === "FIRST" && lab.review_outcome && lab.review_outcome !== "NA") w.push("Для первой инстанции итог пересмотра = NA.");
  if (["APPELLATE","CASSATION","SUPERVISORY"].includes(lab.instance) && lab.review_outcome === "NA") w.push("Для акта пересмотра укажите итог пересмотра.");
  if (["UPHELD","MODIFIED_OR_REVERSED"].includes(s) && lab.instance === "FIRST") w.push("Статус пересмотра в акте первой инстанции — проверьте инстанцию или статус.");
  if (s === "UNCLEAR" && !(lab.comment || "").trim()) w.push("Для UNCLEAR напишите причину в комментарии.");
  return w;
}
function render() {
  const row = ROWS[i], lab = cur();
  $("pos").textContent = row.sample_id + "  (" + (i + 1) + " из " + ROWS.length + ")";
  $("info").textContent = (row.kind === "PENALTY" ? "Наказание" : "Исход дела");
  $("value").textContent = row.extracted_value;
  $("context").innerHTML = esc(row.context_before) + "<mark>" + esc(row.evidence) + "</mark>" + esc(row.context_after);
  $("full").href = row.full_text_file + "#span";
  const st = $("status"); st.innerHTML = "<strong>Статус</strong> (первый ответ «да» сверху вниз)";
  C.order.forEach((s, k) => {
    const key = k < 9 ? String(k + 1) : "0";
    st.insertAdjacentHTML("beforeend", `<label><input type="radio" name="status" value="${s}" ${lab.status===s?"checked":""}>
      <span class="key">${key}</span><strong>${s}</strong> — ${C.names[s]}<div class="q">${C.questions[s]}</div></label>`);
  });
  st.insertAdjacentHTML("beforeend", `<label><input type="radio" name="status" value="UNCLEAR" ${lab.status==="UNCLEAR"?"checked":""}>
    <span class="key">U</span><strong>UNCLEAR</strong> — не могу решить (причину — в комментарий)</label>`);
  const aux = $("aux"); aux.innerHTML = "";
  for (const c of Object.keys(C.fields)) {
    if (c === "status") continue;
    if (!lab[c] && ["decision_type","instance","review_outcome"].includes(c)) {
      const v = sameDocument(c); if (v) lab[c] = v; }
    const opts = ["", ...C.fields[c]].map((v) => `<option value="${v}" ${lab[c]===v?"selected":""}>${v ? v + " — " + (C.hints[v] || "") : "—"}</option>`).join("");
    aux.insertAdjacentHTML("beforeend", `<div class="field"><label>${C.captions[c]}<select data-col="${c}">${opts}</select></label></div>`);
  }
  $("comment").value = lab.comment || "";
  document.querySelectorAll("input[name=status]").forEach((el) => el.onchange = () => { setStatus(el.value); });
  document.querySelectorAll("select[data-col]").forEach((el) => el.onchange = () => { cur()[el.dataset.col] = el.value; changed(); });
  checks(); renderAnswer(false);
}
function setStatus(s) {
  const lab = cur(), row = ROWS[i]; lab.status = s;
  if (s === "IMPOSED" && row.kind === "PENALTY") { if (lab.final_penalty === "NA") lab.final_penalty = ""; }
  else lab.final_penalty = "NA";
  if (s === "EXTRACTION_ERROR") lab.value_correct = "NA";
  else if (lab.value_correct === "NA") lab.value_correct = "";
  changed(true);
}
function changed(full) {
  const lab = cur();
  if (lab.instance === "FIRST" && !lab.review_outcome) lab.review_outcome = "NA";
  save(); if (full) render(); else checks();
}
function checks() {
  const w = rules(ROWS[i], cur());
  $("checks").innerHTML = cur().status ? (w.length ? w.map((x) => `<div class="warn">${esc(x)}</div>`).join("") : '<div class="ok">Строка заполнена по правилам.</div>') : "";
  const done = ROWS.filter((r) => (labels[r.sample_id] || {}).status).length;
  $("progress").value = done / ROWS.length; $("done").textContent = done + " / " + ROWS.length;
}
function renderAnswer(show) {
  const id = ROWS[i].sample_id, key = (DATA.answers || {})[id], box = $("answer"), lab = cur();
  if (!key) { box.innerHTML = ""; return; }
  if (!show) {
    box.innerHTML = '<p><button id="check" class="primary">Проверить ответ</button></p>';
    $("check").onclick = () => renderAnswer(true);
    return;
  }
  if (!lab.status) { box.insertAdjacentHTML("beforeend", '<div class="warn">Сначала выберите статус.</div>'); return; }
  if (!(id in first)) { first[id] = lab.status === key.status; try { localStorage.setItem(STORE + "-first", JSON.stringify(first)); } catch (e) {} }
  const wrong = Object.keys(C.fields).filter((c) => lab[c] !== key[c]);
  const name = (c) => c === "status" ? "Статус" : C.captions[c];
  const done = Object.keys(first).length, right = Object.values(first).filter(Boolean).length;
  box.innerHTML = (wrong.length
    ? wrong.map((c) => `<div class="warn">${name(c)}: у вас ${esc(lab[c] || "пусто")}, правильно ${key[c]}</div>`).join("")
    : '<div class="ok">Всё верно.</div>')
    + `<p>${esc(key.why)}</p><p class="meta">Статус с первого раза: ${right} из ${done}.</p>`;
}
function go(k) { i = Math.max(0, Math.min(ROWS.length - 1, k)); render(); window.scrollTo(0, 0); }
$("prev").onclick = () => go(i - 1);
$("next").onclick = () => go(i + 1);
$("nextEmpty").onclick = () => { for (let k = 1; k <= ROWS.length; k++) { const j = (i + k) % ROWS.length; if (!(labels[ROWS[j].sample_id] || {}).status) return go(j); } };
$("go").onclick = () => { const k = ROWS.findIndex((r) => r.sample_id.toLowerCase() === $("jump").value.trim().toLowerCase()); if (k >= 0) go(k); };
$("comment").oninput = () => { cur().comment = $("comment").value; changed(); };
document.addEventListener("keydown", (e) => {
  if (["TEXTAREA","INPUT","SELECT"].includes(document.activeElement.tagName)) return;
  if (e.key === "ArrowRight") go(i + 1);
  else if (e.key === "ArrowLeft") go(i - 1);
  else if (/^[0-9]$/.test(e.key)) { const k = e.key === "0" ? 9 : Number(e.key) - 1; if (C.order[k]) setStatus(C.order[k]); }
  else if (e.key.toLowerCase() === "u") setStatus("UNCLEAR");
});
function csvCell(v) { v = v == null ? "" : String(v); return /[",\n;]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
$("export").onclick = () => {
  const lines = [["sample_id", ...COLS].join(",")];
  for (const r of ROWS) { const lab = labels[r.sample_id] || {}; lines.push([r.sample_id, ...COLS.map((c) => lab[c] || "")].map(csvCell).join(",")); }
  const blob = new Blob(["﻿" + lines.join("\r\n") + "\r\n"], {type: "text/csv;charset=utf-8"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = C.labelsFile; a.click();
};
$("importBtn").onclick = () => $("import").click();
$("import").onchange = async (e) => {
  const text = (await e.target.files[0].text()).replace(/^﻿/, "");
  const rows = parseCsv(text), head = rows.shift(); let n = 0;
  for (const r of rows) { const o = {}; head.forEach((h, k) => o[h] = r[k] || ""); if (!o.sample_id) continue;
    labels[o.sample_id] = Object.fromEntries(COLS.map((c) => [c, (o[c] || "").trim()])); n++; }
  save(); render(); alert("Загружено строк: " + n);
};
function parseCsv(t) {
  const delim = (t.split("\n")[0].match(/;/g) || []).length > (t.split("\n")[0].match(/,/g) || []).length ? ";" : ",";
  const out = []; let row = [], f = "", q = false;
  for (let k = 0; k < t.length; k++) { const c = t[k];
    if (q) { if (c === '"' && t[k + 1] === '"') { f += '"'; k++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true; else if (c === delim) { row.push(f); f = ""; }
    else if (c === "\n") { row.push(f.replace(/\r$/, "")); out.push(row); row = []; f = ""; }
    else f += c; }
  if (f || row.length) { row.push(f); out.push(row); }
  return out;
}
render();
</script></body></html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
