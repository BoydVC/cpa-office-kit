/* Guided demo for the CPA Office Kit. Invented office only. Not Boyd-signed. */
(function(){
const $ = (s, el=document) => el.querySelector(s);
const esc = s => String(s==null?"":s).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const STEPS = [
  {id:"pile",    title:"The pile",              sub:"Monday morning at the front desk"},
  {id:"client",  title:"Enter the client once", sub:"One record, three desks"},
  {id:"run",     title:"Run the desks",         sub:"Tax Intake · 1099 Desk · Bank Rec"},
  {id:"review",  title:"Review queue",          sub:"Only what needs a person"},
  {id:"packet",  title:"Drafts packet",         sub:"Organized folders, ready to review"},
  {id:"secure",  title:"Nothing leaves",        sub:"Runs on a box in your office"},
];
const T = {step:0, flow:null, sec:null, busy:false, lanes:null, typed:false, filter:"all", sel:0, added:null, t0:null, tick:null, err:""};
window.Tour = T;

async function get(u){ const r = await fetch(u); if(!r.ok) throw new Error(await r.text()); return r.json(); }
async function post(u, b){
  const r = await fetch(u, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(b||{})});
  const d = await r.json(); if(!r.ok) throw new Error(d.error || r.statusText); return d;
}
async function refresh(){ [T.flow, T.sec] = await Promise.all([get("/api/flow"), get("/api/security")]); }

function done(i){
  const f = T.flow || {};
  return [true, f.walkin_added, f.tax&&f.tax.ran&&f.n9&&f.n9.ran&&f.bank&&f.bank.ran, (f.queue||[]).length>0 && f.queue.every(q=>q.checked), f.packet_ready, !!(T.sec&&T.sec.airgap&&T.sec.airgap.ok)][i];
}
function firstOpen(){ for(let i=1;i<STEPS.length;i++){ if(!done(i)) return i===3 ? 3 : i; } return 5; }

T.open = async function(app, step){
  T.app = app;
  try{ await refresh(); }catch(e){ app.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
  if(!T.flow.showcase){
    app.innerHTML = `<section class="tour-empty"><h2>The guided demo needs the showcase office</h2>
      <p class="line">Start it with <span class="mono">./kit demo</span>. That resets an invented office and opens this page.</p></section>`;
    return;
  }
  if(step!=null) T.step = step;
  T.draw();
};

T.go = function(i){
  T.step = Math.max(0, Math.min(STEPS.length-1, i));
  history.replaceState(null, "", "#/tour/"+(T.step+1));
  T.draw();
};

function rail(){
  const f = T.flow, t = f.time || {}, sec = T.sec || {};
  const auto = (f.tax.fields_auto||0) + (f.n9.auto||0) + (f.bank.auto||0);
  const held = (f.queue||[]).length;
  const ag = sec.airgap;
  return `<aside class="rail">
    <div class="meter big"><div class="k">Estimated hands-on time saved</div>
      <div class="v" id="savedV">${fmtMin(t.saved_minutes||0)}</div>
      <div class="s">illustrative estimate, not a measurement · <a href="#/tour/6" data-jump="5">how</a></div></div>
    <div class="meter"><div class="k">Desk run time</div><div class="v sm mono" id="machineV">${(T.busy? elapsed(): (t.machine_seconds||0).toFixed(1))} s</div></div>
    <div class="meter split"><div><div class="k">Done by the desks</div><div class="v sm mono">${auto}</div></div>
      <div><div class="k">Held for a person</div><div class="v sm mono amber">${held}</div></div></div>
    <div class="secmini">
      <div><span class="dot ${sec.all_loopback?"ok":"bad"}"></span>Listening on <span class="mono">${esc(sec.bind||"127.0.0.1")}</span> only</div>
      <div><span class="dot ${sec.outside_connections===0?"ok":"bad"}"></span>${sec.outside_connections||0} connections outside this computer</div>
      <div><span class="dot ${ag&&ag.ok?"ok":"off"}"></span>${ag&&ag.ok?`Air-gap run passed (${esc(ag.seconds)} s, network off)`:"Air-gap run: not yet recorded"}</div>
      <div><span class="dot ok"></span>Invented office · 9XX SSNs · 98- EINs</div>
    </div>
    <p class="draft">Not Boyd-signed. Not tax, accounting, or legal advice. Drafts only; nothing is filed or sent.</p>
  </aside>`;
}
function fmtMin(m){ m = Math.round(m); const h = Math.floor(m/60), r = m%60; return h ? `${h} h ${String(r).padStart(2,"0")} min` : `${r} min`; }
function elapsed(){ return T.t0 ? ((performance.now()-T.t0)/1000).toFixed(1) : "0.0"; }

function stepper(){
  return `<ol class="stepper">${STEPS.map((s,i)=>`<li class="${i===T.step?"on":""} ${done(i)&&i>0?"done":""}" data-jump="${i}">
     <span class="n">${done(i)&&i>0?"✓":i+1}</span><span class="t">${esc(s.title)}<small>${esc(s.sub)}</small></span></li>`).join("")}</ol>
     <p class="keys"><kbd>Space</kbd> next · <kbd>←</kbd> back · <kbd>1</kbd>–<kbd>6</kbd> jump · <kbd>Shift</kbd>+<kbd>R</kbd> reset</p>`;
}

T.draw = function(){
  const s = STEPS[T.step];
  const body = [pileView, clientView, runView, reviewView, packetView, secureView][T.step]();
  T.app.innerHTML = `<div class="tour">
    <nav class="tourside">${stepper()}</nav>
    <section class="stage"><div class="stagehead"><div class="eyebrow">Step ${T.step+1} of ${STEPS.length}</div>
      <h2>${esc(s.title)}</h2><p class="line">${esc(s.sub)} · ${esc(T.flow.office||"")}</p></div>
      ${T.err?`<p class="err">${esc(T.err)}</p>`:""}
      ${body}
      <footer class="stagefoot">${T.step>0?`<button data-jump="${T.step-1}">← Back</button>`:""}
        ${T.step<STEPS.length-1?`<button class="primary" id="nextBtn" ${T.busy?"disabled":""}>${T.busy?"Working… ":""}Next: ${esc(STEPS[T.step+1].title)} →</button>`:`<button id="resetBtn">Reset the demo</button>`}</footer>
    </section>${rail()}</div>`;
  animateSaved();
  T.app.querySelectorAll("[data-jump]").forEach(el => el.onclick = ev => { ev.preventDefault(); T.go(+el.dataset.jump); });
  const nb = $("#nextBtn"); if(nb) nb.onclick = () => T.next();
  const rb = $("#resetBtn"); if(rb) rb.onclick = () => T.reset();
  wire();
};

T.next = function(){
  if(T.busy) return;
  if(T.step===1 && !T.flow.walkin_added){ return saveClient(); }
  if(T.step===2 && !done(2)){ return runDesks(); }
  if(T.step===4 && !T.flow.packet_ready){ return buildPacket(); }
  T.go(T.step+1);
};

T.reset = async function(){
  if(T.busy) return;
  if(!confirm("Reset the invented office back to the pile on the front desk?")) return;
  T.busy = true; T.err = ""; T.typed = false; T.added = null; T.lanes = null;
  try{ await post("/api/showcase/reset"); await refresh(); }catch(e){ T.err = e.message; }
  T.busy = false; T.go(0);
};

/* ---------- step 1: the pile ---------- */
const ICON = {pdf:"PDF", csv:"CSV", xlsx:"XLS"};
function tile(p, show){
  const ext = (p.file.split(".").pop()||"").toLowerCase();
  return `<div class="tile ${ext}"><div class="ico">${ICON[ext]||"FILE"}</div><div class="nm mono">${esc(p.file)}</div>
    ${show?`<div class="to ${p.desk}">→ ${p.desk==="tax"?"Tax Intake":p.desk==="1099"?"1099 Desk":p.desk==="bank"?"Bank Rec":"unsorted"}</div><div class="why">${esc(p.why)}</div>`:`<div class="why">${p.kb} KB</div>`}</div>`;
}
function pileView(){
  const f = T.flow;
  const pile = f.pile||[];
  const others = f.clients.filter(c=>c.id!==f.walkin);
  const pileNote = pile.length ? `<p class="lede">A new client just dropped off <b>${pile.length} loose files</b>: scanned forms with no useful names, bank exports, and a vendor list.
      ${others.length} other clients already have <b>${Math.max(0,(f.loose_files||0)-pile.length)} more</b> waiting in their folders.</p>
      <div class="pile">${pile.map(p=>tile(p,false)).join("")}</div>`
    : `<p class="lede">The front-desk pile is already sorted into <b>${esc((f.clients.find(c=>c.id===f.walkin)||{}).name||"the new client")}</b>'s folder. Press <kbd>Shift</kbd>+<kbd>R</kbd> to start over.</p>`;
  return `${pileNote}
    <div class="callout"><b>What happens today:</b> someone opens each file, figures out what it is, keys the numbers into three different tools, and chases what's missing. <b>What the kit does:</b> the same work, on this computer, and hands a person only the items that need judgment.</div>`;
}

/* ---------- step 2: enter the client once ---------- */
const FIELDS = [["name","Business name"],["ein","EIN"],["first","Owner first name"],["last","Owner last name"],["ssn","Owner SSN"],["address","Street"],["citystatezip","City, state ZIP"],["phone","Phone"]];
function clientView(){
  const f = T.flow, seed = f.walkin_seed || {};
  if(f.walkin_added || T.added){
    const a = T.added;
    const moves = a ? a.moves : [];
    const groups = {tax:[], "1099":[], bank:[]};
    moves.forEach(m => (groups[m.desk]||(groups[m.desk]=[])).push(m));
    return `<p class="lede"><b>${esc(seed.name)}</b> is set up once. The kit wrote the three desks' own client files from that one record, then sorted the pile by reading each file.</p>
      <div class="lanes three">${["tax","1099","bank"].map(d=>`<div class="lane ${d}"><h3>${laneName(d)}</h3>
        ${(groups[d]||[]).map(m=>`<div class="chip mono" title="${esc(m.why)}">${esc(m.file)}</div>`).join("") || (a?`<div class="chip off">nothing for this desk</div>`:`<div class="chip">files sorted</div>`)}
        </div>`).join("")}</div>
      ${a?`<details class="written" open><summary>Written once, read by three desks (${a.written.length} files)</summary><ul class="mono">${a.written.map(w=>`<li>${esc(w)}</li>`).join("")}</ul></details>`:""}`;
  }
  return `<p class="lede">Type the engagement details one time. Tax Intake, 1099 Desk and Bank Rec Desk each get their own client file from this record.</p>
    <form id="cform" class="cform" autocomplete="off">${FIELDS.map(([k,l])=>`<label><span>${esc(l)}</span><input name="${k}" data-v="${esc(seed[k]||"")}" value="${T.typed?esc(k==="ssn"?seed[k]:seed[k]||""):""}" ${k==="ssn"?'inputmode="numeric"':""}></label>`).join("")}
    <div class="formfoot"><button type="submit" class="primary" id="saveBtn">Save client <kbd>Enter</kbd></button><span class="draft">Invented client. The SSN shows masked. The kit accepts only 9XX SSNs and 98- EINs, and refuses names on its do-not-use list.</span></div></form>`;
}
function laneName(d){ return d==="tax"?"Tax Intake":d==="1099"?"1099 Desk":"Bank Rec Desk"; }
async function typeForm(){
  const inputs = [...document.querySelectorAll("#cform input")];
  T.typed = true;
  for(const el of inputs){
    const v = el.dataset.v; el.value = ""; el.classList.add("typing");
    for(let i=1;i<=v.length;i++){ el.value = v.slice(0,i); await new Promise(r=>setTimeout(r, 14)); }
    el.classList.remove("typing");
  }
}
async function saveClient(){
  const form = $("#cform"); if(!form) return;
  const body = {}; form.querySelectorAll("input").forEach(i => body[i.name] = i.value || i.dataset.v);
  T.busy = true; T.err = "";
  try{ T.added = await post("/api/showcase/client", body); await refresh(); }catch(e){ T.err = e.message; }
  T.busy = false; T.draw();
}

/* ---------- step 3: run the desks ---------- */
function laneState(){
  const f = T.flow, ids = f.clients.map(c=>c.id);
  if(!T.lanes){
    const ran = done(2);
    T.lanes = {tax:{total:1, done:ran?1:0, secs:null}, "1099":{total:ids.length, done:ran?ids.length:0, secs:null}, bank:{total:ids.length, done:ran?ids.length:0, secs:null}};
    (f.steps||[]).forEach(s => { if(T.lanes[s.step]) T.lanes[s.step].secs = (T.lanes[s.step].secs||0) + s.seconds; });
  }
  return T.lanes;
}
function runView(){
  const f = T.flow, L = laneState(), ran = done(2);
  const res = {
    tax: ran ? `${f.tax.docs} documents read · <b>${f.tax.fields_auto}</b> of ${f.tax.fields_auto+f.tax.fields_review} fields filled from the page` : `${f.inbox.tax} scanned tax forms waiting`,
    "1099": ran ? `${f.n9.vendors} vendors checked against W-9s · <b>${f.n9.forms}</b> draft 1099-NECs` : `${f.inbox["1099"]} W-9s and ${f.clients.length} vendor payment lists`,
    bank: ran ? `${f.bank.txns} bank and card lines · <b>${f.bank.auto}</b> coded from last months · ${f.bank.statements} statements tied` : `${f.inbox.bank} September bank and card statements`,
  };
  const lede = T.busy ? "Running on this computer now. Tax Intake reads the scanned pages while 1099 Desk and Bank Rec work client by client."
    : ran ? "All three desks ran on this computer. Nothing was uploaded."
    : "Press <kbd>Space</kbd> to run all three desks for every client.";
  return `<p class="lede">${lede}</p>
    <div class="lanes three">${["tax","1099","bank"].map(d=>{
      const l = L[d], pct = Math.round(100*l.done/l.total), live = T.busy && l.done<l.total;
      return `<div class="lane ${d} ${live?"live":""}"><h3>${laneName(d)}${d==="1099"?' <span class="tag">rules-only</span>':""}</h3>
        <div class="bar"><i style="width:${live&&d==="tax"?"":pct+"%"}" class="${live&&d==="tax"?"indet":""}"></i></div>
        <div class="laneinfo mono">${l.done}/${l.total} ${d==="tax"?"office batch":"clients"}${l.secs!=null?` · ${l.secs.toFixed(1)} s`:""}</div>
        <p>${res[d]}</p></div>`; }).join("")}</div>
    ${T.busy?`<p class="line mono" id="runClock">running… ${elapsed()} s</p>`:""}`;
}
async function runDesks(){
  const f = T.flow, ids = f.clients.map(c=>c.id);
  T.lanes = null; laneState(); Object.values(T.lanes).forEach(l=>{l.done=0; l.secs=null;});
  T.busy = true; T.err = ""; T.t0 = performance.now(); T.draw();
  T.tick = setInterval(()=>{ const c=$("#runClock"); if(c) c.textContent = `running… ${elapsed()} s`; const m=$("#machineV"); if(m) m.textContent = elapsed()+" s"; }, 100);
  const step = async (d, c) => { const r = await post("/api/showcase/step", {step:d, client:c}); const l = T.lanes[d]; l.done++; l.secs = (l.secs||0) + r.seconds; T.draw(); };
  try{
    await Promise.all([
      step("tax"),
      (async () => { for(const c of ids) await step("1099", c); for(const c of ids) await step("bank", c); })(),
    ]);
    await refresh();
  }catch(e){ T.err = e.message; }
  clearInterval(T.tick); T.busy = false; T.draw();
}

/* ---------- step 4: review queue ---------- */
function queue(){ const q = T.flow.queue||[]; return T.filter==="all" ? q : q.filter(x=>x.desk===T.filter); }
function reviewView(){
  const all = T.flow.queue||[], q = queue();
  if(!all.length) return `<p class="lede">Run the desks first (step 3).</p>`;
  if(T.sel >= q.length) T.sel = Math.max(0, q.length-1);
  const cnt = d => all.filter(x=>d==="all"||x.desk===d).length;
  const checked = all.filter(x=>x.checked).length;
  const cur = q[T.sel];
  return `<p class="lede">The desks did not guess. Everything they could prove went through; these <b>${all.length}</b> items are held for a person, each with the reason.</p>
    <div class="chips">${["all","tax","1099","bank"].map(d=>`<button class="fchip ${T.filter===d?"on":""} ${d}" data-filter="${d}">${d==="all"?"All":laneName(d)} <span class="mono">${cnt(d)}</span></button>`).join("")}
      <span class="draft">${checked} of ${all.length} looked at · <kbd>j</kbd>/<kbd>k</kbd> move · <kbd>x</kbd> mark looked at</span></div>
    <div class="queue"><ul class="qlist">${q.map((x,i)=>`<li class="${i===T.sel?"on":""} ${x.checked?"checked":""} ${x.desk}" data-sel="${i}"><span class="dk">${x.desk==="tax"?"TAX":x.desk==="1099"?"1099":"BANK"}</span><span class="qt">${esc(x.title)}<small>${esc(x.client_name)}</small></span>${x.checked?'<span class="ck">✓</span>':""}</li>`).join("")}</ul>
      <div class="qdetail">${cur?detail(cur):""}</div></div>`;
}
function detail(x){
  let img = "";
  if(x.image && x.w){
    const W = 560, scale = W/x.w;
    const maxY = Math.max(0, ...(x.boxes||[]).map(b => b.box[3]));
    const H = Math.round(Math.min(x.h, (maxY||x.h*0.4) + 60) * scale);
    const marks = (x.boxes||[]).map(b => { const [x0,y0,x1,y1] = b.box; return `<div class="fb ${b.status==="auto"?"ok":"held"}" title="${esc(b.label)}: ${esc(b.value)}" style="left:${Math.round(x0*scale)-2}px;top:${Math.round(y0*scale)-2}px;width:${Math.round((x1-x0)*scale)+4}px;height:${Math.round((y1-y0)*scale)+4}px"></div>`; }).join("");
    img = `<div class="page" style="width:${W}px;height:${H}px"><img src="${esc(x.image)}" style="width:${W}px" alt="scanned page">${marks}</div>
      <p class="draft"><span class="sw ok"></span>read from the page and checked · ${x.box?'<span class="sw held"></span>held':'the held box has no label on this page, so nothing was filled in'} · ${esc(x.read||"")}</p>`;
  }
  return `<div class="dhead ${x.desk}"><span class="dk">${laneName(x.desk)}</span><h3>${esc(x.title)}</h3><p class="line">${esc(x.client_name)}</p></div>
    <dl><dt>What the desk has</dt><dd class="mono">${esc(x.value)}</dd><dt>Why it is held</dt><dd>${esc(x.why)}</dd></dl>
    ${img}
    <p><button class="${x.checked?"":"primary"}" id="ckBtn">${x.checked?"Looked at ✓ (undo)":"Mark looked at"} <kbd>x</kbd></button>
    <span class="draft">A note in this kit only. The desk's own draft and decision are not changed.</span></p>`;
}
async function toggleCheck(){
  const x = queue()[T.sel]; if(!x) return;
  try{ await post("/api/showcase/check", {key:x.key, on:!x.checked}); x.checked = !x.checked; }catch(e){ T.err = e.message; }
  T.draw();
}

/* ---------- step 5: packet ---------- */
function packetView(){
  const f = T.flow;
  if(!done(2)) return `<p class="lede">Run the desks first (step 3).</p>`;
  const before = f.loose_files || 0;
  const tree = (f.drafts||[]).map(c => {
    const files = c.files.filter(x=>!/packet\.json$/.test(x.name));
    const pick = files.filter(x => /COVER|PACKET\.xlsx|Organizer|DRAFT_1099|Rec-Summary|Ask-My-Accountant|_1099\.xlsx|Intake\.xlsx/.test(x.name));
    return `<details class="folder" ${c.id===f.walkin?"open":""}><summary><span class="fi">▸</span>${esc(c.name)} <span class="mono dim">${files.length} files</span></summary>
      <ul>${pick.map(x=>`<li><a href="${esc(x.url)}" target="_blank" rel="noopener" class="mono">${esc(x.name.replace(/^.*?\//,"").replace(/^(tax|1099|bank)-/,"").replace(/^(export|packet)__/,"").replace(/__/g,"/"))}</a> <span class="tag">${esc(x.kind)}</span></li>`).join("")}</ul></details>`;
  }).join("");
  return `<p class="lede">${f.packet_ready?"One folder per client, each with a cover page that says <b>DRAFT</b>. Open any file.":"Press <kbd>Space</kbd> to gather every desk's drafts into one month-end and tax-season packet."}</p>
    <div class="ba"><div class="before"><div class="k">Before</div><div class="bign mono">${before}</div><div class="s">loose files across ${f.clients.length} clients</div>
      <div class="stack">${Array.from({length:Math.min(before,28)},(_,i)=>`<i style="transform:rotate(${(i*37%17)-8}deg) translate(${(i*13%9)-4}px,${-i*2}px)"></i>`).join("")}</div></div>
      <div class="arrow">→</div>
      <div class="after"><div class="k">After</div>${f.packet_ready?`<div class="bign mono">${(f.drafts||[]).length}</div><div class="s">client folders · ${f.n9.forms} draft 1099-NECs · ${(f.drafts||[]).length} tax organizers · ${(f.drafts||[]).length} bank rec summaries</div>${tree}`:`<div class="s">not built yet</div>`}</div></div>`;
}
async function buildPacket(){
  T.busy = true; T.err = ""; T.draw();
  try{ await post("/api/showcase/step", {step:"packet"}); await refresh(); }catch(e){ T.err = e.message; }
  T.busy = false; T.draw();
}

/* ---------- step 6: security ---------- */
function secureView(){
  const s = T.sec || {}, ag = s.airgap, t = T.flow.time || {}, m = (t.model||{}).minutes || {};
  return `<p class="lede">The kit is a program on a computer in your office. It listens only to that computer, and every desk ran with the network switched off.</p>
    <div class="secgrid">
      <div class="card"><h3>Where it listens (live)</h3>
        <table class="mono"><thead><tr><th>Local</th><th>Remote</th><th>State</th></tr></thead><tbody>${(s.sockets||[]).map(x=>`<tr><td>${esc(x.local)}</td><td>${esc(x.remote)}</td><td>${esc(x.state)}</td></tr>`).join("")}</tbody></table>
        <p class="line"><span class="dot ${s.all_loopback?"ok":"bad"}"></span>${s.outside_connections||0} connections to anything outside this computer. ${esc(s.host_guard||"")}.</p></div>
      <div class="card"><h3>Air-gap run</h3>${ag?`<p class="line"><span class="dot ${ag.ok?"ok":"bad"}"></span><b>${ag.ok?"Passed":"Failed"}</b> · ${esc(ag.at)}</p>
        <p class="line">Network interfaces inside the run: <span class="mono">${esc((ag.interfaces||[]).join(", "))}</span>. Outbound test: <span class="mono">${esc(ag.outbound_test)}</span>.</p>
        <p class="line">Full tour (reset, client, three desks, packet) in <b class="mono">${esc(ag.seconds)} s</b>: ${esc(ag.tax_docs)} tax documents, ${esc(ag.forms)} draft 1099s, ${esc(ag.bank_txns)} bank lines.</p>`:`<p class="line">Not recorded yet. Run <span class="mono">./kit airgap-check</span>.</p>`}
        <p class="draft">Command: <span class="mono">./kit airgap-check</span> (Linux <span class="mono">unshare -rn</span>: loopback only, no route out).</p></div>
      <div class="card"><h3>How the desks run</h3><ul class="plain">${Object.entries(s.desk_modes||{}).map(([k,v])=>`<li><b>${laneName(k)}:</b> ${esc(v)}</li>`).join("")}
        <li><b>Install:</b> from a folder of bundled wheels, no package index (<span class="mono">offline-kit/</span>).</li></ul></div>
      <div class="card"><h3>Data in this demo</h3><p class="line">${esc(s.data||"")}</p><p class="line">The kit's own lists and forms show SSNs masked to the last four. A scanned page shows what is printed on it (here, invented 9XX numbers).</p>
        <p class="line">Each desk's official scores, including the misses, are on the <a href="#/results">Results</a> page (<kbd>r</kbd>). Not rescored for this demo.</p></div>
      <div class="card wide"><h3>Time-saved estimate</h3><p class="line">${esc((t.model||{}).label||"")}</p>
        <p class="line mono">${m.tax_document_keyed} min per tax document keyed · ${m.vendor_w9_checked} per W-9 checked · ${m.form_1099_drafted} per 1099 drafted · ${m.bank_line_coded} per bank line coded · ${m.statement_tied_out} per statement tied · minus ${m.review_item_confirmed} per held item a person reviews.</p>
        <p class="line">This run: about <b>${fmtMin(t.manual_minutes||0)}</b> by hand, <b>${fmtMin(t.review_minutes||0)}</b> of review left, <b>${(t.machine_seconds||0).toFixed(1)} s</b> of desk time. Edit <span class="mono">config/time-model.json</span> to match your office.</p></div>
    </div>`;
}

function animateSaved(){
  const el = $("#savedV"); if(!el) return;
  const to = (T.flow.time||{}).saved_minutes||0, from = T.shownSaved==null ? to : T.shownSaved;
  T.shownSaved = to;
  if(from===to){ el.textContent = fmtMin(to); return; }
  const t0 = performance.now(), dur = 1400;
  const f = now => { const k = Math.min(1,(now-t0)/dur), e = 1-Math.pow(1-k,3); const n = $("#savedV"); if(!n) return; n.textContent = fmtMin(from+(to-from)*e); if(k<1) requestAnimationFrame(f); };
  requestAnimationFrame(f);
}

/* ---------- wiring ---------- */
function wire(){
  const form = $("#cform");
  if(form){ form.onsubmit = ev => { ev.preventDefault(); saveClient(); }; if(!T.typed) setTimeout(typeForm, 350); }
  T.app.querySelectorAll("[data-filter]").forEach(b => b.onclick = () => { T.filter = b.dataset.filter; T.sel = 0; T.draw(); });
  T.app.querySelectorAll("[data-sel]").forEach(li => li.onclick = () => { T.sel = +li.dataset.sel; T.draw(); });
  const ck = $("#ckBtn"); if(ck) ck.onclick = toggleCheck;
  const on = T.app.querySelector(".qlist li.on"); if(on) on.scrollIntoView({block:"nearest"});
}

T.key = function(ev){
  if(ev.target.matches("input,textarea,select")){
    if(ev.key==="Escape") ev.target.blur();
    return true;
  }
  const k = ev.key;
  if(k===" " || k==="ArrowRight" || k==="Enter"){ ev.preventDefault(); T.next(); return true; }
  if(k==="ArrowLeft"){ T.go(T.step-1); return true; }
  if(/^[1-6]$/.test(k)){ T.go(+k-1); return true; }
  if(k==="R"){ T.reset(); return true; }
  if(T.step===3){
    const n = queue().length;
    if(k==="j"||k==="ArrowDown"){ ev.preventDefault(); T.sel = Math.min(n-1, T.sel+1); T.draw(); return true; }
    if(k==="k"||k==="ArrowUp"){ ev.preventDefault(); T.sel = Math.max(0, T.sel-1); T.draw(); return true; }
    if(k==="x"){ toggleCheck(); return true; }
  }
  return false;
};
})();
