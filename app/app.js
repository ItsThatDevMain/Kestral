"use strict";
const CFG = Object.assign({name:"Kestrel",tagline:"Mod deck",version:"1.0.0",repo:"",branch:"main"}, window.KESTREL_CONFIG||{});
const $ = id => document.getElementById(id);
const stage = $("stage"), page = $("page"), modal = $("modal");
const q = new URLSearchParams(location.search);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const svg = p => '<svg class="i" viewBox="0 0 24 24">' + p + "</svg>";
const ic = {
  power: svg('<path d="M12 3v9"/><path d="M6.3 6.8a8 8 0 1 0 11.4 0"/>'),
  shield: svg('<path d="M12 3l8 3v6c0 4.5-3.2 8-8 9-4.8-1-8-4.5-8-9V6z"/>'),
  check: svg('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
  play: svg('<path d="M8 5.5v13l11-6.5z" fill="currentColor" stroke="none"/>'),
  stop: svg('<rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor" stroke="none"/>'),
  grid: svg('<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>'),
  sliders: svg('<path d="M4 6h8M16 6h4M4 12h2M10 12h10M4 18h10M18 18h2"/><circle cx="14" cy="6" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="16" cy="18" r="2"/>'),
  search: svg('<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>'),
  down: svg('<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>'),
  box: svg('<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>'),
  cal: svg('<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>'),
  tag: svg('<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="7.5" r="1.2"/>'),
  chev: svg('<path d="M9 6l6 6-6 6"/>'),
  up: svg('<path d="M20 11a8 8 0 0 0-14.5-4M4 4v4h4M4 13a8 8 0 0 0 14.5 4M20 20v-4h-4"/>'),
  phone: svg('<rect x="6" y="3" width="12" height="18" rx="2.5"/><path d="M11 18h2"/>'),
  chip: svg('<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4"/>'),
  repo: svg('<circle cx="6" cy="6" r="2.4"/><circle cx="6" cy="18" r="2.4"/><circle cx="18" cy="8" r="2.4"/><path d="M6 8.4v7.2M18 10.4c0 4-6 3-10.4 5.4"/>'),
  alert: svg('<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17.2v.1"/>')
};
const LOGO = '<img src="icon.png" alt="">';

/* ---------- bridge ----------
   Everything the UI needs from the device goes through here. The APK provides
   window.KestrelBridge (see native.js); this fallback only simulates it. */
const backend = window.KestrelBridge || {
  async info(){ return {device:"Preview device", android:"14", kernel:"5.15.137-android14", manager:"Simulated"}; },
  async requestRoot(){
    await sleep(700);
    if (q.get("fail")){ window.__ksRootInfo = {ok:false, manager:"SukiSU Ultra", canOpen:true, detail:"su: Permission denied"}; return false; }
    return true;
  },
  async task(kind){
    await sleep({download:850, verify:350, extract:450, run:700, wait:900}[kind] || 300);
    const e = q.get("err"), at = {noroot:"run", stuck:"wait", failed:"wait", missing:"run", download:"download", badpack:"extract"}[e];
    if (at === kind && (this.failed = (this.failed || 0) + 1) <= (+q.get("times") || 99))
      throw new Error(e === "download" ? "Download failed (HTTP 500)" : e.toUpperCase() + ": simulated " + e);
  },
  async stop(){ await sleep(120); },
  async checkRoot(){ return q.get("err") !== "gone"; }
};

/* ---------- state ---------- */
let sys = {}, rooted = false, booted = false, M = null, gen = 0;
let route = {name:"welcome"}, filter = "all", query = "", tab = "mods";
let running = null, job = null;
let installed = {};
try { installed = JSON.parse(localStorage.getItem("kestrel.installed") || "{}"); } catch(e){}
const chosen = {};
const save = () => { try { localStorage.setItem("kestrel.installed", JSON.stringify(installed)); } catch(e){} };
const size = n => n == null ? "" : n >= 1048576 ? (n/1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n/1024)) + " KB";
const base = p => String(p || "").split("/").pop();
const repoSet = !!(CFG.repo && !/YOUR_GITHUB_USER/.test(CFG.repo));
const source = () => repoSet ? "github.com/" + CFG.repo : "Local preview";
const game = id => M && M.games.find(g => g.id === id);
const ver = g => g.versions[chosen[g.id] || 0];
const hasUpdate = g => installed[g.id] && installed[g.id] !== g.versions[0].version;
// A pack is a zip with a run.sh in it. Source code and docs inside the zip are not shown.
const NOISE = /\.(c|cc|cpp|h|hpp|txt|md|mk|cmake|gradle)$|(^|\/)(build\.sh|license|notice[^\/]*)$/i;
const mods = v => (v.files || []).filter(f => !NOISE.test(f.name));
const entry = v => v.entry || (v.files || []).map(f => f.name).filter(n => /(^|\/)run\.sh$/.test(n)).sort((a,b) => a.split("/").length - b.split("/").length)[0] || "";
const role = n => /(^|\/)run\.sh$/.test(n) ? "Start script" : /\.so$/.test(n) ? "Payload" : !/\.[^\/.]+$/.test(n) ? "Binary" : /\.sh$/.test(n) ? "Script" : "Data";

