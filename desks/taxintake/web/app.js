"use strict";
// Tax Intake desk. Keyboard first: 1-4 views, j/k rows, Enter open/accept, ? help.
const S = { batch: null, data: null, view: "clients", sel: 0, client: null, queue: [], qi: 0, zoom: false,
            doc: null, docPage: 0, editing: false, img: {} };
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (v) => (v === "" || v == null) ? "" : Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const who = () => localStorage.getItem("ti-who") || "reviewer";

async function api(path, opts) {
  const r = await fetch(path, opts);
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), 2200);
}

async function boot() {
  const bs = await api("/api/batches");
  const sel = $("#batchsel");
  sel.innerHTML = bs.map((b) => `<option value="${esc(b.id)}">${esc(b.id)} (${b.docs} docs)</option>`).join("");
  const want = (location.hash.match(/^#\/([^/]+)/) || [])[1];
  S.batch = (bs.find((b) => b.id === want) || bs.find((b) => b.id === "demo") || bs[0] || {}).id || null;
  sel.value = S.batch || "";
  sel.onchange = () => { S.batch = sel.value; S.client = null; load(); };
  const v = (location.hash.match(/^#(clients|review|docs|hours)/) || [])[1];
  if (v) S.view = v;
  if (!S.batch) { $("#view").innerHTML = `<p class="empty">No batches yet. Run <code>./ti demo</code> or <code>./ti run FOLDER --clients clients.json --batch NAME</code>.</p>`; return; }
  await load();
}

async function load() {
  S.data = await api(`/api/batch/${encodeURIComponent(S.batch)}`);
  $("#ver").textContent = "v" + S.data.version;
  if (S.view === "review") S.queue = await api(`/api/queue/${encodeURIComponent(S.batch)}`);
  render();
}

function line() {
  const d = S.data, h = d.hours;
  const miss = d.clients.reduce((a, c) => a + c.missing, 0);
  const scope = d.scope && d.scope.warning ? ` · <span class="warnt">${esc(d.scope.warning)}</span>` : "";
  $("#line").innerHTML = `<b>${d.docs.length}</b> documents · <b>${d.clients.length}</b> clients · ` +
    `<b>${d.queue}</b> fields to review · <b>${miss}</b> expected documents missing · ` +
    `<b>${d.unmatched.length}</b> with no client · about <b>${h.saved_hours}</b> staff hours saved on this batch` +
    ` <span class="dim">(estimate)</span>${scope}`;
  $("#qn").textContent = d.queue ? d.queue : "";
}

function setView(v) {
  S.view = v; S.sel = 0; S.doc = null;
  location.hash = `#${v}`;
  if (v === "review") { api(`/api/queue/${encodeURIComponent(S.batch)}`).then((q) => { S.queue = q; S.qi = 0; render(); }); return; }
  render();
}

function render() {
  if (!S.data) return;
  line();
  document.querySelectorAll("#tabs a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + S.view));
  ({ clients: renderClients, review: renderReview, docs: renderDocs, hours: renderHours })[S.view]();
}

// ---------------------------------------------------------------- clients
function renderClients() {
  const cs = S.data.clients;
  const rows = cs.map((c, i) => {
    const pct = c.expected ? Math.round(100 * c.received / c.expected) : 100;
    const st = c.missing ? `<span class="tag miss">${c.missing} missing</span>` : `<span class="tag ok">all expected in</span>`;
    const rv = c.review ? ` <span class="tag rev">${c.review} to review</span>` : "";
    const ur = c.unreadable ? ` <span class="tag rev">${c.unreadable} unreadable</span>` : "";
    const nw = c.new ? ` <span class="tag new">${c.new} new</span>` : "";
    return `<tr data-i="${i}" class="${i === S.sel ? "sel" : ""}"><td>${esc(c.name)}</td><td class="num">${c.docs.length}</td>
      <td><span class="bar"><i style="width:${pct}%"></i></span><span class="num">${c.received}/${c.expected}</span></td><td>${st}${ur}${rv}${nw}</td></tr>`;
  }).join("");
  const um = S.data.unmatched.length ? `<p class="note">${S.data.unmatched.length} document(s) matched no client: ${S.data.unmatched.map(esc).join(", ")}. They are in Review.</p>` : "";
  $("#view").innerHTML = `<div class="split"><div><table id="ct"><thead><tr><th>Household</th><th class="num">Docs</th><th>Against last year</th><th>Status</th></tr></thead>
    <tbody>${rows}</tbody></table>${um}</div><div id="cdetail"></div></div>`;
  $("#ct tbody").onclick = (e) => { const tr = e.target.closest("tr"); if (tr) { S.sel = +tr.dataset.i; openClient(); } };
  if (S.client) showClient(S.client); else showClient(cs[S.sel] && cs[S.sel].id, true);
}
function openClient() { const c = S.data.clients[S.sel]; if (c) { S.client = c.id; renderClients(); } }
function showClient(id, preview) {
  const c = S.data.clients.find((x) => x.id === id);
  if (!c) { $("#cdetail").innerHTML = ""; return; }
  const docs = S.data.docs.filter((d) => d.client === id);
  const cl = c.checklist.map((it) => `<tr><td><span class="tag ${({ received: "ok", missing: "miss", new: "new", unreadable: "rev" })[it.status] || ""}">${it.status === "unreadable" ? "here, unreadable" : it.status}</span></td>
     <td class="nw">${esc(it.type)}</td><td>${esc(it.payer)}${it.note ? `<div class="dim small">${esc(it.note)}</div>` : ""}</td><td class="dim">${esc(it.person || "")}</td><td>${esc(it.doc || "")}</td></tr>`).join("");
  const dl = docs.map((d) => `<tr data-doc="${esc(d.id)}"><td>${esc(d.id)}</td><td class="nw">${esc(d.type)}</td><td>${esc(d.payer || "")}</td>
     <td class="num">${money(d.amount)}</td><td>${d.duplicate_of ? `<span class="tag">duplicate of ${esc(d.duplicate_of)}</span>` : d.review ? `<span class="tag rev">${d.review} to review</span>` : `<span class="tag ok">ready</span>`}</td></tr>`).join("");
  $("#cdetail").innerHTML = `<div class="panel"><h2>${esc(c.name)}</h2><div class="meta">${esc(c.address || "")} · ${esc(c.id)}</div>
    <div class="actions"><button id="bx"><kbd>x</kbd> Export intake files</button><button class="ghost" id="bl"><kbd>l</kbd> Letter draft (${c.missing} missing)</button></div>
    <div id="cfiles" class="files"></div>
    <h3>Checklist against last year</h3><table><tbody>${cl || `<tr><td class="dim">No prior-year list for this client.</td></tr>`}</tbody></table>
    <h3>Documents received</h3><table id="cdocs"><tbody>${dl || `<tr><td class="dim">Nothing received yet.</td></tr>`}</tbody></table>
    <div id="cletter"></div>${preview ? `<p class="note">Enter opens this client.</p>` : ""}</div>`;
  $("#bx").onclick = () => exportClient(id);
  $("#bl").onclick = () => letterPreview(id);
  $("#cdocs").onclick = (e) => { const tr = e.target.closest("tr[data-doc]"); if (tr) { S.view = "docs"; S.doc = tr.dataset.doc; S.docPage = 0; location.hash = "#docs"; render(); } };
}
async function exportClient(id) {
  const r = await api(`/api/export/${encodeURIComponent(S.batch)}/${encodeURIComponent(id)}`, { method: "POST", body: "{}" });
  const f = r.files[id];
  $("#cfiles").innerHTML = Object.entries(f).map(([k, v]) => `<a href="/files/${encodeURIComponent(S.batch)}/${encodeURIComponent(v)}">${esc(v)}</a>`).join("");
  toast(`Exported ${Object.keys(f).length} files for ${id}`);
}
async function letterPreview(id) {
  const r = await api(`/api/letter/${encodeURIComponent(S.batch)}/${encodeURIComponent(id)}`);
  $("#cletter").innerHTML = `<h3>Missing-documents letter (draft, never sent)</h3>` +
    (r.missing ? `<pre class="letter">${esc(r.text)}</pre>` : `<p class="dim">Nothing is missing against last year, so no letter is needed.</p>`);
}

// ---------------------------------------------------------------- review
function pageImg(src) {
  if (!S.img[src]) { const im = new Image(); im.src = src; S.img[src] = im; }
  return S.img[src];
}
function renderReview() {
  const q = S.queue;
  if (!q.length) { $("#view").innerHTML = `<div class="done panel"><h2>Review queue is empty</h2><p>Every field is either above the confidence line or checked by a person. Export from <a href="#clients">Clients</a>.</p></div>`; return; }
  S.qi = Math.max(0, Math.min(S.qi, q.length - 1));
  const it = q[S.qi];
  const pg = (it.pages || [])[it.page || 0] || {};
  let side = "";
  if (it.kind === "field") {
    const cands = (it.candidates || []).map((c, i) => `<button class="cand" data-v="${esc(c.value)}"><kbd>Alt+${i + 1}</kbd>${esc(it.fkind === "money" ? money(c.value) : c.value)}</button>`).join("");
    side = `<div class="ftitle">${esc(it.title)}</div>
      <div class="meta">${esc(it.type)} · ${esc(it.client_name || "no client yet")} · ${esc(it.doc)} ${esc(it.file)}</div>
      <input id="val" class="valbox" value="${esc(it.value)}" autocomplete="off" spellcheck="false" aria-label="value">
      <div class="conf">confidence ${(it.conf ?? 0).toFixed(2)} · read as <span class="mono">${esc(it.ocr || "(nothing)")}</span></div>
      ${/^confidence [\d.]+$/.test(it.why || "") ? "" : `<div class="why">${esc(it.why)}</div>`}
      ${cands ? `<div class="dim">Other values on this page</div><div class="cands">${cands}</div>` : ""}
      <div class="actions"><button id="acc"><kbd>Enter</kbd> Accept</button><button class="ghost" id="blank"><kbd>b</kbd> Blank</button><button class="ghost" id="skip"><kbd>s</kbd> Skip</button></div>`;
  } else {
    const opts = (it.options || []).map((o, i) => {
      const id = typeof o === "string" ? o : o.id, nm = typeof o === "string" ? o : `${o.name}`;
      return `<button class="opt ${id === it.value ? "cur" : ""}" data-v="${esc(id)}">${i < 9 ? `<kbd>Alt+${i + 1}</kbd> ` : ""}${esc(nm)}</button>`;
    }).join("");
    side = `<div class="ftitle">${esc(it.title)}</div><div class="meta">${esc(it.doc)} ${esc(it.file)} · read as ${esc(it.type || "")}${it.rn ? " · recipient " + esc(it.rn) : ""}</div>
      <div class="why">${esc(it.why)}</div><div class="opts">${opts}${it.field === "client" ? `<button class="opt" data-v="">Not our client</button>` : ""}</div>
      <div class="actions"><button id="acc"><kbd>Enter</kbd> Keep ${esc(it.value || "as is")}</button><button class="ghost" id="skip"><kbd>s</kbd> Skip</button></div>`;
  }
  $("#view").innerHTML = `<div class="rvhead"><h2>Review</h2><span class="pos">${S.qi + 1} / ${q.length}</span></div>
    <div class="rv"><div><canvas id="crop" class="crop"></canvas><p class="note">Amber: the value read. Dashed: its label. <kbd>z</kbd> whole page.</p></div>
    <div class="panel">${side}<div class="keysline"><kbd>j</kbd>/<kbd>k</kbd> next/previous · <kbd>e</kbd> edit · <kbd>?</kbd> all keys</div></div></div>`;
  drawCrop(it, pg);
  if ($("#acc")) $("#acc").onclick = () => accept();
  if ($("#skip")) $("#skip").onclick = () => { S.qi++; renderReview(); };
  if ($("#blank")) $("#blank").onclick = () => save("");
  document.querySelectorAll(".cand").forEach((b) => (b.onclick = () => save(b.dataset.v)));
  document.querySelectorAll(".opt").forEach((b) => (b.onclick = () => save(b.dataset.v)));
  const v = $("#val");
  if (v) {
    v.onfocus = () => (S.editing = true);
    v.onblur = () => (S.editing = false);
    v.onkeydown = (e) => {
      if (e.key === "Enter") { e.preventDefault(); save(v.value); }
      else if (e.key === "Escape") { v.value = it.value; v.blur(); }
      e.stopPropagation();
    };
  }
}
function drawCrop(it, pg) {
  const cv = $("#crop");
  if (!pg.image) { cv.width = 10; cv.height = 10; return; }
  const im = pageImg(`/pages/${encodeURIComponent(S.batch)}/${encodeURIComponent(pg.image)}`);
  const draw = () => {
    const W = im.naturalWidth, H = im.naturalHeight;
    const boxes = [it.box, it.label].filter(Boolean);
    let x0 = 0, y0 = 0, x1 = W, y1 = H;
    if (!S.zoom && boxes.length && it.kind === "field") {
      x0 = Math.min(...boxes.map((b) => b[0])); y0 = Math.min(...boxes.map((b) => b[1]));
      x1 = Math.max(...boxes.map((b) => b[2])); y1 = Math.max(...boxes.map((b) => b[3]));
      const padx = Math.max(0.16 * W, (x1 - x0) * 0.5), pady = Math.max(0.07 * H, (y1 - y0) * 0.9);
      x0 = Math.max(0, x0 - padx); x1 = Math.min(W, x1 + padx); y0 = Math.max(0, y0 - pady); y1 = Math.min(H, y1 + pady);
    } else if (!S.zoom) { y1 = Math.min(H, W * 0.75); }
    const cw = cv.parentElement.clientWidth || 800, k = cw / (x1 - x0);
    cv.width = cw; cv.height = Math.round((y1 - y0) * k);
    const g = cv.getContext("2d");
    g.drawImage(im, x0, y0, x1 - x0, y1 - y0, 0, 0, cv.width, cv.height);
    if (it.label) { g.setLineDash([6, 4]); g.strokeStyle = "#6b7178"; g.lineWidth = 2;
      g.strokeRect((it.label[0] - x0) * k - 3, (it.label[1] - y0) * k - 3, (it.label[2] - it.label[0]) * k + 6, (it.label[3] - it.label[1]) * k + 6); }
    if (it.box && it.box !== it.label) { g.setLineDash([]); g.strokeStyle = "#c98d2e"; g.lineWidth = 3;
      g.strokeRect((it.box[0] - x0) * k - 4, (it.box[1] - y0) * k - 4, (it.box[2] - it.box[0]) * k + 8, (it.box[3] - it.box[1]) * k + 8); }
  };
  if (im.complete && im.naturalWidth) draw(); else im.onload = draw;
}
async function act(body) {
  return api(`/api/act/${encodeURIComponent(S.batch)}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...body, who: who() }) });
}
async function accept() {
  const it = S.queue[S.qi]; if (!it) return;
  if (it.kind === "field") {
    const v = $("#val") ? $("#val").value : it.value;
    return save(v);
  }
  return save(it.value || "");
}
async function save(value) {
  const it = S.queue[S.qi]; if (!it) return;
  let body;
  if (it.kind === "field") body = { op: String(value) === String(it.value) ? "accept" : "fix", doc: it.doc, field: it.field, value };
  else body = { op: it.field === "type" ? "type" : "client", doc: it.doc, value };
  try { await act(body); } catch (e) { toast("Not saved: " + e.message); return; }
  toast(body.op === "fix" ? `Corrected ${it.title}` : `Accepted ${it.title}`);
  const keep = S.qi;
  S.data = await api(`/api/batch/${encodeURIComponent(S.batch)}`);
  S.queue = await api(`/api/queue/${encodeURIComponent(S.batch)}`);
  S.qi = Math.min(keep, S.queue.length - 1);
  render();
}

// ---------------------------------------------------------------- documents
function renderDocs() {
  if (S.doc) return renderDoc();
  const ds = S.data.docs;
  const cn = Object.fromEntries(S.data.clients.map((c) => [c.id, c.name]));
  const rows = ds.map((d, i) => `<tr data-i="${i}" class="${i === S.sel ? "sel" : ""}"><td>${esc(d.id)}</td><td class="dim">${esc(d.file)}</td>
    <td>${esc(d.type || "unreadable")}</td><td class="num">${(d.type_conf ?? 0).toFixed(2)}</td><td>${esc(cn[d.client] || "")}${d.client ? "" : `<span class="tag rev">no client</span>`}</td>
    <td>${esc(d.payer || "")}</td><td class="num">${money(d.amount)}</td><td class="dim">${esc(d.source || "")}</td>
    <td>${d.error ? `<span class="tag rev">${esc(d.error)}</span>` : d.duplicate_of ? `<span class="tag">dup of ${esc(d.duplicate_of)}</span>` : d.review ? `<span class="tag rev">${d.review}</span>` : `<span class="tag ok">ready</span>`}</td></tr>`).join("");
  $("#view").innerHTML = `<table id="dt"><thead><tr><th>Doc</th><th>File</th><th>Form</th><th class="num">Sure</th><th>Client</th><th>Payer</th><th class="num">Key amount</th><th>Read from</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>
    ${S.data.skipped.length ? `<p class="note">Skipped (not a PDF or image): ${S.data.skipped.map((s) => esc(s.file)).join(", ")}</p>` : ""}`;
  $("#dt tbody").onclick = (e) => { const tr = e.target.closest("tr"); if (tr) { S.sel = +tr.dataset.i; S.doc = ds[S.sel].id; S.docPage = 0; render(); } };
}
async function renderDoc() {
  const r = await api(`/api/doc/${encodeURIComponent(S.batch)}/${encodeURIComponent(S.doc)}`);
  const d = r.doc, pg = (d.pages || [])[S.docPage] || {};
  const meta = Object.fromEntries(r.fields.map((f) => [f.id, f]));
  const rows = Object.entries(d.fields || {}).map(([k, f]) => {
    const m = meta[k] || { title: k, kind: "" };
    const st = f.status === "corrected" ? `<span class="tag new">corrected</span>` : f.status === "accepted" ? `<span class="tag ok">checked</span>` : f.status === "review" ? `<span class="tag rev">review</span>` : `<span class="tag ok">auto</span>`;
    return `<tr><td>${esc(m.title)}${m.box ? ` <span class="dim">(${esc(m.box)})</span>` : ""}</td><td class="${m.kind === "money" ? "num" : ""}">${esc(m.kind === "money" ? money(f.value) : f.value)}</td><td class="num">${(f.conf ?? 0).toFixed(2)}</td><td>${st}</td></tr>`;
  }).join("");
  const ovs = Object.values(d.fields || {}).filter((f) => f.box && (f.page || 0) === S.docPage).map((f) => {
    const cls = f.status === "review" ? "review" : f.status === "corrected" ? "fixed" : "";
    const b = f.box; return `<div class="ov ${cls}" style="left:${100 * b[0] / pg.w}%;top:${100 * b[1] / pg.h}%;width:${100 * (b[2] - b[0]) / pg.w}%;height:${100 * (b[3] - b[1]) / pg.h}%"></div>`;
  }).join("");
  const checks = (d.checks_failed || []).map((c) => `<li>${esc(c.rule)}</li>`).join("");
  $("#view").innerHTML = `<div class="split"><div>${pg.image ? `<div class="pagewrap"><img alt="page ${S.docPage + 1}" src="/pages/${encodeURIComponent(S.batch)}/${encodeURIComponent(pg.image)}">${ovs}</div>` : `<p class="empty">${esc(d.error || "No page image")}</p>`}
    <p class="note">Page ${S.docPage + 1} of ${(d.pages || []).length} · read from ${esc(pg.source || "")}${pg.skew ? ` · straightened ${pg.skew}°` : ""} · <kbd>[</kbd> <kbd>]</kbd> pages · <kbd>Esc</kbd> back</p></div>
    <div class="panel"><h2>${esc(d.id)} · ${esc(d.type || "")}</h2><div class="meta">${esc(d.file)} · form ${(d.type_conf ?? 0).toFixed(2)} sure · ${esc(d.person || "no client")} (${esc(d.client_why || "")})</div>
    ${d.duplicate_of ? `<p class="why">Looks like a second copy of ${esc(d.duplicate_of)}${d.duplicate_why ? ` (${esc(d.duplicate_why)})` : ""}; left out of totals. <kbd>n</kbd> not a copy.</p>` : ""}
    ${checks ? `<h3>Checks that failed</h3><ul class="why">${checks}</ul>` : ""}
    <table class="ftable"><thead><tr><th>Field</th><th>Value</th><th class="num">Conf.</th><th></th></tr></thead><tbody>${rows || `<tr><td class="dim">No fields: ${esc(d.type)} is filed as a supporting document.</td></tr>`}</tbody></table></div></div>`;
}

// ---------------------------------------------------------------- hours
function renderHours() {
  const h = S.data.hours, m = S.data.measured;
  const cn = Object.fromEntries(S.data.clients.map((c) => [c.id, c.name]));
  const rows = Object.entries(h.per_client).filter(([k]) => k !== "_unmatched").map(([k, e]) => `<tr><td>${esc(cn[k] || k)}</td><td class="num">${e.docs}</td><td class="num">${(+e.before).toFixed(1)}</td><td class="num">${(+e.after).toFixed(1)}</td><td class="num">${(+e.saved).toFixed(1)}</td></tr>`).join("");
  const season = +(localStorage.getItem("ti-season") || 250);
  const sh = (h.per_client_avg_min * season / 60).toFixed(0), sd = Math.round(h.per_client_avg_min * season / 60 * h.hourly_cost);
  $("#view").innerHTML = `<div class="hgrid">
    <div class="panel"><h2>This batch</h2><p><span class="big">${h.saved_hours} h</span> saved, estimated</p>
      <p>${h.before_hours} h by hand today → ${h.after_hours} h with the desk, for ${h.docs} documents and ${h.clients} clients.
      At $${h.hourly_cost}/h that is about $${h.saved_dollars.toLocaleString()}.</p>
      <p class="note">Minutes per form, sorting, checklist and letter are assumptions in config/intake.toml until the pilot measures them.</p></div>
    <div class="panel"><h2>A whole season</h2><p><label>Clients this season <input id="season" type="number" min="1" value="${season}" style="width:6rem"></label></p>
      <p><span class="big">${sh} h</span> · about $${sd.toLocaleString()} of staff time</p>
      <p class="note">${h.per_client_avg_min} minutes saved per client, scaled. The $1,500 pilot measures the real number on 30 days of your documents.</p></div>
    <div class="panel"><h2>Measured review</h2><p><span class="big">${m.review_minutes} min</span> over ${m.actions} review actions${m.per_action_sec ? ` (${m.per_action_sec} s each)` : ""}.</p>
      <p class="note">From the action log: the gap between one reviewer's actions, each capped at 5 minutes, as Pilot Tracker measures it.</p></div></div>
    <h3>Per household (minutes)</h3><table><thead><tr><th>Household</th><th class="num">Docs</th><th class="num">By hand</th><th class="num">With desk</th><th class="num">Saved</th></tr></thead><tbody>${rows}</tbody></table>`;
  $("#season").onchange = (e) => { localStorage.setItem("ti-season", e.target.value); renderHours(); };
}

// ---------------------------------------------------------------- keys
document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") { if (e.key === "Escape") e.target.blur(); return; }
  if (e.ctrlKey || e.metaKey) return;
  const k = e.key;
  if (k === "?") { $("#help").hidden = !$("#help").hidden; return; }
  if (k === "Escape") { if (!$("#help").hidden) { $("#help").hidden = true; return; }
    if (S.view === "docs" && S.doc) { S.doc = null; render(); return; } if (S.view === "clients" && S.client) { S.client = null; render(); return; } }
  if (S.view === "review" && e.altKey && /^[1-9]$/.test(k)) {
    const it = S.queue[S.qi]; e.preventDefault();
    if (it && it.kind === "field" && it.candidates && it.candidates[+k - 1]) save(it.candidates[+k - 1].value);
    else if (it && it.options && it.options[+k - 1]) { const o = it.options[+k - 1]; save(typeof o === "string" ? o : o.id); }
    return;
  }
  if (!e.altKey && /^[1-4]$/.test(k)) { setView(["clients", "review", "docs", "hours"][+k - 1]); return; }
  if (S.view === "clients") {
    const n = S.data.clients.length;
    if (k === "j" || k === "ArrowDown") { S.sel = Math.min(n - 1, S.sel + 1); S.client = null; renderClients(); }
    else if (k === "k" || k === "ArrowUp") { S.sel = Math.max(0, S.sel - 1); S.client = null; renderClients(); }
    else if (k === "Enter") openClient();
    else if (k === "x") { const c = S.data.clients[S.sel]; if (c) exportClient(c.id); }
    else if (k === "l") { const c = S.data.clients[S.sel]; if (c) letterPreview(c.id); }
  } else if (S.view === "review") {
    if (k === "j" || k === "ArrowDown" || k === "s") { S.qi = Math.min(S.queue.length - 1, S.qi + 1); renderReview(); }
    else if (k === "k" || k === "ArrowUp") { S.qi = Math.max(0, S.qi - 1); renderReview(); }
    else if (k === "Enter") { e.preventDefault(); accept(); }
    else if (k === "e" && $("#val")) { e.preventDefault(); $("#val").focus(); $("#val").select(); }
    else if (k === "b" && $("#val")) save("");
    else if (k === "z") { S.zoom = !S.zoom; renderReview(); }
  } else if (S.view === "docs") {
    const n = S.data.docs.length;
    if (S.doc) {
      if (k === "]") { S.docPage++; renderDoc().catch(() => { S.docPage--; }); }
      else if (k === "[") { S.docPage = Math.max(0, S.docPage - 1); renderDoc(); }
      else if (k === "n" && S.data.docs[S.sel] && S.data.docs[S.sel].duplicate_of) {
        act({ op: "not_duplicate", doc: S.doc }).then(async () => { toast("Marked as not a copy"); await load(); renderDoc(); }).catch((x) => toast(x.message));
      }
      else if (k === "j") { S.sel = Math.min(n - 1, S.sel + 1); S.doc = S.data.docs[S.sel].id; S.docPage = 0; renderDoc(); }
      else if (k === "k") { S.sel = Math.max(0, S.sel - 1); S.doc = S.data.docs[S.sel].id; S.docPage = 0; renderDoc(); }
    } else {
      if (k === "j" || k === "ArrowDown") { S.sel = Math.min(n - 1, S.sel + 1); renderDocs(); }
      else if (k === "k" || k === "ArrowUp") { S.sel = Math.max(0, S.sel - 1); renderDocs(); }
      else if (k === "Enter") { S.doc = S.data.docs[S.sel].id; S.docPage = 0; render(); }
    }
  }
});
document.querySelectorAll("#tabs a").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); setView(a.getAttribute("href").slice(1)); }));
boot().catch((e) => { $("#view").innerHTML = `<p class="empty">Could not load: ${esc(e.message)}</p>`; });
