// 1099 Desk UI: keyboard-first. Everything is local (127.0.0.1); drafts only.
"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (x) => (x == null || x === "" ? "" : Number(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const CLS = { individual: "Individual/sole prop", c_corp: "C corporation", s_corp: "S corporation", partnership: "Partnership",
  trust: "Trust/estate", llc: "LLC", other: "Other", multiple: "more than one box", "": "(blank)" };
const DEC = { issue: "Draft form", no_form: "No form", hold: "Hold" };
const st = { batches: [], batch: null, data: null, tab: "queue", sel: 0, vsel: 0, wsel: 0, fixing: false };

function fmtTin(t, typ) {
  t = String(t || "").replace(/\D/g, "");
  if (t.length !== 9) return t;
  return typ === "EIN" ? `${t.slice(0, 2)}-${t.slice(2)}` : `${t.slice(0, 3)}-${t.slice(3, 5)}-${t.slice(5)}`;
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.hidden = false; clearTimeout(t._h); t._h = setTimeout(() => (t.hidden = true), 2200); }
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
}
function queue() { return st.data ? st.data.vendors.filter((v) => v.review) : []; }
function openItems() { return queue().filter((v) => v.status === "pending" || v.status === "skipped"); }

async function load(batch) {
  st.batch = batch;
  st.data = await api(`/api/batch/${encodeURIComponent(batch)}`);
  localStorage.setItem("n9-batch", batch);
  render();
}
async function init() {
  const b = await api("/api/batches");
  st.batches = b.batches;
  $("#ver").textContent = b.version;
  const sel = $("#batch");
  sel.innerHTML = st.batches.map((x) => `<option>${esc(x)}</option>`).join("");
  sel.onchange = () => { st.sel = 0; load(sel.value); };
  if (!st.batches.length) { $("#queue").innerHTML = `<div class="empty">No batches yet. Run <span class="mono">./n9 demo</span> or <span class="mono">./n9 run ...</span></div>`; return; }
  const want = localStorage.getItem("n9-batch");
  const pick = st.batches.includes(want) ? want : st.batches[0];
  sel.value = pick;
  await load(pick);
}

function tagFor(v) {
  if (v.decision === "hold") return `<span class="tag hold">hold</span>`;
  if (v.decision === "issue") return `<span class="tag ok">${v.forms.map((f) => f.form).join(" + ")}</span>`;
  return `<span class="tag">no form</span>`;
}
function statusTag(v) {
  const c = { pending: "rev", skipped: "hold", approved: "ok", fixed: "ok", auto: "info" }[v.status] || "";
  return `<span class="tag ${c}">${esc(v.status)}</span>`;
}
function amountLine(v) {
  const parts = Object.entries(v.totals).map(([k, a]) => `${esc(k)} ${money(a)}`);
  if (v.card_total) parts.push(`card ${money(v.card_total)}`);
  return parts.join(" · ");
}

function renderLine() {
  const d = st.data, t = d.totals;
  const open = openItems().length;
  $("#qcount").textContent = open ? open : "";
  const cq = (d.class_queue || []).length;
  const cc = $("#ccount"); if (cc) cc.textContent = cq ? cq : "";
  const due = d.due.find((x) => x.key === "recipient_copy");
  $("#line").innerHTML = `<b>${esc(d.client.name || d.batch)}</b> · tax year ${d.tax_year} · ${t.vendors} vendors · ` +
    `<b>${t.forms["1099-NEC"]}</b> NEC + <b>${t.forms["1099-MISC"]}</b> MISC to draft · ${t.hold} on hold · ` +
    `${open} to review · recipient copies due <b>${esc(due.date)}</b>${due.moved ? ` (${esc(due.why)})` : ""}`;
}