function fit(){
  const vw = innerWidth || document.documentElement.clientWidth, vh = innerHeight || document.documentElement.clientHeight;
  if (!vw || !vh) return;                       // a WebView can report 0 before its first layout
  const s = Math.max(.5, Math.min(vh / 720, vw / 1000));   // never narrower than 1000 design px
  const st = stage.style;
  st.setProperty("--s", s); st.setProperty("--w", (vw / s) + "px"); st.setProperty("--h", (vh / s) + "px");
}
addEventListener("resize", fit); addEventListener("orientationchange", fit); addEventListener("load", fit);
if (window.visualViewport) visualViewport.addEventListener("resize", fit);
fit(); setTimeout(fit, 120); setTimeout(fit, 600);   // WebViews settle their size a moment after start

async function loadManifest(){
  const local = new URL("../games.json", location.href).href;
  const remote = repoSet ? "https://raw.githubusercontent.com/" + CFG.repo + "/" + CFG.branch + "/games.json" : null;
  const dev = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
  for (const u of (dev ? [local, remote] : [remote, local]).filter(Boolean)){
    try {
      const r = await fetch(u, {cache:"no-store"});
      if (!r.ok) continue;
      const m = await r.json();
      m.base = u.replace(/games\.json.*$/, "");
      m.games = (m.games || []).filter(g => g.versions && g.versions.length);
      return m;
    } catch(e){}
  }
  throw new Error("Could not load games.json");
}
// Versions can be added or deleted between loads, so a picked position from the old list is dropped.
function setCatalog(m){ M = m; for (const k in chosen) delete chosen[k]; }
const coverUrl = g => g.cover ? new URL(g.cover, M.base).href : "";
const preload = g => new Promise(res => { if (!g.cover) return res(); const i = new Image(); i.onload = i.onerror = res; i.src = coverUrl(g); setTimeout(res, 4000); });
const hue = g => { let h = 0; for (const c of g.id) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
// The cover, blurred and darkened, as the background of a hero panel.
const backdrop = g => `<div class="bg" style="background:linear-gradient(120deg,hsl(${hue(g)},45%,20%),hsl(${(hue(g) + 50) % 360},50%,8%))">${g.cover ? `<img src="${esc(coverUrl(g))}" alt="" onerror="this.remove()">` : ""}</div>`;
// Plays the entrance animation once; later re-renders (progress updates) do not replay it.
function enter(){ page.classList.remove("enter"); void page.offsetWidth; page.classList.add("enter"); clearTimeout(enter.t); enter.t = setTimeout(() => page.classList.remove("enter"), 1100); }
function art(g){
  const h = hue(g);
  return `<div class="art"><div class="ph" style="background:linear-gradient(135deg,hsl(${h},50%,36%),hsl(${(h + 50) % 360},55%,14%))">${esc(g.name.split(/\s+/).map(w => w[0]).join("").slice(0,2).toUpperCase())}</div>${g.cover ? `<img src="${esc(coverUrl(g))}" alt="" onerror="this.remove()">` : ""}</div>`;
}

/* ---------- shell: rail + top bar ---------- */
function shell(){
  const r = route.name;
  $("rail").innerHTML = `<div class="rlogo">${LOGO}</div>
    <button class="rb${r === "library" ? " on" : ""}" data-go="library" title="Library" ${booted ? "" : "disabled"}>${ic.grid}</button>
    ${booted && M.games.length ? '<div class="rdiv"></div>' + M.games.slice(0, 5).map(g => `<button class="rb game${r === "game" && route.id === g.id ? " on" : ""}" data-game="${esc(g.id)}" title="${esc(g.name)}">${art(g)}${running === g.id ? '<i class="live"></i>' : ""}</button>`).join("") : ""}
    <div class="rsp"></div>
    <button class="rb${r === "settings" ? " on" : ""}" data-go="settings" title="Settings" ${booted ? "" : "disabled"}>${ic.sliders}</button>`;
  const g = r === "game" && game(route.id);
  $("crumbs").innerHTML = !booted ? `<span class="cur">${esc(CFG.name)}</span>`
    : g ? `<button data-go="library">Library</button>${ic.chev}<span class="cur">${esc(g.name)}</span>`
    : `<span class="cur">${r === "settings" ? "Settings" : "Library"}</span>`;
  const rg = game(running), jg = job && game(job.id);
  $("status").innerHTML =
    (jg ? `<div class="pill job"><span class="spin"></span>${esc(jg.name)}<div class="mini"><i style="width:${job.pct}%"></i></div><button data-cancel>Cancel</button></div>`
      : rg ? `<div class="pill job on"><i class="dot"></i>${esc(rg.name)} running<button data-stop>Stop</button></div>`
      : booted ? `<div class="pill"><i class="dot"></i>No game running</div>` : "") +
    `<div class="pill${rooted ? " on" : ""}"><i class="dot"></i>${rooted ? "Superuser granted" : "Superuser not granted"}</div>`;
}
function go(name, id){ route = {name, id}; if (name === "game") tab = "mods"; render(); page.scrollTop = 0; enter(); }
function render(){
  shell();
  if (route.name === "library") pLibrary();
  else if (route.name === "game") pGame();
  else if (route.name === "settings") pSettings();
}

/* ---------- 1. welcome ---------- */
function pWelcome(denied){
  ++gen; booted = false; rooted = false; route = {name:"welcome"}; shell();
  const ri = window.__ksRootInfo || {};
  page.innerHTML = `<div class="mid">
    <div class="halo"><div class="biglogo">${LOGO}</div></div>
    <div class="kick">${esc(CFG.tagline)} &middot; v${esc(CFG.version)}</div>
    <h1>${esc(CFG.name)}</h1>
    <p>Your mod deck for rooted headsets. Launch once to load your library, then install and run game packs from the catalog.</p>
    <button class="b brand lg" id="boot">${ic.power}Launch</button>
    <div class="hint${denied ? " bad" : ""}">${denied ? ic.alert + esc(deniedText()) : ic.shield + "Superuser access is requested when you launch."}</div>
    ${denied && ri.detail ? `<div class="why">${esc(ri.detail)}</div>` : ""}
    ${denied && ri.canOpen ? `<button class="b mgr" id="openmgr">${ic.shield}Open ${esc(ri.manager)}</button>` : ""}
    <div class="tiles">
      <div class="tile"><span>${ic.phone}Device</span><b>${esc(sys.device)}</b></div>
      <div class="tile"><span>${ic.chip}Kernel</span><b>${esc(sys.kernel)}</b></div>
      <div class="tile"><span>${ic.shield}Superuser</span><b class="no">${denied ? "Not granted" : esc(sys.manager && sys.manager !== "Simulated" ? sys.manager : "Not granted")}</b></div>
      <div class="tile"><span>${ic.repo}Catalog</span><b>${esc(source())}</b></div>
    </div></div>`;
  enter();
  if ($("openmgr")) $("openmgr").onclick = () => backend.openManager && backend.openManager();
  $("boot").onclick = async () => {
    const b = $("boot"); b.disabled = true;
    const ok = await rootDialog();
    if (ok) pBoot(); else pWelcome(true);
  };
}
function deniedText(){
  const i = window.__ksRootInfo || {};
  if (!i.manager) return "Superuser was denied. Packs can't be installed without root.";
  if (i.manager === "none found") return "No root manager found. Install SukiSU, KernelSU or Magisk first.";
  if (/Magisk/.test(i.manager)) return "Superuser was denied. Allow " + CFG.name + " in " + i.manager + ", then Launch again.";
  return i.manager + " has not granted root yet. Open it, switch on " + CFG.name + " under Superuser, then Launch again.";
}

/* ---------- 2. superuser prompt (stand-in for the root manager's own dialog) ---------- */
function rootDialog(){
  return new Promise(res => {
    const close = ok => { removeEventListener("focus", retryOnReturn); document.removeEventListener("visibilitychange", retryOnReturn); modal.classList.remove("show"); modal.innerHTML = ""; res(ok); };
    let state = "ask", busy = false;
    const head = `<div class="hd">${ic.shield}Superuser request</div>`;
    const app = `<div class="app"><i>${LOGO}</i><div><b>${esc(CFG.name)}</b><span>com.kestrel.loader</span></div></div>`;
    const show = html => { modal.innerHTML = `<div class="dlg" role="dialog" aria-label="Superuser request">${head}<div class="bd">${app}${html}</div></div>`; modal.classList.add("show"); };
    const ask = () => {
      state = "ask";
      show(`<p><b style="color:var(--c)">${esc(CFG.name)}</b> wants root access to this device. It installs pack files and starts games.</p>
        <div class="kv"><div><span>Requested UID</span><span>0 (root)</span></div><div><span>Manager</span><span>${esc(sys.manager && sys.manager !== "Simulated" ? sys.manager : "your root manager")}</span></div></div>
        <div class="ft"><small>You can change this later in your root manager.</small><button class="b" id="dn">Deny</button><button class="b brand" id="ok">${ic.check}Grant</button></div>`);
      $("dn").onclick = () => close(false); $("ok").onclick = attempt;
    };
    const attempt = async () => {
      if (busy) return; busy = true; state = "wait";
      show(`<p>Asking ${esc(sys.manager && sys.manager !== "Simulated" ? sys.manager : "the root manager")} for root...</p>
        <div class="ft"><span class="spin"></span><small>If your manager shows its own window, allow it there.</small><button class="b" id="cn">Cancel</button></div>`);
      $("cn").onclick = () => close(false);
      let ok = false;
      try { ok = await backend.requestRoot(); } catch (e) { window.__ksRootInfo = {detail: String(e && e.message || e)}; }
      busy = false;
      if (!modal.classList.contains("show") || state !== "wait") return;
      if (ok) return close(true);
      refused();
    };
    const refused = () => {
      state = "refused";
      const i = window.__ksRootInfo || {};
      show(`<p>${esc(deniedText())}</p>
        ${i.detail ? `<div class="why" style="text-align:left;margin:12px 0 0">${esc(i.detail)}</div>` : ""}
        <p style="margin-top:12px;font-size:12px;color:var(--sec)">It checks again by itself when you come back to this app.</p>
        <div class="ft" style="justify-content:flex-end">
          ${i.canOpen ? `<button class="b brand" id="om">Open ${esc(i.manager)}</button>` : ""}
          <button class="b" id="ag">Try again</button><button class="b" id="cl">Close</button></div>`);
      if ($("om")) $("om").onclick = () => backend.openManager && backend.openManager();
      $("ag").onclick = attempt; $("cl").onclick = () => close(false);
    };
    const retryOnReturn = () => { if (state === "refused" && !document.hidden) attempt(); };
    addEventListener("focus", retryOnReturn); document.addEventListener("visibilitychange", retryOnReturn);
    ask();
  });
}

/* ---------- 3. boot ---------- */
async function pBoot(){
  const my = ++gen; rooted = true; route = {name:"boot"}; shell();
  const hold = +q.get("hold") || 0;
  const steps = [
    ["Checking superuser", async () => { await sleep(340); return "uid=0"; }],
    ["Reading device info", async () => { await sleep(260); return sys.kernel; }],
    ["Fetching catalog", async () => { setCatalog(await loadManifest()); return source(); }],
    ["Indexing packs", async () => { await sleep(200); return M.games.length + " games, " + M.games.reduce((n,g) => n + g.versions.length, 0) + " packs"; }],
    ["Scanning installed packs", async () => { await sleep(240); return M.games.filter(g => installed[g.id]).length + " installed"; }],
    ["Loading artwork", async () => { await Promise.all(M.games.map(preload)); return "done"; }]
  ];
  page.innerHTML = `<div class="mid">
    <div class="halo fast"><div class="biglogo">${LOGO}</div></div>
    <h1>Starting up</h1>
    <div class="pbar"><i id="pb"></i></div>
    <div class="pmeta"><span id="pl">Warming up</span><b id="pp">0%</b></div>
    <div class="steps">${steps.map((s,i) => `<div class="step" id="s${i}"><i class="st">${ic.check}</i>${esc(s[0])}<span></span></div>`).join("")}</div></div>`;
  enter();
  let p = 0;
  const setP = v => { p = v; $("pb").style.width = v + "%"; $("pp").textContent = v + "%"; };
  async function to(v){
    while (p < v){
      if (gen !== my) throw new Error("left");
      if (hold && p >= hold) await new Promise(() => {});
      setP(p + 1); await sleep(13);
    }
  }
  for (let i = 0; i < steps.length; i++){
    const el = $("s" + i); el.className = "step run"; $("pl").textContent = steps[i][0];
    try {
      const r = await Promise.all([steps[i][1](), to(Math.round(100 * (i + 1) / steps.length))]);
      if (gen !== my) return;
      el.className = "step ok"; el.lastElementChild.textContent = r[0] || "";
    } catch(e){
      if (gen !== my) return;
      el.className = "step fail"; el.lastElementChild.textContent = e.message; $("pl").textContent = "Start failed";
      const b = document.createElement("button"); b.className = "b lg"; b.textContent = "Try again"; b.onclick = pBoot; page.firstElementChild.append(b);
      return;
    }
  }
  $("pl").textContent = "Ready";
  await sleep(400);
  if (gen === my){ booted = true; go("library"); }
}

/* ---------- 4. library ---------- */
function pLibrary(){
  const games = M.games, nInst = games.filter(g => installed[g.id]).length, nUpd = games.filter(hasUpdate).length;
  const f = game(running) || (job && game(job.id)) || games.find(g => installed[g.id]) || games[0];
  const fv = f && ver(f), fBusy = f && job && job.id === f.id;
  const fBtn = !f ? "" : fBusy ? `<button class="b lg" disabled><span class="spin"></span>${esc(job.label)}</button>`
    : running === f.id ? `<button class="b red lg" data-play="${esc(f.id)}">${ic.stop}Stop</button>`
    : `<button class="b brand lg" data-play="${esc(f.id)}">${ic.play}${!installed[f.id] ? "Install & Start" : installed[f.id] === fv.version ? "Start" : "Update & Start"}</button>`;
  page.innerHTML = `<div class="lhead"><h1>Library</h1><span class="n">${games.length} ${games.length === 1 ? "game" : "games"}</span></div>
    ${f ? `<div class="feat">${backdrop(f)}
      <div class="tx"><div class="kick"><i></i>${running === f.id ? "Now running" : installed[f.id] ? "Jump back in" : "Featured"}</div>
        <h2>${esc(f.name)}</h2><p>${esc(f.description || "")}</p>
        <div class="row">${fBtn}<button class="b ghost" data-game="${esc(f.id)}">Details${ic.chev}</button></div></div>
      <div class="shot">${art(f)}</div></div>` : ""}
    <div class="tools">
      <label class="search">${ic.search}<input id="q" placeholder="Search games..." value="${esc(query)}" spellcheck="false"></label>
      <div class="seg">${[["all","All",games.length],["installed","Installed",nInst],["updates","Updates",nUpd]].map(t => `<button data-f="${t[0]}" class="${filter === t[0] ? "on" : ""}">${t[1]}<i>${t[2]}</i></button>`).join("")}</div>
    </div><div class="cards" id="cards"></div>`;
  const cards = () => {
    const vis = games.filter(g => (filter === "all" || (filter === "installed" ? installed[g.id] : hasUpdate(g))) && g.name.toLowerCase().includes(query.toLowerCase()));
    $("cards").innerHTML = vis.length ? vis.map((g, i) => {
      const v = g.versions[0], busy = job && job.id === g.id;
      const badge = running === g.id ? '<span class="badge run"><i></i>Running</span>' : hasUpdate(g) ? '<span class="badge upd"><i></i>Update ready</span>' : "";
      return `<div class="gc" style="--i:${i}" data-game="${esc(g.id)}"><div class="gimg">${art(g)}${badge}
          <button class="fab${running === g.id ? " stop" : ""}" data-play="${esc(g.id)}" title="${running === g.id ? "Stop" : "Start"}">${busy ? '<span class="spin"></span>' : running === g.id ? ic.stop : ic.play}</button></div>
        <div class="gname">${esc(g.name)}</div>
        <div class="gsub"><span>v${esc(v.version)}</span><span>&middot;</span><span>${size(v.size)}</span><span class="r${installed[g.id] ? " in" : ""}">${installed[g.id] ? "Installed" : "Not installed"}</span></div></div>`;
    }).join("") : `<div class="empty">${games.length ? "No games match." : "No games yet. Add one with tools/add_game.py"}</div>`;
  };
  cards();
  $("q").oninput = e => { query = e.target.value; cards(); };
}

/* ---------- 5. game page ---------- */
const EXT = {sh:"#7ee7c7", bin:"#b99cff", so:"#2fd6f0", pak:"#5aa7ff", json:"#ffc857", zip:"#b99cff", dll:"#2fd6f0", apk:"#ff6b81"};
function pGame(){
  const g = game(route.id); if (!g) return go("library");
  const vi = chosen[g.id] || 0, v = g.versions[vi], inst = installed[g.id], ms = mods(v), busy = job && job.id === g.id;
  const label = !inst ? "Install & Start" : inst === v.version ? "Start" : (vi === 0 ? "Update" : "Switch") + " & Start";
  const action = busy ? `<div class="prog"><i style="width:${job.pct}%"></i><span><span class="spin"></span>${esc(job.label)}</span></div>`
    : running === g.id ? `<button class="b red lg" data-play="${esc(g.id)}">${ic.stop}Stop</button>`
    : !entry(v) ? `<button class="b lg" disabled>${ic.alert}No run.sh in this pack</button>`
    : `<button class="b brand lg" data-play="${esc(g.id)}">${ic.play}${label}</button>`;
  page.innerHTML = `<div class="gh">${backdrop(g)}
      <div class="gicon">${art(g)}</div>
      <div class="ginfo"><h1>${esc(g.name)}</h1><p>${esc(g.description)}</p>
        <div class="metas">
          <span class="mono">${ic.box}${esc(g.package || g.id)}</span>
          <span>${ic.tag}v${esc(v.version)}${vi === 0 ? " (latest)" : ""}</span>
          <span>${ic.cal}${esc(v.date || "")}</span>
          <span>${ic.down}${size(v.size)}</span>
          ${running === g.id ? `<span class="g">${ic.play}Running</span>` : hasUpdate(g) ? `<span class="o">${ic.up}Update ready</span>` : inst ? `<span class="g">${ic.check}Installed v${esc(inst)}</span>` : ""}
        </div></div>
      <div class="gact">${action}<small>${inst ? "Installed: v" + esc(inst) : "Not installed yet"}</small></div>
    </div>
    <div class="tabs"><button data-tab="mods" class="${tab === "mods" ? "on" : ""}">Files<i>${ms.length}</i></button><button data-tab="versions" class="${tab === "versions" ? "on" : ""}">Versions<i>${g.versions.length}</i></button></div>
    ${tab === "mods" ? `<div class="tbl mods"><div class="th"><span></span><span>Name</span><span>File</span><span>Size</span><span>Role</span></div>
      ${ms.length ? ms.map(f => {
        const file = base(f.name), ext = file.includes(".") ? file.split(".").pop().toLowerCase() : "bin", r = role(f.name);
        const nice = file.replace(/\.[^.]+$/, "").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[_-]+/g, " ");
        return `<div class="tr"><i class="fi" style="background:${EXT[ext] || "#8fa9bd"}">${esc(ext.slice(0,4).toUpperCase())}</i><b>${esc(nice)}</b><span class="f">${esc(f.name)}</span><span>${size(f.size)}</span><span class="rl${r === "Start script" ? " s" : ""}">${r}</span></div>`;
      }).join("") : `<div class="tr" style="grid-template-columns:1fr"><span>This pack has no file list. Upload it again to see its files here.</span></div>`}</div>`
    : `<div class="tbl">${g.versions.map((x,i) => `<div class="vr${i === vi ? " sel" : ""}${i ? " old" : ""}">
        <div class="vb">${i === 0 ? "R" : "O"}</div>
        <div class="vm"><div class="t">v${esc(x.version)}${i === 0 ? '<em class="g">Latest</em>' : ""}${inst === x.version ? "<em>Installed</em>" : ""}</div><div class="n">${esc((x.notes || []).join("  /  ") || "No notes")}</div></div>
        <div class="d">${esc(x.date || "")}<br>${size(x.size)} &middot; ${esc((x.sha256 || "").slice(0,8))}</div>
        <button class="b sm${i === vi ? " brand" : ""}" data-ver="${i}">${i === vi ? ic.check + "Selected" : "Select"}</button></div>`).join("")}</div>`}`;
}

