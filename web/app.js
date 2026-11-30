const $ = (s, el=document) => el.querySelector(s);
const app = $("#app");
let state = {office:null, results:null, view:"home", client:null, log:""};

function note(s){ state.log = s; const n=$("#log"); if(n) n.textContent=s; }

async function get(url){
  const r = await fetch(url, {headers:{"Accept":"application/json"}});
  if(!r.ok) throw new Error(await r.text());
  return r.json();
}
async function post(url, body){
  const r = await fetch(url, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body||{})});
  const data = await r.json();
  if(!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

function go(view, client){
  state.view = view;
  if(client) state.client = client;
  location.hash = view==="home" ? "#/home" : (view==="client" ? "#/client/"+client : "#/"+view);
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("on", a.dataset.go===view || (view==="client" && a.dataset.go==="clients")));
  render();
}

function route(){
  const h = location.hash.replace(/^#\/?/, "");
  state.tourStep = null;
  if(h.startsWith("client/")) { state.view="client"; state.client=h.split("/")[1]; }
  else if(h.startsWith("tour")) { state.view="tour"; const n = parseInt(h.split("/")[1]||"", 10); if(n>=1) state.tourStep = n-1; }
  else state.view = h || ((state.office&&state.office.showcase) ? "tour" : "home");
}
window.addEventListener("hashchange", () => {
  if(state.view==="tour" && location.hash.startsWith("#/tour")) {
    const n = parseInt(location.hash.split("/")[2]||"", 10);
    if(n>=1 && window.Tour && window.Tour.step!==n-1) window.Tour.go(n-1);
    return;
  }
  route();
  render();
});

document.addEventListener("keydown", ev => {
  if(ev.ctrlKey || ev.metaKey || ev.altKey) return;
  if(state.view==="tour" && window.Tour && window.Tour.key(ev)) return;
  if(ev.target.matches("input,textarea,select")) return;
  const k = ev.key;
  if(k==="t") go("tour");
  else if(k==="g") go("home");
  else if(k==="c") go("clients");
  else if(k==="p") go("packet");
  else if(k==="r") go("results");
  else if(k==="?" || (k==="/" && ev.shiftKey)) go("help");
});

function deskTag(d){
  if(!d) return `<span class="tag off">not found</span>`;
  if(!d.found) return `<span class="tag off">not installed</span>`;
  return d.running ? `<span class="tag ok">sibling desk is up</span>` : `<span class="tag">installed, not running</span>`;
}
function sibLink(d, url){
  if(d && d.running) return `<a href="${url}" target="_blank" rel="noopener">Open</a> (already running; this kit will not start or stop it)`;
  return `<span class="draft">${url}</span>`;
}

function disclaimer(){
  return `<p class="draft">Not Boyd-signed. Not tax, accounting, or legal advice. Drafts only; nothing is filed or sent.</p>`;
}

function home(){
  const o = state.office || {};
  const firm = o.office || {};
  const desks = o.desks || {};
  const clients = o.clients || [];
  return `
    <p class="line"><b>${esc(firm.name||"CPA Office Kit")}</b> · tax year ${esc(firm.tax_year)} · period ${(firm.period||[]).join(" to ")}</p>
    ${disclaimer()}
    <p class="line">This page wraps Tax Intake, 1099 Desk (rules-only default) and Bank Rec Desk. A client set up once is shared with all three. Renewal Desk is for insurance agencies and is only linked as a sibling.</p>
    <h2>Wrapped desks</h2>
    <table>
      <thead><tr><th>Desk</th><th>Port</th><th>On this machine</th><th></th></tr></thead>
      <tbody>
        <tr><td>Tax Intake</td><td class="mono">:4452</td><td>${deskTag(desks.tax)}</td><td>${sibLink(desks.tax, "http://127.0.0.1:4452/")}</td></tr>
        <tr><td>1099 Desk (rules-only default)</td><td class="mono">:4454</td><td>${deskTag(desks["1099"])}</td><td>${sibLink(desks["1099"], "http://127.0.0.1:4454/")}</td></tr>
        <tr><td>Bank Rec Desk</td><td class="mono">:4455</td><td>${deskTag(desks.bank)}</td><td>${sibLink(desks.bank, "http://127.0.0.1:4455/")}</td></tr>
        <tr><td>Receipt Desk</td><td class="mono">:4457</td><td>${deskTag(desks.receipt)}</td><td>${sibLink(desks.receipt, "http://127.0.0.1:4457/")}</td></tr>
        <tr><td>Renewal Desk — insurance agencies, sibling only</td><td class="mono">:4453</td><td>${deskTag(desks.renewal)}</td><td>${sibLink(desks.renewal, "http://127.0.0.1:4453/")}</td></tr>
      </tbody>
    </table>
    <h2>${clients.length} clients in this office</h2>
    ${clientTable(clients)}
    <p><button class="primary" id="runAll">Run all four desks</button>
       <button id="buildPacket">Build the combined packet</button></p>
    <div id="log">${esc(state.log)}</div>
    <p class="foot">Office folder: <span class="mono">${esc(o.path||"")}</span></p>`;
}

function clientTable(clients){
  if(!clients.length) return `<p class="line">No clients yet. Use <span class="mono">./kit new-client</span> or <span class="mono">./kit demo</span>.</p>`;
  const rows = clients.map(c => `<tr>
    <td class="mono"><a href="#/client/${esc(c.id)}">${esc(c.id)}</a></td>
    <td><a href="#/client/${esc(c.id)}">${esc(c.name)}</a></td>
    <td class="mono">${esc(c.ein||"")}</td>
    <td>${flag(c.has_tax,"tax")}${flag(c.has_1099,"1099")}${flag(c.has_bank,"bank")}${flag(c.has_receipt,"receipt")}</td>
    <td>${flag(c.packets&&c.packets.combined,"packet")}</td>
  </tr>`).join("");
  return `<table><thead><tr><th>Id</th><th>Name</th><th>EIN</th><th>Inboxes</th><th>Packet</th></tr></thead><tbody>${rows}</tbody></table>`;
}
function flag(on, label){ return `<span class="tag ${on?"ok":"off"}">${label}</span>`; }

function clientsView(){
  const clients = (state.office&&state.office.clients)||[];
  return `<h2>Shared client list</h2>
    ${disclaimer()}
    <p class="line">A client added here is written once, then viewed by Tax Intake, 1099 Desk, Bank Rec Desk and Receipt Desk through their own client files in that client's folder.</p>
    ${clientTable(clients)}`;
}

function clientView(){
  const c = ((state.office&&state.office.clients)||[]).find(x => x.id===state.client);
  if(!c) return `<p>No client ${esc(state.client||"")}.</p>`;
  return `<h2>${esc(c.name)}</h2>
    ${disclaimer()}
    <p class="line mono">${esc(c.id)} · ${esc(c.ein||"")} · ${esc(c.address||"")} ${esc(c.citystatezip||"")}</p>
    <p>${flag(c.has_tax,"tax inbox")}${flag(c.has_1099,"1099 inbox")}${flag(c.has_bank,"bank inbox")}${flag(c.has_receipt,"receipt inbox")}
       ${flag(c.packets&&c.packets.tax,"tax packet")}${flag(c.packets&&c.packets["1099"],"1099 packet")}${flag(c.packets&&c.packets.bank,"bank packet")}${flag(c.packets&&c.packets.receipt,"receipt packet")}${flag(c.packets&&c.packets.combined,"combined")}</p>
    <p>
      <button data-run="tax">Run Tax Intake</button>
      <button data-run="1099">Run 1099 Desk</button>
      <button data-run="bank">Run Bank Rec</button>
      <button data-run="receipt">Run Receipt Desk</button>
      <button class="primary" data-run="all">Run all four</button>
      <button data-packet="1">Build this client's packet</button>
    </p>
    <div id="log">${esc(state.log)}</div>`;
}

function packetView(){
  return `<h2>Combined month-end and tax-season packet</h2>
    ${disclaimer()}
    <p class="line">The kit gathers each desk's own drafts. It does not rewrite them.</p>
    <div id="packetBox">Loading packet…</div>
    <p><button class="primary" id="buildPacket">Build or refresh the office packet</button></p>
    <div id="log">${esc(state.log)}</div>`;
}

function resultsView(){
  const data = state.results || {desks:[], disclaimer:""};
  const desks = (data.desks||[]).map(d => {
    const notes = (d.notes||[]).map(n => `<p class="line">${esc(n)}</p>`).join("");
    const mode = d.default_mode ? `<p class="line">Default mode used by this kit: <b>${esc(d.default_mode)}</b></p>` : "";
    const passes = (d.passes||[]).map(p => {
      const miss = /miss|none|failed|not rescored|wrong/i.test((p.highlights||"")+(p.safety||"")+(p.bars||""));
      return `<div class="pass">
        <h3>Pass ${esc(p.pass)} · ${esc(p.bars)}${p.safety? " · "+esc(p.safety):""} ${miss?'<span class="tag miss">includes a miss</span>':""}</h3>
        <p class="line">${esc(p.shape)}</p>
        <p>${esc(p.highlights)}</p>
        <p class="draft">Source: ${esc(p.source)} on ${esc(d.project)}. Official score, not rescored for this kit.</p>
      </div>`;
    }).join("");
    return `<h2>${esc(d.name)}</h2>${mode}${notes}${passes}`;
  }).join("");
  const ren = data.renewal ? `<h2>${esc(data.renewal.name)}</h2><p class="line">${esc(data.renewal.note)}</p>` : "";
  return `<h2>Quoted official scores</h2>
    <p class="line">${esc(data.disclaimer||"")}</p>
    ${desks}${ren}`;
}

function helpView(){
  return `<h2>Keys and scope</h2>
    ${disclaimer()}
    <p><kbd>g</kbd> home · <kbd>c</kbd> clients · <kbd>p</kbd> packet · <kbd>r</kbd> results · <kbd>?</kbd> this page.</p>
    <p>The kit binds only to 127.0.0.1:4456 and uses pid file <span class="mono">/tmp/cpaoffice-4456.pid</span>. It never stops Tax Intake (:4452), Renewal Desk (:4453), 1099 Desk (:4454), Bank Rec Desk (:4455) or Receipt Desk (:4457).</p>
    <p>1099 Desk is started in rules-only mode, which is that desk's own default. Bank Rec Desk stays frozen; this kit only calls its launcher.</p>
    <p>Invented demo names only. SSNs are in the 9XX range. EINs start with 98-.</p>
    <p>Nothing here is Boyd-signed. This is not tax, accounting, or legal advice.</p>`;
}

function esc(s){
  return String(s==null?"":s).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
}

function render(){
  const v = state.view;
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("on", a.dataset.go===v || (v==="client" && a.dataset.go==="clients")));
  document.body.classList.toggle("touring", v==="tour");
  if(v==="tour"){ window.Tour.open(app, state.tourStep); return; }
  app.innerHTML = v==="clients"?clientsView():v==="client"?clientView():v==="packet"?packetView():v==="results"?resultsView():v==="help"?helpView():home();
  const runAll = $("#runAll");
  if(runAll) runAll.onclick = () => doRun(null, ["tax","1099","bank","receipt"]);
  const build = $("#buildPacket");
  if(build) build.onclick = () => doPacket(null);
  app.querySelectorAll("[data-run]").forEach(b => b.onclick = () => {
    const d = b.dataset.run;
    doRun(state.client, d==="all"?["tax","1099","bank","receipt"]:[d]);
  });
  app.querySelectorAll("[data-packet]").forEach(b => b.onclick = () => doPacket(state.client));
  if(v==="packet") fillPacket();
}