function w9Block(v) {
  const f = v.w9_fields;
  if (!f) return `<p class="dim">No W-9 matched this vendor.</p>`;
  const low = new Set(v.low || []);
  const row = (k, label, val) => `<div class="k">${label}</div><div class="${low.has(k) ? "low" : ""}">${esc(val) || '<span class="dim">blank</span>'}${low.has(k) ? " (check)" : ""}</div>`;
  const tin = f.ssn ? fmtTin(f.ssn, "SSN") + " (SSN box)" : f.ein ? fmtTin(f.ein, "EIN") + " (EIN box)" : "";
  return `<div class="kv">` +
    row("name", "Line 1 name", f.name) + row("business", "Line 2 business", f.business) +
    row("classification", "Classification", CLS[f.classification] ?? f.classification) +
    (f.classification === "llc" ? row("llc_code", "LLC code", f.llc_code) : "") +
    row("exempt_code", "Exempt payee code", f.exempt_code) + row("address", "Address", f.address) +
    row("citystatezip", "City, state, ZIP", f.citystatezip) + row(f.ssn ? "ssn" : "ein", "TIN", tin) +
    `<div class="k">File</div><div class="mono dim">${esc(v.w9_file)} · read from ${esc(v.w9_source)} · matched by ${esc(v.match.how)}</div></div>`;
}
function detail(v) {
  const flags = v.flags.map((f) => `<li class="${f.level}"><span class="tag ${f.level === "hold" ? "hold" : f.level === "review" ? "rev" : "info"}">${esc(f.code)}</span> ${esc(f.text)}</li>`).join("");
  const forms = v.decision === "no_form" ? "" : v.forms.map((f) => `${f.form} ${Object.entries(f.boxes).map(([b, a]) => `box ${b} $${money(a)}`).join(", ")}`).join("; ");
  const img = v.w9 ? `<div class="preview"><img alt="W-9 page" src="/api/w9img/${encodeURIComponent(st.batch)}/${encodeURIComponent(v.w9)}"></div>` : "";
  return `<div class="detail"><h2>${esc(v.name)} <span class="dim mono">${esc(v.id)}</span> ${statusTag(v)}</h2>
    <div class="decision">Desk call: <b>${DEC[v.decision]}</b> ${forms ? "· " + esc(forms) : ""}</div>
    <div class="dim">Paid: ${amountLine(v)} · ${v.rows.length} row(s)${v.type_raw.length ? " · as " + esc(v.type_raw.join(", ")) : ""}</div>
    <ul class="flags">${flags}</ul>
    <div class="grid2"><div>${w9Block(v)}
      <div class="actions"><span><kbd>a</kbd> approve</span><span><kbd>f</kbd> fix</span><span><kbd>s</kbd> skip</span><span><kbd>u</kbd> reopen</span></div>
      <div id="fixbox"></div></div>${img}</div></div>`;
}

