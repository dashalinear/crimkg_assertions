"use strict";
const D = window.SITE_DATA, N = D.numbers;
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.29.0/full/";
const TYPES = {IMPRISONMENT: "Imprisonment", FINE: "Fine", CORRECTIONAL_LABOR: "Correctional labour",
  COMPULSORY_LABOR: "Compulsory labour", RESTRICTION_OF_FREEDOM: "Restriction of freedom",
  ACQUITTAL: "Acquittal", CONVICTION: "Conviction", TERMINATION: "Case terminated",
  RETURN_TO_PROSECUTOR: "Returned to the prosecutor"};
const STATUS = {IMPOSED: "Decided by this court", UPHELD: "Upheld on review",
  MODIFIED_OR_REVERSED: "Modified or reversed", EXECUTED_SENTENCE: "Sentence being executed",
  PRIOR_CONVICTION: "Prior conviction", PARTY_POSITION: "Asked for by a party",
  STATUTORY_NORM: "Text of the law", OTHER_PERSON: "Another person", NEGATED: "Not imposed",
  EXTRACTION_ERROR: "Extraction error"};
const PARTS = {INTRODUCTORY: "introductory part", DESCRIPTIVE: "descriptive part",
  OPERATIVE: "operative part", UNKNOWN: "part not identified"};
const $ = id => document.getElementById(id);
const cases = D.examples.slice();
let resolved = false, current = 0, selected = null;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function svg(tag, attrs, parent, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  if (parent) parent.append(e);
  return e;
}
function value(a) {
  let s = TYPES[a.type] || a.type;
  if (a.term_months) s += `, ${a.term_months} months`;
  if (a.fine_rub) s += `, ${a.fine_rub.toLocaleString("en-US")} RUB`;
  if (a.conditional) s += ", conditional";
  return s;
}
const isAll = () => current === "all";
const look = a => !resolved ? "main" : a.main ? "main" : "off";

/* Graph: boxes in columns, so that labels never overlap. */
const W = 226, H = 48, STEP = 60;
function box(root, x, y, title, sub, cls, act) {
  const g = svg("g", {class: "node " + cls, transform: `translate(${x - W / 2},${y - H / 2})`}, root);
  svg("rect", {width: W, height: H, rx: 4}, g);
  svg("text", {x: 12, y: sub ? 20 : 29, "font-size": 14, "font-weight": 700}, g, title);
  if (sub) svg("text", {x: 12, y: 38, "font-size": 13}, g, sub);
  if (act) {
    g.setAttribute("tabindex", 0); g.setAttribute("role", "button");
    g.addEventListener("click", act);
    g.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); act(); }
    });
  }
}
function edge(root, x1, y1, x2, y2, cls) {
  const m = (x1 + x2) / 2;
  svg("path", {class: "edge " + cls, d: `M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`}, root);
}
function facts(edges, nodes, k, caseX, caseY, x, top, half) {
  const side = Math.sign(x - caseX);
  cases[k].assertions.forEach((a, i) => {
    const y = top + i * STEP, sel = selected && selected[0] === k && selected[1] === i;
    edge(edges, caseX + side * half, caseY, x - side * W / 2, y, look(a));
    box(nodes, x, y, value(a), resolved ? STATUS[a.status] : a.kind === "OUTCOME" ? "HAS_OUTCOME" : "HAS_SENTENCE",
      `fact ${look(a)}${sel ? " sel" : ""}`, () => pick(k, i));
  });
}
function drawGraph() {
  const pane = $("graph"); pane.textContent = "";
  const all = isAll(), width = all ? 1130 : 790;
  const count = all ? 10 : Math.max(3, cases[current].assertions.length);
  const height = count * STEP + 20;
  const root = svg("svg", {viewBox: `0 0 ${width} ${height}`, role: "group", "aria-label": "Knowledge graph"});
  root.style.width = "100%"; root.style.minWidth = (all ? 900 : 600) + "px";
  const edges = svg("g", {}, root), nodes = svg("g", {}, root);
  if (!all) {
    const c = cases[current], mid = height / 2, n = c.assertions.length, cx = 395;
    edge(edges, 228, mid - 45, cx - W / 2, mid, ""); edge(edges, 228, mid + 45, cx - W / 2, mid, "");
    box(nodes, 115, mid - 45, c.court_en, c.region, "", null);
    box(nodes, 115, mid + 45, c.article, "Article", "", null);
    facts(edges, nodes, current, cx, mid, 675, mid - (n - 1) * STEP / 2, W / 2);
    box(nodes, cx, mid, "Case", `${c.decision_type.toLowerCase()}, ${c.instance.toLowerCase()} instance`, "case", null);
  } else {
    const place = [[355, 210, 115, 30], [355, 510, 115, 450], [775, 210, 1015, 180], [775, 510, 1015, 450]];
    const shared = [], at = {};
    for (const c of cases.slice(0, 4)) for (const s of [c.court_en, c.article])
      if (!shared.includes(s)) shared.push(s);
    shared.forEach((s, i) => at[s] = 90 + i * 110);
    place.forEach(([x, y, fx, top], k) => {
      const c = cases[k], side = x < 565 ? 1 : -1;
      for (const s of [c.court_en, c.article])
        edge(edges, x + side * 75, y, 565 - side * 92, at[s], "");
      facts(edges, nodes, k, x, y, fx, top, 75);
    });
    for (const s of shared) small(nodes, 565, at[s], s, "", 184);
    place.forEach(([x, y], k) => small(nodes, x, y, "Case " + (k + 1), "case", 150));
  }
  pane.append(root);
  if (!all) pane.scrollLeft = pane.scrollWidth; // on a narrow screen show the assertions first
}
function small(root, x, y, title, cls, w) {
  const g = svg("g", {class: "node " + cls, transform: `translate(${x - w / 2},${y - 20})`}, root);
  svg("rect", {width: w, height: 40, rx: 4}, g);
  svg("text", {x: w / 2, y: 25, "font-size": 14, "font-weight": 700, "text-anchor": "middle"}, g, title);
}