async function fillPacket(){
  const box = $("#packetBox");
  if(!box) return;
  try{
    const data = await get("/api/packet");
    if(!data.clients || !data.clients.length){ box.innerHTML = `<p class="line">No packet yet.</p>`; return; }
    box.innerHTML = `<table><thead><tr><th>Client</th><th>Status</th><th>Files</th></tr></thead><tbody>${
      data.clients.map(c => `<tr><td>${esc(c.name)}</td><td>${c.ready?'<span class="tag ok">ready</span>':'<span class="tag off">not built</span>'}</td><td>${(c.files||[]).slice(0,8).map(esc).join("<br>")}${(c.files||[]).length>8?" …":""}</td></tr>`).join("")
    }</tbody></table>`;
  }catch(e){ box.innerHTML = `<p class="err">${esc(e.message)}</p>`; }
}

async function doRun(client, desks){
  note("Running "+desks.join(", ")+"…");
  try{
    const data = await post("/api/run", {client, desks});
    const lines = (data.runs||[]).map(r => (r.ok?"ok ":"FAIL ")+(r.desk||"")+" "+(r.client||"office")+(r.error?": "+r.error:""));
    note(lines.join("\n")||"done");
    await reload();
  }catch(e){ note(e.message); }
}
async function doPacket(client){
  note("Building packet…");
  try{
    const data = await post("/api/packet", {client});
    note("packet ready at "+(data.path||"the office folder"));
    await reload();
    if(state.view==="packet") fillPacket();
  }catch(e){ note(e.message); }
}

async function reload(){
  state.office = await get("/api/office");
  render();
}

(async function init(){
  try{
    state.office = await get("/api/office");
    state.results = await get("/api/results");
  }catch(e){ app.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
  route();
  render();
})();