function renderQueue() {
  const q = queue();
  const el = $("#queue");
  if (!q.length) { el.innerHTML = `<div class="empty">Nothing needs review in this batch.</div>`; return; }
  st.sel = Math.max(0, Math.min(st.sel, q.length - 1));
  const items = q.map((v, i) => `<div class="item ${i === st.sel ? "sel" : ""} ${v.status === "pending" || v.status === "skipped" ? "" : "done"}" data-i="${i}">
      <div><span class="n">${esc(v.name)}</span> ${tagFor(v)} ${statusTag(v)}</div>
      <div class="dim">${v.flags.filter((f) => f.level !== "info").map((f) => esc(f.code)).join(", ")}</div></div>`).join("");
  el.innerHTML = `<div class="split"><div class="list" id="qlist">${items}</div><div>${detail(q[st.sel])}</div></div>`;
  el.querySelectorAll(".item").forEach((n) => (n.onclick = () => { st.sel = +n.dataset.i; renderQueue(); }));
  const s = el.querySelector(".item.sel");
  if (s) s.scrollIntoView({ block: "nearest" });
}
function renderVendors() {
  const vs = st.data.vendors;
  st.vsel = Math.max(0, Math.min(st.vsel, vs.length - 1));
  const rows = vs.map((v, i) => {
    const nec = v.decision !== "no_form" ? (v.forms.find((f) => f.form === "1099-NEC") || { boxes: {} }).boxes["1a"] : null;
    const misc = v.decision !== "no_form" ? (v.forms.find((f) => f.form === "1099-MISC") || { boxes: {} }).boxes : {};
    const miscSum = Object.values(misc || {}).reduce((a, b) => a + b, 0);
    return `<tr class="${i === st.vsel ? "sel" : ""}" data-i="${i}"><td class="mono">${esc(v.id)}</td><td>${esc(v.name)}</td>
      <td>${esc(v.recipient.name)}</td><td class="mono">${esc(fmtTin(v.recipient.tin, v.recipient.tin_type))}</td>
      <td>${esc(CLS[v.recipient.classification] ?? "")}</td><td>${tagFor(v)}</td><td class="num">${money(nec)}</td>
      <td class="num">${miscSum ? money(miscSum) : ""}</td><td>${statusTag(v)}</td>
      <td class="dim">${v.flags.map((f) => esc(f.code)).join(", ")}</td></tr>`;
  }).join("");
  $("#vendors").innerHTML = `<table class="stack"><thead><tr><th>ID</th><th>Payment list name</th><th>W-9 name</th><th>TIN</th><th>Class</th><th>Call</th>
    <th class="num">NEC 1a</th><th class="num">MISC</th><th>Status</th><th>Flags</th></tr></thead><tbody>${rows}</tbody></table>`;
  labelCells($("#vendors"));
  $("#vendors").querySelectorAll("tbody tr").forEach((n) => (n.onclick = () => { st.vsel = +n.dataset.i; renderVendors(); }));
}
function renderW9s() {
  const rows = st.data.w9s.map((w) => {
    const f = w.fields || {};
    return `<tr><td class="mono">${esc(w.id)}</td><td class="mono">${esc(w.file)}</td><td>${esc(w.source || "")}</td>
      <td>${esc(f.name)}</td><td>${esc(f.business)}</td><td>${esc(CLS[f.classification] ?? f.classification ?? "")}${f.llc_code ? " " + esc(f.llc_code) : ""}</td>
      <td class="mono">${esc(f.ssn ? fmtTin(f.ssn, "SSN") : f.ein ? fmtTin(f.ein, "EIN") : "")}</td>
      <td>${esc((w.used_by || []).join(", ")) || '<span class="dim">unused</span>'}</td><td class="dim">${esc(w.error || "")}</td></tr>`;
  }).join("");
  $("#w9s").innerHTML = `<table class="stack"><thead><tr><th>ID</th><th>File</th><th>Read from</th><th>Line 1</th><th>Line 2</th><th>Class</th><th>TIN</th><th>Vendor</th><th>Error</th></tr></thead><tbody>${rows}</tbody></table>`;
  labelCells($("#w9s"));
}
function renderTotals() {
  const t = st.data.totals;
  const card = (k, v, sub = "") => `<div class="cardb"><div class="dim">${k}</div><div class="big num">${v}</div><div class="dim">${sub}</div></div>`;
  const boxes = Object.entries(t.boxes).map(([k, a]) => `<tr><td>${esc(k)}</td><td class="num">${money(a)}</td></tr>`).join("");
  const kinds = Object.entries(t.by_kind).map(([k, a]) => `<tr><td>paid as ${esc(k)}</td><td class="num">${money(a)}</td></tr>`).join("");
  const due = st.data.due.map((d) => `<tr><td>${esc(d.label)}</td><td class="mono">${esc(d.date)}</td><td class="dim">${d.moved ? `${esc(d.why)}; moved to the next business day` : ""}</td></tr>`).join("");
  $("#totals").innerHTML = `<div class="cards">${card("Total paid", money(t.paid_total), `${t.rows} rows · ${t.vendors} vendors`)}
    ${card("Card / payment app", money(t.card_total), "1099-K by the payment processor")}
    ${card("Drafts", t.forms["1099-NEC"] + t.forms["1099-MISC"], `${t.forms["1099-NEC"]} NEC · ${t.forms["1099-MISC"]} MISC`)}
    ${card("On hold", t.hold, `$${money(t.hold_amount)} waiting on W-9s or TINs`)}
    ${card("Review open", t.review_open, "doubtful or incomplete vendors")}
    ${card("W-9 files", t.w9_files, `${t.w9_unread} unreadable · ${t.w9_unused} not matched`)}</div>
    <div class="grid2"><div><h3>Control totals</h3><table><tbody>${kinds}${boxes}</tbody></table></div>
    <div><h3>Calendar facts</h3><table><tbody>${due}</tbody></table>
    <p class="dim">From the Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026). Weekends and District of Columbia legal holidays move a date to the next business day (IRC 7503). A calendar fact, not legal advice.</p></div></div>`;
}
function renderExports() {
  const ex = st.data.exports;
  const links = ex.map((p) => `<li><a href="/files/${encodeURIComponent(st.batch)}/${p.split("/").map(encodeURIComponent).join("/")}">${esc(p)}</a></li>`).join("");
  $("#exports").innerHTML = `<p>Press <kbd>e</kbd> to write the drafts for this batch: filled official 1099-NEC and 1099-MISC pages
    (Copy B, Copy 1, Copy 2, each stamped DRAFT), the <span class="mono">_1099.xlsx</span> control workbook and W-9 request letters.
    The desk never files or sends anything.</p>${ex.length ? `<ul class="mono">${links}</ul>` : `<div class="empty">No drafts written yet.</div>`}`;
}