/* ---------- 6. settings ---------- */
function pSettings(){
  page.innerHTML = `<h1>Settings</h1><div class="set">
    <div class="box"><h3>Catalog</h3><div class="kv2">
      <div><span>Source</span><span>${esc(source())}</span></div>
      <div><span>Games</span><span>${M.games.length}</span></div>
      <div><span>Mod packs</span><span>${M.games.reduce((n,g) => n + g.versions.length, 0)}</span></div></div>
      <button class="b" data-act="reload">${ic.up}Reload catalog</button></div>
    <div class="box"><h3>Device</h3><div class="kv2">
      <div><span>Device</span><span>${esc(sys.device)}</span></div>
      <div><span>Android</span><span>${esc(sys.android)}</span></div>
      <div><span>Kernel</span><span>${esc(sys.kernel)}</span></div>
      <div><span>Superuser</span><span style="color:${rooted ? "var(--brand)" : "var(--orange)"}">${rooted ? "Granted" : "Not granted"}</span></div></div></div>
    <div class="box"><h3>${esc(CFG.name)}</h3><div class="kv2">
      <div><span>Version</span><span>v${esc(CFG.version)}</span></div>
      <div><span>Installed games</span><span>${Object.keys(installed).length}</span></div>
      <div><span>Catalog repo</span><span>${esc(repoSet ? CFG.repo : "not set")}</span></div></div>
      <button class="b red" data-act="reset">Clear installed packs</button></div></div>`;
}

