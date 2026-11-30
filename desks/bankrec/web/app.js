// Bank Rec Desk web UI. Keyboard first; everything goes to the local API on 127.0.0.1. Drafts only.
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const money = c => c == null ? "" : (c < 0 ? "−" : "") + "$" + (Math.abs(c) / 100).toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const FLAG = {possible_personal: "possible personal", mixed_account: "mixed-use card", duplicate: "possible duplicate",
  out_of_range: "out of range", unmatched: "unmatched", unmatched_transfer: "transfer, no other side", transfer_check: "check transfer",
  large: "large", memory_conflict: "memory disagrees", sign: "unusual sign", has_twin: "has a twin",
  statement_unread: "statement not fully read", cut_name: "name cut short", out_of_period: "outside the period",
  direction: "direction disagrees", sign_unverified: "sign unproven", no_payee: "no payee named", zero: "zero amount", recovered: "amount recovered", typo_name: "name off by a letter"};
const S = {batch: localStorage.getItem("br-batch") || "", st: null, tab: "queue", sel: 0, filter: "all", q: ""};

async function api(path, body) {
  const r = await fetch(path, body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
function toast(msg, err) {
  const t = $("#toast"); t.textContent = msg; t.className = "show" + (err ? " err" : "");
  clearTimeout(toast.h); toast.h = setTimeout(() => t.className = "", 2600);
}
const chartName = code => { const a = S.st.chart.find(a => a.code === code); return a ? a.name : "?"; };
const label = code => code ? `${code} ${chartName(code)}` : "split";
const acct = id => (S.st.client.accounts.find(a => a.id === id) || {name: id}).name;
const tx = id => S.st.txns.find(t => t.id === id);
const queue = () => S.st.txns.filter(t => t.status === "review" || t._justDone);

async function loadBatches() {
  const bs = await api("/api/batches");
  const sel = $("#batch");
  sel.innerHTML = bs.map(b => `<option value="${esc(b.batch)}">${esc(b.batch)} · ${esc(b.client)} (${b.review_left} to review)</option>`).join("");
  if (!bs.length) { $("#main").innerHTML = `<div class="empty">No batches yet. Run <kbd>./br demo</kbd> or <kbd>./br run</kbd>.</div>`; $("#summary").textContent = ""; return; }
  if (!bs.find(b => b.batch === S.batch)) S.batch = bs[0].batch;
  sel.value = S.batch;
  await loadBatch();
}
async function loadBatch() {
  S.st = await api(`/api/batch/${encodeURIComponent(S.batch)}`);
  localStorage.setItem("br-batch", S.batch);
  render();
}
function setState(st) {
  const keep = new Set(S.st.txns.filter(t => t._justDone).map(t => t.id));
  S.st = st; S.st.txns.forEach(t => { if (keep.has(t.id) && t.status !== "review") t._justDone = true; });
  render();
}

function summary() {
  const st = S.st, tm = st.time, c = st.client;
  const ties = st.statements.filter(s => s.tie.status === "ties").length;
  const nobal = st.statements.filter(s => s.tie.status === "no_balances").length;
  const bad = st.statements.length - ties - nobal;
  const tieText = bad ? `<span class="warn">${bad} statement${bad > 1 ? "s" : ""} do not tie</span>` :
    `${ties} of ${ties} statements with balances tie` + (nobal ? ` (${nobal} without balances)` : "");
  $("#summary").innerHTML = `<b>${esc(c.name)}</b> · ${esc(c.period[0])} to ${esc(c.period[1])} · ${st.txns.length} lines from ${st.statements.length} statements ·
    <b>${tm.auto}</b> coded automatically · <b>${st.progress.review_left}</b> left to review · ${tieText} ·
    <span class="saved">about ${Math.round(tm.saved_min)} min saved</span> <span class="dim">(${Math.round(tm.manual_min)} by hand vs ${Math.round(tm.desk_min)} here; minutes in config/rules.toml)</span>`;
  $("#draft").textContent = st.draft_label || "";
  $("#c-queue").textContent = st.progress.review_left || "";
  $("#c-xfer").textContent = st.pairs.length || "";
  $("#c-dup").textContent = st.txns.filter(t => t.dup_of).length || "";
  document.querySelectorAll("#tabs a").forEach(a => a.classList.toggle("on", a.dataset.tab === S.tab));
}

function tags(t) {
  const out = [];
  if (t.status === "auto") out.push(`<span class="tag ok">auto</span>`);
  if (t.status === "done") out.push(`<span class="tag ok">${esc((t.final || {}).mark || "done")}</span>`);
  for (const k of Object.keys(t.flags || {})) if (k !== "has_twin" || t.status !== "auto") out.push(`<span class="tag ${k === "has_twin" ? "info" : "rev"}">${esc(FLAG[k] || k)}</span>`);
  return out.join("");
}

function render() {
  if (!S.st) return;
  summary();
  const m = $("#main");
  if (S.tab === "queue") m.innerHTML = viewQueue();
  else if (S.tab === "all") m.innerHTML = viewAll();
  else if (S.tab === "transfers") m.innerHTML = viewTransfers();
  else if (S.tab === "dups") m.innerHTML = viewDups();
  else if (S.tab === "tie") m.innerHTML = viewTie();
  else m.innerHTML = viewPacket();
  const s = document.querySelector(".item.sel, tr.sel");
  if (s) s.scrollIntoView({block: "nearest"});
}

function viewQueue() {
  const q = queue();
  if (!q.length) return `<div class="empty">Nothing left to review. <kbd>6</kbd> Packet to export the reconciliation packet.</div>`;
  S.sel = Math.max(0, Math.min(S.sel, q.length - 1));
  const t = q[S.sel];
  const list = q.map((x, i) => `<div class="item ${i === S.sel ? "sel" : ""} ${x.status !== "review" ? "done" : ""}" data-i="${i}">
     <span class="d">${esc(x.desc)}</span><span class="a num">${money(x.amount)}</span>
     <span class="m">${esc(x.date)} · ${esc(acct(x.account))} · ${tags(x)}</span></div>`).join("");
  return `<div class="split"><div class="list" id="qlist">${list}</div><div class="detail">${detail(t)}</div></div>`;
}

function detail(t) {
  const f = t.flags || {};
  const fl = Object.entries(f).map(([k, v]) => `<li class="${k === "has_twin" ? "info" : ""}"><b>${esc(FLAG[k] || k)}:</b> ${esc(v)}</li>`).join("");
  const twin = t.dup_of ? tx(t.dup_of) : null;
  const pair = t.pair ? tx(t.pair) : null;
  const other = twin || pair;
  const fin = t.final ? `<div class="sugg"><span class="dim">Decision:</span> <b>${esc(t.final.mark)}</b> ${t.final.splits ? t.final.splits.map(s => `${esc(label(s.code))} ${money(s.amount)}`).join(" + ") : esc(label(t.final.code))} <span class="dim">· <kbd>o</kbd> reopen</span></div>` : "";
  return `<div class="amt num ${t.amount > 0 ? "pos" : "neg"}">${money(t.amount)}</div>
    <h2>${esc(t.desc)}</h2>
    <div class="kv"><span class="k">Date</span><span>${esc(t.date)}</span><span class="k">Account</span><span>${esc(acct(t.account))}</span>
      ${t.memo ? `<span class="k">Memo</span><span>${esc(t.memo)}</span>` : ""}
      ${t.checknum ? `<span class="k">Check</span><span>#${esc(t.checknum)}</span>` : ""}
      <span class="k">From</span><span class="mono">${esc(t.source)} line ${esc(t.line)}</span><span class="k">Line</span><span class="mono">${esc(t.id)}</span></div>
    ${t.why_held && t.status==="review" ? `<div class="why">${esc(t.why_held)}</div>` : ""}
    <div class="sugg"><span class="dim">Suggested:</span> <b>${esc(label(t.sugg.code))}</b><div class="dim">${esc(t.sugg.why)}</div></div>
    ${fin}
    ${fl ? `<ul class="flags">${fl}</ul>` : ""}
    ${other ? `<div class="twin"><span class="dim">${twin ? "Possible twin" : "Other side of the transfer"}:</span> ${esc(other.id)} · ${esc(other.date)} · ${esc(acct(other.account))} · ${esc(other.desc)} · <span class="num">${money(other.amount)}</span> <span class="dim">(${esc(other.source)})</span></div>` : ""}
    <div class="keys"><span><kbd>Enter</kbd> confirm</span><span><kbd>r</kbd> recode</span><span><kbd>s</kbd> split</span><span><kbd>t</kbd> transfer</span>
      <span><kbd>p</kbd> personal</span><span><kbd>d</kbd> duplicate</span><span><kbd>n</kbd> not a duplicate</span><span><kbd>a</kbd> ask client</span>
      <span><kbd>A</kbd> confirm all like this</span><span><kbd>u</kbd> undo</span><span><kbd>j</kbd>/<kbd>k</kbd> move</span><span><kbd>?</kbd> help</span></div>`;
}

function viewAll() {
  const q = S.q.toLowerCase();
  const rows = S.st.txns.filter(t => (S.filter === "all" || (S.filter === "auto" ? t.status === "auto" : S.filter === "review" ? t.status === "review" : S.filter === "done" ? t.status === "done" : Object.keys(t.flags || {}).length))
    && (!q || (t.desc + " " + t.id + " " + t.sugg.code + " " + chartName((t.final || {}).code || t.sugg.code)).toLowerCase().includes(q)));
  S.sel = Math.max(0, Math.min(S.sel, rows.length - 1));
  return `<div class="filters"><span class="dim">Show</span>${["all", "auto", "review", "done", "flagged"].map(f => `<button data-filter="${f}" class="${S.filter === f ? "primary" : ""}">${f}</button>`).join("")}
    <input id="q" placeholder="/ search payee, code, account" value="${esc(S.q)}"> <span class="dim">${rows.length} lines · <kbd>Enter</kbd> open in queue view</span></div>
    <div class="scroll"><table><thead><tr><th>Line</th><th>Date</th><th>Account</th><th>Description</th><th class="num">Amount</th><th>Code</th><th>Status</th></tr></thead><tbody>
    ${rows.map((t, i) => `<tr class="${i === S.sel ? "sel" : ""}" data-id="${t.id}" data-i="${i}"><td class="mono">${t.id}</td><td>${t.date}</td><td>${esc(acct(t.account))}</td><td>${esc(t.desc)}</td>
      <td class="num">${money(t.amount)}</td><td>${esc(label(t.final ? t.final.code : t.sugg.code))}</td><td>${tags(t)}</td></tr>`).join("")}</tbody></table></div>`;
}

function viewTransfers() {
  const ps = S.st.pairs;
  if (!ps.length) return `<div class="empty">No transfers between this client's accounts were found.</div>`;
  return `<p class="dim">Opposite amounts on two of the client's accounts within a few days. Posted once in the GL, from the money-out side. Automatic only when both lines say transfer or card payment.</p>
    <div class="scroll"><table><thead><tr><th>Out</th><th>From</th><th class="num">Amount</th><th>In</th><th>To</th><th>Days</th><th>How</th></tr></thead><tbody>
    ${ps.map(p => { const a = tx(p.out), b = tx(p.in); return `<tr><td class="mono">${a.id}<br><span class="dim">${a.date}</span></td><td>${esc(acct(a.account))}<br><span class="dim">${esc(a.desc)}</span></td>
      <td class="num">${money(-a.amount)}</td><td class="mono">${b.id}<br><span class="dim">${b.date}</span></td><td>${esc(acct(b.account))}<br><span class="dim">${esc(b.desc)}</span></td><td>${p.gap}</td>
      <td>${p.auto ? '<span class="tag ok">automatic</span>' : '<span class="tag rev">review</span>'}</td></tr>`; }).join("")}</tbody></table></div>`;
}

function viewDups() {
  const ds = S.st.txns.filter(t => t.dup_of);
  if (!ds.length) return `<div class="empty">No possible duplicates.</div>`;
  return `<p class="dim">Nothing is deleted. A possible duplicate stays out of the GL until you mark it a duplicate (<kbd>d</kbd>) or not (<kbd>n</kbd>) in the queue.</p>
    <div class="scroll"><table><thead><tr><th>Line</th><th>Twin</th><th>Description</th><th class="num">Amount</th><th>Why</th><th>Decision</th></tr></thead><tbody>
    ${ds.map(t => { const w = tx(t.dup_of); return `<tr data-id="${t.id}"><td class="mono">${t.id}<br><span class="dim">${t.date} · ${esc(t.source)}</span></td><td class="mono">${w.id}<br><span class="dim">${w.date} · ${esc(w.source)}</span></td>
      <td>${esc(t.desc)}</td><td class="num">${money(t.amount)}</td><td>${esc((t.flags || {}).duplicate || "cleared")}</td>
      <td>${t.final ? `<span class="tag ok">${esc(t.final.mark)}</span>` : t.dup_cleared ? '<span class="tag ok">not a duplicate</span>' : '<span class="tag rev">waiting</span>'}</td></tr>`; }).join("")}</tbody></table></div>`;
}

function viewTie() {
  const st = S.st;
  const rows = st.statements.map(s => { const t = s.tie;
    const res = t.status === "ties" ? '<span class="tag ok">ties</span>' : t.status === "off" ? `<span class="tag rev">off by ${money(t.diff)}</span>` : '<span class="tag hold">no balances</span>';
    return `<tr><td>${esc(s.file)}</td><td>${esc(acct(s.account))}</td><td>${esc(s.format)}</td><td class="num">${s.rows}</td><td class="num">${money(t.begin)}</td><td class="num">${money(t.activity)}</td>
      <td class="num">${money(t.end)}</td><td>${res}</td><td class="dim">${esc((t.how || []).join("; "))}${s.notes && s.notes.length ? " · " + esc(s.notes.join("; ")) : ""}</td></tr>`; }).join("");
  const probs = st.problems.map(p => `<li><b>${esc(p.file)}</b>: ${esc(p.problem)}</li>`).join("");
  return `<p class="dim">Each statement on its own: beginning balance plus activity must equal the ending balance (a card: owed plus charges minus payments).</p>
    <div class="scroll"><table><thead><tr><th>Statement file</th><th>Account</th><th>Format</th><th class="num">Lines</th><th class="num">Beginning</th><th class="num">Activity</th><th class="num">Ending</th><th>Result</th><th>How</th></tr></thead><tbody>${rows}</tbody></table></div>
    ${probs ? `<h3>Files not read</h3><ul class="flags">${probs}</ul>` : ""}`;
}

function viewPacket() {
  const ex = S.st.exported || {};
  const held = S.st.txns.filter(t => t.status === "review" || (t.final || {}).mark === "duplicate").length;
  const files = ["xlsx", "pdf", "gl"].filter(k => ex[k]).map(k => `<li><a href="/api/batch/${encodeURIComponent(S.batch)}/file/${encodeURIComponent(ex[k])}">${esc(ex[k])}</a></li>`).join("");
  const tm = S.st.time;
  return `<div class="cards">
    <div class="card"><div class="big">${S.st.txns.length - held}</div><div class="s">lines go into the GL</div></div>
    <div class="card"><div class="big">${held}</div><div class="s">held out (waiting for review, or marked duplicate)</div></div>
    <div class="card"><div class="big">${Math.round(tm.saved_min)} min</div><div class="s">estimated time saved (${Math.round(tm.manual_min)} by hand, ${Math.round(tm.desk_min)} here)</div></div></div>
    <p>The packet is <b>&lt;client&gt;_&lt;month&gt;_Rec.xlsx</b> (summary, tie-out, every line, held items, transfers, duplicates, variance, GL), a PDF summary and a clean GL CSV (balanced journal lines). <b>Drafts only:</b> nothing is posted, filed or sent to a bank or tax agency.</p>
    <p><button class="primary" id="exp"><kbd>e</kbd> Export packet</button></p>
    ${files ? `<h3>Last export</h3><ul>${files}</ul><p class="dim">${ex.lines} GL lines; debits ${money(ex.debits)} = credits ${money(ex.credits)}; ${ex.held ? ex.held.length : 0} lines held for review.</p>` : ""}`;
}

// ---------------------------------------------------------------- actions
async function act(action, extra = {}) {
  const q = queue(); const t = q[S.sel];
  if (!t) return;
  try {
    const r = await api(`/api/batch/${encodeURIComponent(S.batch)}/act`, {txn: t.id, action, ...extra});
    r.state.txns.forEach(x => { if (r.applied.includes(x.id)) x._justDone = true; });
    setState(r.state);
    toast(`${r.applied.length > 1 ? r.applied.length + " lines" : t.id}: ${action.replace("_", " ")}`);
    const q2 = queue(); const nxt = q2.findIndex((x, i) => i > S.sel && x.status === "review");
    if (nxt >= 0) S.sel = nxt;
    render();
  } catch (e) { toast(e.message, true); }
}
async function undo() {
  try { const r = await api(`/api/batch/${encodeURIComponent(S.batch)}/undo`, {}); setState(r.state); toast(`undid ${r.txn}`); } catch (e) { toast(e.message, true); }
}
async function doExport() {
  try { toast("exporting…"); const r = await api(`/api/batch/${encodeURIComponent(S.batch)}/export`, {}); S.st = r.state; S.tab = "packet"; render(); toast("packet written: " + r.files.join(", ")); }
  catch (e) { toast(e.message, true); }
}

function picker(title, onPick, filterFn) {
  const d = $("#dlg"); let sel = 0, list = [];
  d.innerHTML = `<h3>${esc(title)}</h3><input id="pq" placeholder="type a code or name" style="width:100%"><div class="pick" id="pl"></div><p class="dim"><kbd>↑</kbd><kbd>↓</kbd> move · <kbd>Enter</kbd> pick · <kbd>Esc</kbd> cancel</p>`;
  const draw = () => { const q = $("#pq").value.toLowerCase();
    list = S.st.chart.filter(a => (!filterFn || filterFn(a)) && (a.code + " " + a.name + " " + (a.role || "")).toLowerCase().includes(q));
    sel = Math.min(sel, Math.max(0, list.length - 1));
    $("#pl").innerHTML = list.map((a, i) => `<div class="${i === sel ? "sel" : ""}" data-i="${i}"><span class="mono">${esc(a.code)}</span> ${esc(a.name)} <span class="dim">${esc(a.type)}</span></div>`).join("");
    const s = $("#pl .sel"); if (s) s.scrollIntoView({block: "nearest"}); };
  d.onkeydown = e => { if (e.key === "ArrowDown") { sel++; draw(); e.preventDefault(); } else if (e.key === "ArrowUp") { sel = Math.max(0, sel - 1); draw(); e.preventDefault(); }
    else if (e.key === "Enter" && list[sel]) { d.close(); onPick(list[sel].code); e.preventDefault(); } e.stopPropagation(); };
  $("#pq", d).oninput = () => { sel = 0; draw(); };
  d.onclick = e => { const it = e.target.closest("[data-i]"); if (it) { d.close(); onPick(list[+it.dataset.i].code); } };
  d.showModal(); draw(); $("#pq").focus();
}

function splitDialog(t) {
  const d = $("#dlg"); const total = Math.abs(t.amount);
  const opts = S.st.chart.map(a => `<option value="${a.code}">${esc(a.code)} ${esc(a.name)}</option>`).join("");
  d.innerHTML = `<h3>Split ${esc(t.id)} · ${money(t.amount)}</h3><div id="rows"></div>
    <p><button id="add">+ line</button> <span id="left" class="dim"></span></p>
    <p><button class="primary" id="ok">Save split</button> <button id="cancel">Cancel</button></p>`;
  const addRow = (code, amt) => { const r = document.createElement("div"); r.className = "srow";
    r.innerHTML = `<select>${opts}</select><input class="num" inputmode="decimal" placeholder="0.00">`;
    $("select", r).value = code; if (amt != null) $("input", r).value = (amt / 100).toFixed(2); $("#rows", d).appendChild(r); upd(); };
  const vals = () => [...d.querySelectorAll(".srow")].map(r => ({code: $("select", r).value, amount: Math.round(parseFloat($("input", r).value || "0") * 100)}));
  const upd = () => { const left = total - vals().reduce((s, v) => s + v.amount, 0); $("#left", d).textContent = left ? `${money(left)} left to place` : "adds up"; };
  d.oninput = upd;
  addRow(t.sugg.code, null); addRow(t.sugg.code, null);
  $("#add", d).onclick = () => addRow(t.sugg.code, null);
  $("#cancel", d).onclick = () => d.close();
  $("#ok", d).onclick = () => { const v = vals().filter(x => x.amount > 0); d.close(); act("split", {splits: v}); };
  d.onkeydown = e => e.stopPropagation();
  d.showModal(); $("input", d).focus();
}

function help() {
  const d = $("#dlg");
  d.innerHTML = `<h3>Keys</h3><div class="help">
   <kbd>1</kbd>–<kbd>6</kbd><span>Queue, All, Transfers, Duplicates, Tie-out, Packet</span>
   <span><kbd>j</kbd> <kbd>k</kbd></span><span>next / previous line</span>
   <kbd>Enter</kbd><span>confirm the suggested code (also <kbd>c</kbd>)</span>
   <kbd>A</kbd><span>confirm this and every waiting line with the same payee</span>
   <kbd>r</kbd><span>recode: pick another account from the chart</span>
   <kbd>s</kbd><span>split across accounts (lines must add up)</span>
   <kbd>t</kbd><span>transfer to/from one of the client's accounts</span>
   <kbd>p</kbd><span>personal: owner draw (or owner contribution for money in)</span>
   <kbd>d</kbd> <kbd>n</kbd><span>duplicate (kept, out of the GL) / not a duplicate</span>
   <kbd>a</kbd><span>ask the client (codes to Ask My Accountant, listed in the packet)</span>
   <kbd>o</kbd><span>reopen a decided line</span>
   <kbd>u</kbd><span>undo the last action</span>
   <kbd>/</kbd><span>search (All view)</span>
   <kbd>e</kbd><span>export the packet</span></div>
   <p class="dim">Codes you confirm teach this client's payee memory for next month. Drafts only; not Boyd-signed; not tax, accounting or legal advice.</p>`;
  d.onkeydown = e => { if (e.key === "Escape" || e.key === "?") d.close(); e.stopPropagation(); };
  d.showModal();
}

document.addEventListener("keydown", e => {
  if ($("#dlg").open) return;
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") { if (e.key === "Escape") e.target.blur(); if (e.key === "Enter" && e.target.id === "q") e.target.blur(); return; }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key;
  const tabs = {"1": "queue", "2": "all", "3": "transfers", "4": "dups", "5": "tie", "6": "packet"};
  if (tabs[k]) { S.tab = tabs[k]; S.sel = 0; render(); return; }
  if (k === "?") return help();
  if (k === "e") return doExport();
  if (k === "u") return undo();
  if (S.tab === "all") {
    if (k === "j" || k === "ArrowDown") { S.sel++; render(); e.preventDefault(); }
    else if (k === "k" || k === "ArrowUp") { S.sel = Math.max(0, S.sel - 1); render(); e.preventDefault(); }
    else if (k === "/") { e.preventDefault(); $("#q").focus(); }
    else if (k === "Enter") { const r = document.querySelector("tr.sel"); if (r) { const i = queue().findIndex(t => t.id === r.dataset.id); if (i >= 0) { S.tab = "queue"; S.sel = i; render(); } else toast(r.dataset.id + " is not waiting for review"); } }
    return;
  }
  if (S.tab !== "queue") return;
  const t = queue()[S.sel];
  if (k === "j" || k === "ArrowDown") { S.sel++; render(); e.preventDefault(); }
  else if (k === "k" || k === "ArrowUp") { S.sel = Math.max(0, S.sel - 1); render(); e.preventDefault(); }
  else if (!t) return;
  else if (k === "Enter" || k === "c") act("confirm");
  else if (k === "A") act("confirm", {similar: true});
  else if (k === "r") { e.preventDefault(); picker(`Recode ${t.id}`, code => act("recode", {code})); }
  else if (k === "s") { e.preventDefault(); splitDialog(t); }
  else if (k === "t") { e.preventDefault(); if (t.pair) act("transfer"); else picker(`Transfer ${t.id}: other account`, code => act("transfer", {code}), a => ["asset", "liability", "equity"].includes(a.type)); }
  else if (k === "p") act("personal");
  else if (k === "d") act("duplicate");
  else if (k === "n") act("not_duplicate");
  else if (k === "a") act("ask");
  else if (k === "o") act("reopen");
});
document.addEventListener("click", e => {
  const tab = e.target.closest("#tabs a"); if (tab) { S.tab = tab.dataset.tab; S.sel = 0; render(); return; }
  const it = e.target.closest(".item"); if (it) { S.sel = +it.dataset.i; render(); return; }
  const f = e.target.closest("[data-filter]"); if (f) { S.filter = f.dataset.filter; S.sel = 0; render(); return; }
  if (e.target.id === "exp") doExport();
  const tr = e.target.closest("tr[data-i]"); if (tr) { S.sel = +tr.dataset.i; render(); }
});
document.addEventListener("input", e => { if (e.target.id === "q") { S.q = e.target.value; S.sel = 0; const pos = e.target.selectionStart; render(); const q = $("#q"); q.focus(); q.setSelectionRange(pos, pos); } });
$("#batch").addEventListener("change", e => { S.batch = e.target.value; S.sel = 0; loadBatch(); });
loadBatches().catch(e => { $("#main").innerHTML = `<div class="empty">${esc(e.message)}</div>`; });