function classVendors() {
  const ids = new Set((st.data && st.data.class_queue) || []);
  return st.data ? st.data.vendors.filter((v) => ids.has(v.id)) : [];
}
function renderClass() {
  const q = classVendors();
  const el = $("#classq");
  if (!el) return;
  if (!q.length) { el.innerHTML = `<div class="empty">No unread classifications in this batch. A class still goes to the ordinary queue when it was read and needs judgment (LLC taxed as partnership, or a medical corporation).</div>`; return; }
  st.csel = Math.max(0, Math.min(st.csel || 0, q.length - 1));
  const v = q[st.csel];
  const items = q.map((x, i) => `<div class="item ${i === st.csel ? "sel" : ""}" data-i="${i}">
      <div><span class="n">${esc(x.name)}</span> ${statusTag(x)}</div>
      <div class="dim">${x.flags.filter((f) => f.level !== "info").map((f) => esc(f.code)).join(", ")}</div></div>`).join("");
  const keys = Object.entries({1:"Individual",2:"C corp",3:"S corp",4:"Partnership",5:"Trust",6:"LLC as C",7:"LLC as S",8:"LLC as P"})
    .map(([k,l]) => `<span><kbd>${k}</kbd> ${l}</span>`).join("");
  const crop = v.w9 ? `<div class="classcrop"><img alt="Classification area of the W-9" src="/api/classcrop/${encodeURIComponent(st.batch)}/${encodeURIComponent(v.w9)}"></div>` : `<p class="dim">No W-9 page is matched, so there is no class area to show.</p>`;
  el.innerHTML = `<div class="split"><div class="list" id="clist">${items}</div><div class="detail">
    <h2>${esc(v.name)} <span class="dim mono">${esc(v.id)}</span> ${statusTag(v)}</h2>
    <div class="dim">Paid: ${amountLine(v)} · desk call: ${DEC[v.decision]} · ${q.length} unread-class vendor(s). One key sets the class and moves on. It does not approve the line.</div>
    ${crop}
    <div class="classkeys">${keys} <span><kbd>s</kbd> skip</span> <span><kbd>j</kbd>/<kbd>k</kbd> next/prev</span> <span><kbd>q</kbd> queue</span></div>
    </div></div>`;
  el.querySelectorAll(".item").forEach((n) => (n.onclick = () => { st.csel = +n.dataset.i; renderClass(); }));
  const s = el.querySelector(".item.sel");
  if (s) s.scrollIntoView({ block: "nearest" });
}

function render() {
  if (!st.data) return;
  renderLine();
  for (const t of ["queue", "vendors", "w9s", "totals", "exports", "classq"]) { const el = $("#" + t); if (el) el.hidden = t !== st.tab; }
  document.querySelectorAll("#tabs a").forEach((a) => a.classList.toggle("on", a.dataset.tab === st.tab));
  ({ queue: renderQueue, vendors: renderVendors, w9s: renderW9s, totals: renderTotals, exports: renderExports, classq: renderClass })[st.tab]();
}

async function actClass(action, key) {
  const q = classVendors();
  const v = q[st.csel || 0];
  if (!v) return;
  const body = action === "class" ? { vendor: v.id, action: "class", key } : { vendor: v.id, action };
  st.data = await api(`/api/review/${encodeURIComponent(st.batch)}`, body);
  toast(`${v.id} ${action === "class" ? "class set" : "skipped"}`);
  const q2 = classVendors();
  st.csel = Math.min(st.csel || 0, Math.max(0, q2.length - 1));
  render();
}
async function act(action, fix) {
  const q = queue();
  const v = q[st.sel];
  if (!v) return;
  st.data = await api(`/api/review/${encodeURIComponent(st.batch)}`, { vendor: v.id, action, fix });
  toast(`${v.id} ${action === "fix" ? "fixed" : action === "approve" ? "approved" : action === "skip" ? "skipped" : "reopened"}`);
  if (action !== "reopen") {
    const q2 = queue();
    const next = q2.findIndex((x, i) => i > st.sel && (x.status === "pending" || x.status === "skipped"));
    if (next >= 0) st.sel = next;
  }
  render();
}
function openFix() {
  const v = queue()[st.sel];
  if (!v) return;
  st.fixing = true;
  const r = v.recipient;
  $("#fixbox").innerHTML = `<form class="fix" id="fixform">
    <label>Decision <select name="decision">${Object.entries(DEC).map(([k, l]) => `<option value="${k}" ${k === v.decision ? "selected" : ""}>${l}</option>`).join("")}</select></label>
    <label>Recipient name <input name="name" value="${esc(r.name)}"></label>
    <label>TIN <input name="tin" value="${esc(r.tin)}"></label>
    <label>TIN type <select name="tin_type">${["SSN", "ITIN", "EIN"].map((x) => `<option ${x === r.tin_type ? "selected" : ""}>${x}</option>`).join("")}</select></label>
    <label>Address <input name="address" value="${esc(r.address)}"></label>
    <label>City, state, ZIP <input name="citystatezip" value="${esc(r.citystatezip)}"></label>
    <div class="dim"><kbd>Enter</kbd> save · <kbd>Esc</kbd> cancel</div></form>`;
  const f = $("#fixform");
  f.querySelector("select").focus();
  f.onsubmit = (e) => { e.preventDefault(); saveFix(f); };
  f.onkeydown = (e) => {
    if (e.key === "Escape") { e.preventDefault(); st.fixing = false; render(); }
    if (e.key === "Enter") { e.preventDefault(); saveFix(f); }
  };
}
function saveFix(f) {
  const fix = Object.fromEntries(new FormData(f).entries());
  fix.tin = fix.tin.replace(/\D/g, "");
  st.fixing = false;
  act("fix", fix);
}