function drawText() {
  const t = $("text"); t.textContent = "";
  if (isAll()) return;
  const c = cases[current]; let at = 0;
  c.assertions.forEach((a, i) => {
    t.append(c.text.slice(at, a.start));
    const m = el("mark", c.text.slice(a.start, a.end));
    if (look(a) === "off") m.classList.add("off");
    if (selected && selected[1] === i) m.classList.add("sel");
    m.onclick = () => pick(current, i);
    t.append(m); at = a.end;
  });
  t.append(c.text.slice(at));
}
function drawAnswer() {
  const box = $("answer"); box.textContent = "";
  const list = isAll() ? cases.slice(0, 4).flatMap(c => c.assertions) : cases[current].assertions;
  const got = resolved ? list.filter(a => a.main) : list;
  box.append(el("p", isAll() ? "Query: what did these courts decide?" : "Query: what did this court decide?"));
  const p = el("p");
  p.append(el("strong", got.length ? `${got.length} ${got.length === 1 ? "answer" : "answers"}: ` : "No outcome or penalty decided by this court."));
  p.append(got.map(value).join("; "));
  box.append(p);
  const up = resolved ? list.filter(a => a.status === "UPHELD") : [];
  if (up.length) box.append(el("p", "Upheld from the reviewed verdict: " + up.map(value).join("; ")));
  if (!list.length) box.append(el("p", "The extraction found no outcome or penalty in this text."));
}
function drawDetail() {
  const box = $("detail"); box.textContent = "";
  if (!selected) { box.append(el("p", "Select a highlighted phrase or a node to see why it has its status.", "note")); return; }
  const c = cases[selected[0]], a = c.assertions[selected[1]];
  const head = el("p"); head.append(el("strong", value(a)), `, found in the ${PARTS[a.part] || a.part}: `);
  const q = el("span", "«" + c.text.slice(a.start, a.end) + "»"); q.lang = "ru"; head.append(q);
  box.append(head);
  if (!resolved) { box.append(el("p", "Before resolution the graph does not record whose statement this is.")); return; }
  const s = el("p"); s.append(el("strong", STATUS[a.status] + ". "), D.definitions[a.status]); box.append(s);
  const r = el("p", undefined, "note"); r.append("Status ", el("code", a.status), ", rule ", el("code", a.rule)); box.append(r);
}
function draw() {
  $("before").setAttribute("aria-pressed", !resolved); $("after").setAttribute("aria-pressed", resolved);
  $("workspace").classList.toggle("all", isAll());
  $("summary").textContent = isAll()
    ? "Four decisions that share courts and articles of the Criminal Code." : cases[current].summary;
  drawText(); drawGraph(); drawAnswer(); drawDetail();
}
function pick(k, i) { selected = [k, i]; draw(); }
function fillCases() {
  const s = $("case"); s.textContent = "";
  cases.forEach((c, i) => { const o = el("option", c.title); o.value = i; s.append(o); });
  const o = el("option", "All four decisions in one graph"); o.value = "all"; s.append(o);
  s.value = current;
}
$("case").onchange = e => { current = e.target.value === "all" ? "all" : +e.target.value; selected = null; draw(); };
$("before").onclick = () => { resolved = false; draw(); };
$("after").onclick = () => { resolved = true; draw(); };