/* ---------- start / stop ---------- */
let attempt = 0;
const FETCH = ["download", "verify", "extract"];
async function quietStop(g){ try { await backend.stop(g); } catch(e){} }
async function play(g){
  if (job) return;
  if (running === g.id){ await quietStop(g); running = null; render(); return; }
  if (!entry(ver(g))) return;
  start(g, ver(g));
}
async function cancel(){
  const g = job && game(job.id); if (!g) return;
  ++attempt; job = null; render();
  await quietStop(g);
}
function parseError(e){
  const text = String(e && e.message || e), m = text.match(/^([A-Z]+): ([\s\S]*)$/);
  return m ? {code:m[1], detail:m[2]} : {code:"", detail:text};
}
async function start(g, v){
  const my = gen, me = ++attempt, stale = () => gen !== my || me !== attempt;
  const all = FETCH.concat(["run", "wait"]);
  let steps = installed[g.id] === v.version ? ["run", "wait"] : all;
  const labels = {download:"Downloading " + base(v.zip), verify:"Verifying checksum", extract:"Extracting pack", run:"Running " + base(entry(v)) + " as root", wait:"Waiting for " + g.name};
  let fetches = 0, reruns = 0, fetchedAgain = false, note = "";
  if (running && running !== g.id) running = null;
  for (let i = 0; i < steps.length;){
    const kind = steps[i];
    job = {id: g.id, label: labels[kind] + note, pct: Math.round(100 * (i + .5) / steps.length)}; render();
    if (q.get("holdjob") && i === 1) await new Promise(() => {});
    try {
      await backend.task(kind, g, v);
      if (stale()) return;
      i++; continue;
    } catch(e){
      if (stale()) return;
      const {code, detail} = parseError(e);
      if (code === "MISSING" && !fetchedAgain){
        fetchedAgain = true; delete installed[g.id]; save(); steps = all; i = 0; continue;
      }
      if (FETCH.includes(kind) && code !== "BADPACK" && fetches < 2){
        note = " (try " + (++fetches + 1) + " of 3)"; i = 0;
        job = {id: g.id, label: "Retrying" + note, pct: 0}; render();
        await sleep(1200 * fetches); if (stale()) return; continue;
      }
      if (code === "FAILED" && reruns < 1){
        reruns++; note = " (second try)";
        await quietStop(g); if (stale()) return;
        i = steps.indexOf("run"); continue;
      }
      job = null; render();
      const pick = await problem(code, kind, detail);
      if (stale()) return;
      if (pick === "wait") continue;
      if (pick === "working") break;
      await quietStop(g); if (stale()) return;
      if (pick === "retry") return start(g, v);
      render(); return;
    }
  }
  rooted = true;
  installed[g.id] = v.version; save(); running = g.id; job = null; render();
}