document.addEventListener("keydown", async (e) => {
  if (st.fixing || e.ctrlKey || e.metaKey || e.altKey) return;
  if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName)) return;
  const k = e.key;
  if (k === "?") { $("#help").hidden = !$("#help").hidden; return; }
  if (k === "Escape") { $("#help").hidden = true; return; }
  if (k === "c" && st.tab !== "classq") { st.tab = "classq"; st.csel = 0; render(); return; }
  if (k === "q" && st.tab === "classq") { st.tab = "queue"; render(); return; }
  const tabs = ["queue", "vendors", "w9s", "totals", "exports"];
  if (/^[1-5]$/.test(k) && st.tab !== "classq") { st.tab = tabs[+k - 1]; render(); return; }
  if (k === "b" && st.batches.length) {
    const i = (st.batches.indexOf(st.batch) + 1) % st.batches.length;
    $("#batch").value = st.batches[i]; st.sel = 0; await load(st.batches[i]); return;
  }
  if (k === "e") { const r = await api(`/api/export/${encodeURIComponent(st.batch)}`, {}); toast(`${r.forms} draft forms, ${r.letters} letters written`); await load(st.batch); return; }
  if (st.tab === "classq") {
    const n = classVendors().length;
    if (k === "j" || k === "ArrowDown") { st.csel = Math.min(n - 1, (st.csel || 0) + 1); renderClass(); e.preventDefault(); }
    else if (k === "k" || k === "ArrowUp") { st.csel = Math.max(0, (st.csel || 0) - 1); renderClass(); e.preventDefault(); }
    else if (k === "s") { e.preventDefault(); actClass("skip"); }
    else if (/^[1-8]$/.test(k)) { e.preventDefault(); actClass("class", k); }
  } else if (st.tab === "queue") {
    const n = queue().length;
    if (k === "j" || k === "ArrowDown") { st.sel = Math.min(n - 1, st.sel + 1); renderQueue(); e.preventDefault(); }
    else if (k === "k" || k === "ArrowUp") { st.sel = Math.max(0, st.sel - 1); renderQueue(); e.preventDefault(); }
    else if (k === "a") act("approve");
    else if (k === "s") act("skip");
    else if (k === "u") act("reopen");
    else if (k === "f") { e.preventDefault(); openFix(); }
  } else if (st.tab === "vendors") {
    if (k === "j" || k === "ArrowDown") { st.vsel++; renderVendors(); }
    else if (k === "k" || k === "ArrowUp") { st.vsel--; renderVendors(); }
  }
});
document.querySelectorAll("#tabs a").forEach((a) => (a.onclick = () => { st.tab = a.dataset.tab; render(); }));
$("#help").onclick = () => ($("#help").hidden = true);
init().catch((err) => { $("#queue").innerHTML = `<div class="empty">Could not load: ${esc(err.message)}</div>`; });

// narrow screens show each table row as a small card; every cell carries its column name
function labelCells(root) {
  for (const t of root.querySelectorAll("table.stack")) {
    const heads = [...t.querySelectorAll("thead th")].map((h) => h.textContent);
    for (const tr of t.querySelectorAll("tbody tr")) {
      [...tr.children].forEach((td, i) => td.setAttribute("data-label", heads[i] || ""));
    }
  }
}