/* The rules of the thesis run in the browser through a WebAssembly build of Python. */
let python = null;
function loadScript(src) {
  return new Promise((ok, fail) => {
    const s = document.createElement("script");
    s.src = src; s.onload = ok; s.onerror = () => { s.remove(); fail(new Error("no connection")); };
    document.head.append(s);
  });
}
async function startPython() {
  if (!window.loadPyodide) await loadScript(PYODIDE + "pyodide.js");
  const py = await window.loadPyodide({indexURL: PYODIDE});
  for (const [path, code] of Object.entries(window.ENGINE)) {
    py.FS.mkdirTree("/engine/" + path.split("/").slice(0, -1).join("/"));
    py.FS.writeFile("/engine/" + path, code);
  }
  py.runPython("import sys, json\nsys.path.insert(0, '/engine')\nfrom crimkg_assertions.demo import analyze_text");
  return py;
}
/* Python counts code points and JavaScript counts UTF-16 units. */
function toUnits(text, result) {
  const at = [0]; for (const ch of text) at.push(at[at.length - 1] + ch.length);
  for (const a of result.assertions) { a.start = at[a.start]; a.end = at[a.end]; }
  return result;
}
$("run").onclick = async () => {
  const text = $("own").value.trim(), state = $("run-state");
  if (!text) { state.textContent = "Paste a text first."; return; }
  $("run").disabled = true;
  try {
    state.textContent = python ? "Analysing" : "Loading the interpreter";
    python = python || await startPython();
    python.globals.set("TEXT", text);
    const r = toUnits(text, JSON.parse(python.runPython("json.dumps(analyze_text(TEXT))")));
    const own = {id: "own", title: "Your text", court_en: "Court", region: "not identified",
      article: "not identified", summary: "The text you entered, analysed in this browser.", text, ...r};
    const k = cases.findIndex(c => c.id === "own");
    if (k < 0) cases.push(own); else cases[k] = own;
    current = k < 0 ? cases.length - 1 : k; selected = null; resolved = true;
    fillCases(); draw();
    state.textContent = `Found: ${r.assertions.length}. The result is shown in the graph above.`;
    $("demo-title").scrollIntoView();
  } catch (e) {
    state.textContent = "The interpreter could not be loaded. Check the connection and try again; the prepared decisions work without it.";
    console.error(e);
  }
  $("run").disabled = false;
};

/* Results: all numbers come from data.js. */
const f3 = x => x.toFixed(3), int = x => x.toLocaleString("en-US");
function row(head, cells) {
  const r = el("tr"), h = el("th", head); h.scope = "row"; r.append(h);
  for (const c of cells) r.append(el("td", c)); return r;
}
function table(t, head, rows) {
  const r = el("tr"); for (const h of head) { const c = el("th", h); c.scope = "col"; r.append(c); }
  const th = el("thead"), tb = el("tbody"); th.append(r); tb.append(...rows); t.append(th, tb);
}
$("corpus-line").textContent = `The corpus has ${int(N.documents)} decisions of ${N.courts} courts in ${N.regions} regions. `
  + `Of ${int(N.status_assertions)} outcomes and penalties extracted from them, the rules attribute ${int(N.status_context_rules_imposed)} (${N.status_context_rules_imposed_pct}%) to the court that issued the decision.`;
$("quality").append(row("Before resolution", [f3(N.ev_test_baseline_p), "1.000"]),
  row("After resolution", [f3(N.ev_test_rules_p), f3(N.ev_test_rules_r)]));
$("quality-note").textContent = `${N.ev_test_n} assertions. 95% confidence intervals after resolution: precision ${f3(N.ev_test_rules_p_lo)} to ${f3(N.ev_test_rules_p_hi)}, recall ${f3(N.ev_test_rules_r_lo)} to ${f3(N.ev_test_rules_r_hi)}. Before resolution everything is kept, so recall is 1 by construction.`;
const SERIES = [["before", "Before resolution"], ["after", "After resolution"], ["official", "Official statistics"]];
for (const [k, name] of SERIES) { const s = el("span", name); s.style.setProperty("--c", `var(--${k})`); $("legend").append(s); }
const top100 = Math.max(...D.penalties.flatMap(p => SERIES.map(s => p[s[0]])));
for (const p of D.penalties) {
  const g = el("div", undefined, "group"), bars = el("div"); g.append(el("div", p.label), bars);
  for (const [k, name] of SERIES) {
    const b = el("div", undefined, "bar"), i = el("i");
    b.title = `${p.label}, ${name.toLowerCase()}: ${p[k]}%`;
    b.style.setProperty("--c", `var(--${k})`); i.style.width = 100 * p[k] / top100 + "%";
    b.append(i, el("b", p[k].toFixed(1) + "%")); bars.append(b);
  }
  $("chart").append(g);
}
$("chart-note").textContent = `${int(N.s1_before_all_assertions_n)} penalties before resolution, ${N.s1_after_imposed_final_n} after it. The total variation distance to the official distribution falls from ${N.s1_before_all_assertions_tv} to ${N.s1_after_imposed_final_tv}.`;
table($("chart-table"), ["Penalty", ...SERIES.map(s => s[1])],
  D.penalties.map(p => row(p.label, SERIES.map(s => p[s[0]].toFixed(1) + "%"))));
table($("acquittals"), ["Source", "Share"], [
  row("Graph before resolution, all decisions", [N.s3_before_all_documents_pct.toFixed(1) + "%"]),
  row("Graph before resolution, first-instance decisions", [N.s3_before_first_instance_documents_pct + "%"]),
  row("Graph after resolution, first-instance decisions", [N.s3_after_first_instance_imposed_pct + "%"]),
  row("Official statistics, all cases", [N.s3_official_all_pct + "%"]),
  row("Official statistics without private prosecution", [N.s3_official_public_pct + "%"])]);
$("own").value = cases[0].text;
fillCases(); draw();