/* ---------- problem popups ---------- */
function problem(code, kind, detail){
  const i = window.__ksRootInfo || {}, mgr = i.manager && i.manager !== "none found" ? i.manager : sys.manager && sys.manager !== "Simulated" && sys.manager !== "none found" ? sys.manager : "";
  let title, text, btns;
  if (code === "NOROOT"){
    rooted = false; shell();
    title = "Superuser missing";
    text = CFG.name + " no longer has root. Switch it back on in " + (mgr || "your root manager") + ", then try again.";
    btns = (mgr && backend.openManager ? [["manager", "Open " + mgr]] : []).concat([["root", "Try again"], ["close", "Close"]]);
  } else if (code === "STUCK"){
    title = "Start script looks stuck";
    text = "It has not reported that the mods loaded. If they work in the game, choose It's working.";
    btns = [["retry", "Try again"], ["wait", "Keep waiting"], ["working", "It's working"], ["close", "Stop"]];
  } else if (code === "MISSING"){
    title = "Pack files are missing";
    text = "The pack is not on this device and could not be downloaded again. Open the game page and start it again.";
    btns = [["retry", "Try again"], ["close", "Close"]];
  } else {
    title = FETCH.includes(kind) ? (code === "BADPACK" ? "This pack is broken" : kind === "extract" ? "Could not unpack" : "Download failed") : "Start script failed";
    text = code === "BADPACK" ? "Trying again will not help until a fixed version is uploaded." : FETCH.includes(kind) ? "It did not work after 3 tries. Check the connection and try again." : "The start script stopped with an error.";
    btns = code === "BADPACK" ? [["close", "Close"]] : [["retry", "Try again"], ["close", "Close"]];
  }
  return new Promise(res => {
    modal.innerHTML = `<div class="dlg" role="alertdialog" aria-label="${esc(title)}"><div class="hd">${ic.alert}${esc(title)}</div><div class="bd">
      <p style="margin-top:0">${esc(text)}</p>
      ${detail ? `<div class="why" style="text-align:left;margin:12px 0 0">${esc(detail)}</div>` : ""}
      <div class="ft" style="justify-content:flex-end;flex-wrap:wrap">${btns.map((b, n) => `<button class="b${n ? "" : " brand"}" data-pick="${b[0]}">${esc(b[1])}</button>`).join("")}</div></div></div>`;
    modal.classList.add("show");
    const close = v => { modal.classList.remove("show"); modal.innerHTML = ""; res(v); };
    modal.querySelectorAll("[data-pick]").forEach(b => b.onclick = async () => {
      const p = b.dataset.pick;
      if (p === "manager") return backend.openManager();
      close(p);
    });
    const again = modal.querySelector('[data-pick="root"]');
    if (again) again.onclick = async () => {
      modal.classList.remove("show"); modal.innerHTML = "";
      const ok = await rootDialog();
      if (ok){ rooted = true; shell(); }
      res(ok ? "retry" : "close");
    };
  });
}

// Back from another app: notice if root was switched off in the meantime.
let checking = false, lastCheck = 0;
async function watchRoot(){
  if (document.hidden || checking || !booted || !rooted || job || modal.classList.contains("show") || !backend.checkRoot || Date.now() - lastCheck < 5000) return;
  checking = true;
  try {
    if (!await backend.checkRoot() && !job && !modal.classList.contains("show")) await problem("NOROOT", "", "");
  } catch(e){}
  checking = false; lastCheck = Date.now();
}
addEventListener("focus", watchRoot); document.addEventListener("visibilitychange", watchRoot);

/* ---------- clicks ---------- */
stage.addEventListener("click", e => {
  const t = s => e.target.closest(s);
  let x;
  if ((x = t("[data-play]"))){ e.stopPropagation(); play(game(x.dataset.play)); }
  else if (t("[data-cancel]")) cancel();
  else if (t("[data-stop]")){ const g = game(running); if (g) play(g); }
  else if ((x = t("[data-game]"))) go("game", x.dataset.game);
  else if ((x = t("[data-go]"))) go(x.dataset.go);
  else if ((x = t("[data-f]"))){ filter = x.dataset.f; render(); }
  else if ((x = t("[data-tab]"))){ tab = x.dataset.tab; render(); }
  else if ((x = t("[data-ver]"))){ chosen[route.id] = +x.dataset.ver; render(); }
  else if ((x = t("[data-act]"))){
    if (x.dataset.act === "reset"){ installed = {}; running = null; save(); render(); }
    else loadManifest().then(m => { setCatalog(m); render(); }).catch(() => {});
  }
});

/* ---------- go ---------- */
(async function(){
  fit();
  sys = await backend.info();
  const s = q.get("screen");
  if (s === "su"){ pWelcome(); $("boot").click(); }
  else if (s === "denied"){ if (q.get("mgr")) window.__ksRootInfo = {ok:false, manager:"SukiSU Ultra", canOpen:true, detail:"su: Permission denied; /system/bin/su: exit 1"}; pWelcome(true); }
  else if (s === "boot") pBoot();
  else if (s === "library" || s === "game"){
    try {
      setCatalog(await loadManifest()); rooted = booted = true;
      if (s === "game" && M.games.length){ const g = M.games[+q.get("sel") || 0]; route = {name:"game", id:g.id}; tab = q.get("tab") || "mods"; render(); if (q.get("start")) play(g); }
      else go("library");
    } catch(e){ pBoot(); }
  } else pWelcome();
})();
