"use strict";
const CFG = Object.assign({name:"Kestrel",tagline:"Mod shelf",version:"2.1.9",repo:"",branch:"main",backendUrl:""}, window.KESTREL_CONFIG||{});
const SERVER = window.KestrelBridge ? String(CFG.backendUrl || "").replace(/\/+$/, "") : "";   // license server (kestrel/backend) in the real APK only; the website and preview simulate the bridge and stay offline
const $ = id => document.getElementById(id);
const stage = $("stage"), page = $("page"), dock = $("dock"), sheetWrap = $("sheetWrap"), toastEl = $("toast");
const q = new URLSearchParams(location.search);
if (q.get("shot")) stage.classList.add("noanim");   // still preview screenshots (preview.py --shots)
const sleep = ms => new Promise(r => setTimeout(r, ms));
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const svg = p => '<svg viewBox="0 0 24 24" aria-hidden="true">' + p + "</svg>";
const ic = {
  home: svg('<path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path d="M9.5 21v-6h5v6"/>'),
  cards: svg('<rect x="8.5" y="3.5" width="12" height="14" rx="2"/><path d="M5.5 7.5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2"/>'),
  gear: svg('<circle cx="12" cy="12" r="3.2"/><path d="M12 2.8v2.4M12 18.8v2.4M4.9 4.9l1.7 1.7M17.4 17.4l1.7 1.7M2.8 12h2.4M18.8 12h2.4M4.9 19.1l1.7-1.7M17.4 6.6l1.7-1.7"/>'),
  play: svg('<path d="M8 5.2v13.6L19 12z" fill="currentColor" stroke="none"/>'),
  stop: svg('<rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor" stroke="none"/>'),
  arrow: svg('<path d="M19 12H5M11 6l-6 6 6 6"/>'),
  chev: svg('<path d="M9 6l6 6-6 6"/>'),
  search: svg('<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>'),
  check: svg('<path d="M5 12.5l4.5 4.5L19 7"/>'),
  warn: svg('<path d="M12 3.5 21.5 20h-19z"/><path d="M12 9.5v4.5M12 17.2v.1"/>'),
  lock: svg('<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>'),
  refresh: svg('<path d="M20 11a8 8 0 0 0-14.3-4.2M4 4v4h4M4 13a8 8 0 0 0 14.3 4.2M20 20v-4h-4"/>'),
  trash: svg('<path d="M4 7h16M9 7V4.5h6V7M6.5 7l.8 12.5a1.5 1.5 0 0 0 1.5 1.4h6.4a1.5 1.5 0 0 0 1.5-1.4L18 7M10 11v6M14 11v6"/>')
};
const LOGO = '<img src="icon.png" alt="">';

/* ---------- bridge ----------
   Everything the UI needs from the device goes through here. The APK provides
   window.KestrelBridge (see native.js); this fallback only simulates it.
   License states for preview: ?lic=ok (default), none, locked, bad. */
const PREVIEW_KEYFILE = "/storage/emulated/0/Android/data/com.kestrel.loader/files/kestrel.key";
let demoLic = q.get("lic") || "ok";   // preview key state; activating a key changes it to ok
const backend = window.KestrelBridge || {
  async info(){ return {device:"Preview device", android:"14", kernel:"5.15.137-android14", manager:"Simulated"}; },
  async openManager(){ await sleep(100); return true; },
  async requestRoot(){
    await sleep(700);
    if (q.get("fail")){ window.__ksRootInfo = {ok:false, manager:"SukiSU Ultra", canOpen:true, detail:"su: Permission denied"}; return false; }
    return true;
  },
  async license(action, key){
    await sleep(200);
    const H = "A1B2-C3D4-E5F6-0718", K = "7F3A-9C2E-51D0-4B68", B = "9F3C-7A21-55B0-DE14";
    if (action === "activate"){
      const t = String(key || "").trim();
      const ok = {state:"ok", keyId:K, note:"Preview buyer", hwid:H, bound:H, detail:"", file:PREVIEW_KEYFILE};
      if (/^KST1\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(t) || /^KESTREL-KEY-1\n/.test(t + "\n")){
        if (/locked/i.test(t)) return {state:"locked", keyId:K, note:"Other buyer", hwid:H, bound:B, detail:"This key is locked to another headset.", file:PREVIEW_KEYFILE};
        demoLic = "ok";   // like the real app: the key is now saved on this headset
        return ok;
      }
      return {state:"bad", hwid:H, detail:"That is not a Kestrel key.", file:PREVIEW_KEYFILE};
    }
    const s = demoLic;
    if (s === "none") return {state:"none", hwid:H, detail:"No key file on this headset yet.", file:PREVIEW_KEYFILE};
    if (s === "locked") return {state:"locked", keyId:K, note:"Other buyer", hwid:H, bound:B, detail:"This key is locked to another headset.", file:PREVIEW_KEYFILE};
    if (s === "bad") return {state:"bad", hwid:H, detail:"The key file was changed or damaged.", file:PREVIEW_KEYFILE};
    return {state:"ok", keyId:K, note:"Preview buyer", hwid:H, bound:H, detail:"", file:PREVIEW_KEYFILE};
  },
  async task(kind){
    await sleep({download:850, verify:350, extract:450, run:700, restore:800, uninstall:900}[kind] || 300);
    const e = q.get("err"), at = {noroot:"run", stuck:"run", failed:"run", missing:"run", download:"download", badpack:"extract"}[e];
    if (at === kind && (this.failed = (this.failed || 0) + 1) <= (+q.get("times") || 99))
      throw new Error(e === "download" ? "Download failed (HTTP 500)" : e.toUpperCase() + ": simulated " + e);
    if (kind === "run" && lic && lic.state !== "ok")
      throw new Error(lic.state === "locked" ? "KEYLOCK: This key is locked to another headset." : lic.state === "bad" ? "KEYBAD: The key file is not valid." : "NOKEY: No key on this headset.");
  },
  async stop(){ await sleep(120); },
  async checkRoot(){ return q.get("err") !== "gone"; }
};

/* ---------- state ---------- */
let sys = {}, rooted = false, ready = false, loadErr = false, M = null, gen = 0;
let lic = null;   // license status from the bridge: state ok / locked / bad / none
async function refreshLicense(){
  if (!backend.license) return;
  try { lic = await backend.license("status"); } catch(e){ if (!lic) lic = {state:"none", detail:String(e && e.message || e)}; }
  if (SERVER && lic && lic.state === "ok") await serverStatus();
}
/* ---------- license server (APK only: needs the native bridge and CFG.backendUrl; empty = offline) ---------- */
async function serverCall(path, body){
  if (!SERVER) return null;
  const ctl = typeof AbortController === "function" ? new AbortController() : null;
  const timer = ctl ? setTimeout(() => ctl.abort(), 4000) : 0;
  try {
    const r = await fetch(SERVER + "/api/" + path, {method: body ? "POST" : "GET", headers: body ? {"Content-Type":"application/json"} : undefined, body: body ? JSON.stringify(body) : undefined, signal: ctl ? ctl.signal : undefined});
    return await r.json();
  } catch(e){ return null; } finally { if (timer) clearTimeout(timer); }
}
async function serverStatus(){
  if (!SERVER || !lic || lic.state !== "ok" || !lic.keyId) return null;
  const s = await serverCall("license/status?key_id=" + encodeURIComponent(lic.keyId) + "&hwid=" + encodeURIComponent(lic.hwid || ""));
  if (s && s.state) lic.server = s.state;
  return s;
}
let route = {name:"home"}, filter = "all", query = "", tab = "pack";
let running = null, job = null, sheetOpen = false;
let installed = {};
try { installed = JSON.parse(localStorage.getItem("kestrel.installed") || "{}"); } catch(e){}
// Games whose stock files were put back with Restore stock files (until the next Launch).
let restored = {};
try { restored = JSON.parse(localStorage.getItem("kestrel.restored") || "{}"); } catch(e){}
const chosen = {};
const save = () => { try { localStorage.setItem("kestrel.installed", JSON.stringify(installed)); } catch(e){} };
const saveRestored = () => { try { localStorage.setItem("kestrel.restored", JSON.stringify(restored)); } catch(e){} };
const size = n => n == null ? "" : n >= 1048576 ? (n/1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n/1024)) + " KB";
const base = p => String(p || "").split("/").pop();
const repoSet = !!(CFG.repo && !/YOUR_GITHUB_USER/.test(CFG.repo));
const source = () => repoSet ? "github.com/" + CFG.repo : "Local preview";
const game = id => M && M.games.find(g => g.id === id);
const ver = g => g.versions[chosen[g.id] || 0];
const hasUpdate = g => !!(installed[g.id] && g.versions[0] && installed[g.id] !== g.versions[0].version);
// A pack can put its stock game files back when its catalog version says "restore": true.
// The app then runs "run.sh --restore" as root (no shell needed).
const instVer = g => (installed[g.id] && (g.versions || []).find(x => x.version === installed[g.id])) || null;
const canRestore = g => { const iv = instVer(g); return !!(iv && iv.restore); };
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
      m.games = (m.games || []).filter(g => g && g.id);   // a game with no mod packs yet stays listed
      m.games.forEach(g => { if (!Array.isArray(g.versions)) g.versions = []; });
      // The shelf is always in ABC order by game name, even when a catalog file is not.
      m.games.sort((a, b) => String(a.name || a.id).localeCompare(String(b.name || b.id), "en", {sensitivity:"base"}));
      return m;
    } catch(e){}
  }
  throw new Error("Could not load games.json");
}
// Versions can be added or deleted between loads, so a picked position from the old list is dropped.
// An installed record that no longer matches a version in the catalog (a removed game or edition) is dropped too:
// a game with no packs yet must never show an "Installed" stamp from an old, removed pack.
function pruneInstalled(){
  let changed = false, rchanged = false;
  for (const id in installed){
    const g = M.games.find(x => x.id === id);
    if (!g || !g.versions.some(v => v.version === installed[id])){ delete installed[id]; changed = true; }
  }
  for (const id in restored){
    if (restored[id] !== installed[id]){ delete restored[id]; rchanged = true; }
  }
  if (changed) save();
  if (rchanged) saveRestored();
}
function setCatalog(m){ M = m; for (const k in chosen) delete chosen[k]; pruneInstalled(); }
const coverUrl = g => g.cover ? new URL(g.cover, M.base).href : "";
const preload = g => new Promise(res => { if (!g || !g.cover) return res(); const i = new Image(); i.onload = i.onerror = res; i.src = coverUrl(g); setTimeout(res, 4000); });
const hue = g => { let h = 0; for (const c of g.id) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
function art(g){
  const h = hue(g);
  return `<div class="art"><div class="ph" style="background:linear-gradient(135deg,hsl(${h},48%,34%),hsl(${(h + 48) % 360},52%,13%))">${esc(g.name.split(/\s+/).map(w => w[0]).join("").slice(0,2).toUpperCase())}</div>${g.cover ? `<img src="${esc(coverUrl(g))}" alt="" onerror="this.remove()">` : ""}</div>`;
}
function reveal(){ page.classList.remove("reveal"); void page.offsetWidth; page.classList.add("reveal"); clearTimeout(reveal.t); reveal.t = setTimeout(() => page.classList.remove("reveal"), 1100); }

/* ---------- toast + sheets ---------- */
let toastT = 0;
function toast(msg){
  toastEl.textContent = msg; toastEl.classList.add("on");
  clearTimeout(toastT); toastT = setTimeout(() => toastEl.classList.remove("on"), 3000);
}
function sheetShell(html, role){
  sheetWrap.innerHTML = `<div class="scrim"></div><aside id="sheet" role="${role || "dialog"}" aria-modal="true">${html}</aside>`;
  sheetWrap.classList.add("on"); sheetOpen = true;
  return $("sheet");
}
function closeSheet(){ sheetWrap.classList.remove("on"); sheetWrap.innerHTML = ""; sheetOpen = false; }

/* ---------- shell: top brand row + bottom dock ---------- */
const rootChip = () => rooted
  ? `<span class="chip on" title="Superuser is on">${ic.lock}<i class="dot"></i>Root on</span>`
  : `<button class="chip" data-root title="Allow root access">${ic.lock}<i class="dot"></i>Root off</button>`;
function topbar(){
  return `<header class="top">
    <div class="brand"><span class="mark">${LOGO}</span><div><h1>${esc(CFG.name)}</h1><span class="ver">v${esc(CFG.version)} &middot; ${esc(CFG.tagline)}</span></div></div>
    <div class="top-act">${rootChip()}</div></header>`;
}
function shell(){
  const active = route.name === "game" ? "games" : route.name;
  const live = !!(job || running);
  dock.innerHTML = [["home","Home",ic.home],["games","Games",ic.cards],["system","System",ic.gear]].map(([k, label, icon]) =>
    `<button class="dbtn${active === k ? " on" : ""}" data-go="${k}">${icon}<span>${label}</span>${k === "games" && live ? '<i class="live"></i>' : ""}</button>`).join("");
}
function go(name, id){
  closeSheet();
  route = {name, id}; render(); page.scrollTop = 0; reveal();
  if (name === "system"){
    const before = JSON.stringify(lic);
    refreshLicense().then(() => { if (route.name === "system" && !sheetOpen && JSON.stringify(lic) !== before) render(); });
  }
}
function render(){
  shell();
  if (route.name === "games") pGames();
  else if (route.name === "game") pStage();
  else if (route.name === "system") pSystem();
  else pHome();
}

/* ---------- home: spotlight + shelf ---------- */
function pHome(){
  if (!M){
    page.innerHTML = topbar() + (loadErr
      ? `<div class="state"><b>Could not load the catalog.</b><span>Check the connection or the repository in config.js, then try again.</span><button class="b ember" data-act="reload">${ic.refresh}Try again</button></div>`
      : `<div class="state"><div class="spin"></div><b>Loading the shelf...</b><span>Reading the catalog.</span></div>`);
    return;
  }
  const games = M.games;
  if (!games.length){
    page.innerHTML = topbar() + `<div class="state"><b>The shelf is empty.</b><span>Add a game with tools/add_game.py, or reload the catalog in System.</span><button class="b ember" data-act="reload">${ic.refresh}Reload catalog</button></div>`;
    return;
  }
  const f = game(running) || (job && game(job.id)) || games.find(g => installed[g.id] && g.versions.length) || games.find(g => g.versions.length) || games[0];
  const fv = ver(f), fBusy = job && job.id === f.id, fInst = installed[f.id];
  const spotBtn = fBusy ? `<button class="b ember lg" disabled><span class="spin"></span>${esc(job.label)}</button>`
    : running === f.id ? `<button class="b rose lg" data-play="${esc(f.id)}">${ic.stop}Stop</button>`
    : !fv ? `<button class="b lg" disabled>${f.comingSoon ? "Coming soon" : "No packs yet"}</button>`
    : `<button class="b ember lg" data-play="${esc(f.id)}">${ic.play}${!fInst ? "Install &amp; launch" : fInst === fv.version ? "Launch" : "Update &amp; launch"}</button>`;
  page.innerHTML = topbar() + `
    <section class="spot">
      <div class="spot-body">
        <div class="eyebrow"><i></i>${running === f.id ? "On stage now" : installed[f.id] ? "Ready on your shelf" : "Tonight's pick"}</div>
        <h2>${esc(f.name)}</h2>
        <p>${esc(f.description || "")}</p>
        <div class="cta">${spotBtn}<button class="lnk" data-game="${esc(f.id)}">Look inside ${ic.chev}</button></div>
      </div>
      <div class="polaroid">${art(f)}<div class="cap"><span>${esc(f.name)}</span><span>${fv ? "v" + esc(fv.version) : f.comingSoon ? "Coming soon" : "No packs yet"}</span></div></div>
    </section>
    <div class="sec-head">
      <h3>On the shelf</h3><span class="count">${games.length} game${games.length === 1 ? "" : "s"}</span>
      <div class="tools">
        <label class="sfield">${ic.search}<input id="q" placeholder="Find a game" value="${esc(query)}" spellcheck="false"></label>
        ${[["all","All"],["installed","Installed"],["updates","Updates"]].map(([k, l]) => `<button class="fbtn${filter === k ? " on" : ""}" data-f="${k}">${l}</button>`).join("")}
      </div>
    </div>
    <div class="shelf" id="shelf"></div>`;
  drawShelf();
  const qi = $("q"); if (qi) qi.oninput = e => { query = e.target.value; drawShelf(); };
  preload(f);
}
function drawShelf(){
  const box = $("shelf"); if (!box || !M) return;
  const vis = M.games.filter(g => (filter === "all" || (filter === "installed" ? installed[g.id] : hasUpdate(g))) && g.name.toLowerCase().includes(query.toLowerCase()));
  box.innerHTML = vis.length ? vis.map((g, i) => card(g, i)).join("")
    : `<div class="empty">${M.games.length ? "Nothing on this shelf. Try another filter or name." : "No games yet. Add one with tools/add_game.py"}</div>`;
}
function card(g, i){
  const v = g.versions[0], busy = job && job.id === g.id, isRun = running === g.id, soon = !v && g.comingSoon;
  const stamp = isRun ? '<span class="stamp run">Running</span>' : hasUpdate(g) ? '<span class="stamp upd">Update</span>' : soon ? '<span class="stamp">Coming soon</span>' : installed[g.id] ? '<span class="stamp">Installed</span>' : "";
  // A game with no mod packs yet has no play button and says so.
  const btn = v ? `<button class="play${isRun ? " stop" : ""}" data-play="${esc(g.id)}" title="${isRun ? "Stop" : "Launch"}">${busy ? '<span class="spin"></span>' : isRun ? ic.stop : ic.play}</button>` : "";
  const sub = v ? `<span>v${esc(v.version)}</span><span>&middot;</span><span>${size(v.size)}</span><span class="st${installed[g.id] ? "" : " off"}">${installed[g.id] ? "Ready" : "Not installed"}</span>` : soon ? `<span>Coming soon</span>` : `<span>No packs yet</span>`;
  return `<article class="card" style="--i:${i}" data-game="${esc(g.id)}">
    <div class="cover">${art(g)}${stamp}${btn}</div>
    <h4>${esc(g.name)}</h4>
    <div class="sub">${sub}</div>
  </article>`;
}

/* ---------- all games ---------- */
function pGames(){
  const nAll = M ? M.games.length : 0, nInst = M ? M.games.filter(g => installed[g.id]).length : 0, nUpd = M ? M.games.filter(hasUpdate).length : 0;
  page.innerHTML = topbar() + `
    <div class="pagehead">
      <div><h2 class="big">All <em>games</em></h2><p class="lede">Every pack in the catalog. Open one to see its files, editions and launch button.</p></div>
      <div class="tools"><label class="sfield">${ic.search}<input id="q" placeholder="Find a game" value="${esc(query)}" spellcheck="false"></label></div>
    </div>
    <div class="filters line">${[["all","All",nAll],["installed","Installed",nInst],["updates","Updates",nUpd]].map(([k, l, n]) => `<button class="fbtn${filter === k ? " on" : ""}" data-f="${k}">${l}<b>${n}</b></button>`).join("")}</div>
    ${M ? `<div class="shelf" id="shelf"></div>` : loadErr
      ? `<div class="state"><b>Could not load the catalog.</b><span>Check the connection or the repository in config.js, then try again.</span><button class="b ember" data-act="reload">${ic.refresh}Try again</button></div>`
      : `<div class="state"><div class="spin"></div><b>Loading the shelf...</b><span>Reading the catalog.</span></div>`}`;
  if (!M) return;
  drawShelf();
  const qi = $("q"); if (qi) qi.oninput = e => { query = e.target.value; drawShelf(); };
}

/* ---------- stage (game page) ---------- */
const EXT = {sh:"#ffd27a", bin:"#c99cff", so:"#ffa66b", pak:"#93d9b2", json:"#ffcf70", zip:"#c99cff", dll:"#ffa66b", apk:"#ff6574"};
function pStage(){
  if (!M) return go("home");
  const g = game(route.id); if (!g) return go("games");
  const vi = chosen[g.id] || 0, v = g.versions[vi] || null, inst = installed[g.id], ms = v ? mods(v) : [], busy = job && job.id === g.id;
  const vv = v ? v.version : "";
  const label = !inst ? "Install & launch" : inst === vv ? "Launch" : (vi === 0 ? "Update" : "Switch") + " & launch";
  const action = busy ? `<div class="prog"><div class="plabel"><span class="spin"></span><span>${esc(job.label)}</span><b>${job.pct}%</b></div><div class="ptrack"><i style="width:${job.pct}%"></i></div></div>`
    : running === g.id ? `<button class="b rose lg" data-play="${esc(g.id)}">${ic.stop}Stop</button>`
    : !v ? `<button class="b lg" disabled>${g.comingSoon ? "Coming soon" : "No packs yet"}</button>`
    : !entry(v) ? `<button class="b lg" disabled>${ic.warn}No run.sh in this pack</button>`
    : `<button class="b ember lg" data-play="${esc(g.id)}">${ic.play}${label}</button>`;
  const meta = v ? `<span>v${esc(vv)}${vi === 0 ? " &middot; latest" : ""}</span>${v.date ? `<span>${esc(v.date)}</span>` : ""}<span>${size(v.size)}</span>` : `<span>${g.comingSoon ? "Coming soon" : "No packs yet"}</span>`;
  page.innerHTML = topbar() + `
    <button class="back" data-go="games">${ic.arrow}All games</button>
    <section class="stage">
      <div class="frame">${art(g)}<div class="cap"><span>${esc(g.name)}</span><span>${v ? "v" + esc(vv) : g.comingSoon ? "Coming soon" : "No packs yet"}</span></div></div>
      <div class="sinfo">
        <div class="eyebrow"><i></i>${running === g.id ? "On stage now" : inst && v && inst === vv ? "On your shelf" : hasUpdate(g) ? "Update waiting" : "In the catalog"}</div>
        <h1>${esc(g.name)}</h1>
        <p class="desc">${esc(g.description || "")}</p>
        <div class="tickets">
          <span>${esc(g.package || g.id)}</span>
          ${meta}
          ${running === g.id ? `<span class="ok">Running</span>` : hasUpdate(g) ? `<span class="warn">Update ready</span>` : inst ? (restored[g.id] === inst ? `<span class="warn">Stock files</span>` : `<span class="ok">Installed v${esc(inst)}</span>`) : ""}
        </div>
      </div>
      <div class="sact">${action}${busy ? `<button class="b sm" data-cancel>Cancel</button>` : ""}${!busy && canRestore(g) ? `<button class="b sm" data-restore="${esc(g.id)}">${ic.refresh}Restore stock files</button>` : ""}${!busy && inst ? `<button class="b sm rose" data-uninstall="${esc(g.id)}">${ic.trash}Uninstall</button>` : ""}<small>${inst ? (restored[g.id] === inst ? "Stock files in place: v" + esc(inst) : "Installed: v" + esc(inst)) : "Not installed yet"}</small></div>
    </section>
    ${!v ? `<div class="files"><div class="empty">${g.comingSoon ? `${esc(g.name)} mods are coming soon. Check back here later.` : `No mod packs for ${esc(g.name)} yet. When a pack is added to the catalog, it shows up here.`}</div></div>` : `
    <div class="tabs2">
      <button class="tab${tab === "pack" ? " on" : ""}" data-tab="pack">Pack files <b>${ms.length}</b></button>
      <button class="tab${tab === "editions" ? " on" : ""}" data-tab="editions">Editions <b>${g.versions.length}</b></button>
    </div>
    ${tab === "pack" ? `<div class="files">${ms.length ? ms.map(fileCard).join("") : `<div class="empty">This pack has no file list. Upload it again to see its files here.</div>`}</div>`
    : `<div class="eds">${g.versions.map((x, i) => `<div class="ed${i === vi ? " sel" : ""}">
        <div class="vno">v${esc(x.version)}</div>
        <div class="vbody"><div class="vt">${esc(x.version)}${i === 0 ? '<span class="tag">Latest</span>' : ""}${inst === x.version ? '<span class="tag inst">Installed</span>' : ""}</div>
          <div class="vn">${esc((x.notes || []).join(" / ") || "No notes")}</div></div>
        <div class="vd">${esc(x.date || "")}<br>${size(x.size)} &middot; ${esc((x.sha256 || "").slice(0, 8))}</div>
        <button class="b sm${i === vi ? " picked" : ""}" data-ver="${i}">${i === vi ? ic.check + "Selected" : "Select"}</button>
      </div>`).join("")}</div>`}`}`;
}
function fileCard(f){
  const file = base(f.name), ext = file.includes(".") ? file.split(".").pop().toLowerCase() : "bin", r = role(f.name);
  const nice = file.replace(/\.[^.]+$/, "").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[_-]+/g, " ");
  return `<div class="file"><i class="ext" style="background:${EXT[ext] || "#d9b99a"}">${esc(ext.slice(0, 4).toUpperCase())}</i>
    <div class="nm"><b>${esc(nice)}</b><span>${esc(f.name)} &middot; ${size(f.size)}</span></div>
    <span class="rt${r === "Start script" ? " s" : ""}">${r}</span></div>`;
}

/* ---------- system ---------- */
function licInfo(L){
  L = L || {state:"none"};
  const map = {
    ok: ["Locked to this headset", "var(--sage)", "This key is locked to this headset. Mods will not start if the key file is deleted."],
    locked: ["Locked to another headset", "#ffa3ac", "This key file belongs to a different headset. Paste your own key from your email."],
    bad: ["Key is not valid", "#ffa3ac", "The key file is damaged or is not a Kestrel key. Paste your key from your email again."],
    none: ["No key yet", "var(--honey)", "Paste the key from your email and press Activate. Or copy kestrel.key into the key file path above with SideQuest, then press Check again."]
  };
  return map[L.state] || ["Checking...", "var(--honey)", ""];
}
function pSystem(){
  const mgr = sys.manager && sys.manager !== "Simulated" ? sys.manager : "";
  const gamesN = M ? M.games.length : "-", packsN = M ? M.games.reduce((n, g) => n + g.versions.length, 0) : "-";
  const L = lic || {state:"none"}, li = licInfo(L);
  page.innerHTML = topbar() + `
    <div class="pagehead"><div><h2 class="big">The <em>engine</em> room</h2><p class="lede">Device, catalog, license and superuser state.</p></div></div>
    <div class="sys">
      <div class="panel lic"><h3>License</h3><div class="rows">
          <div><span>Status</span><b style="color:${li[1]}">${li[0]}</b></div>
          ${L.server ? `<div><span>Server</span><b style="color:${L.server === "ok" ? "var(--sage)" : "var(--honey)"}">${esc({"ok":"Active","none":"Not on server yet","locked":"Locked to another headset","revoked":"Revoked","bad":"Refused"}[L.server] || L.server)}</b></div>` : ""}
          <div><span>Key ID</span><b>${esc(L.keyId || "None")}</b></div>
          ${L.state === "locked" && L.bound ? `<div><span>Locked to</span><b>${esc(L.bound)}</b></div>` : ""}
          <div><span>This headset</span><b>${esc(L.hwid || "Unknown")}</b></div>
          <div><span>Key file</span><b>${esc(L.file || "kestrel.key")}</b></div></div>
        ${L.note ? `<p class="licnote">Key note: ${esc(L.note)}</p>` : ""}
        <label class="keybox"><span>Paste your key</span><textarea id="keyin" rows="2" placeholder="KST1..." spellcheck="false" autocomplete="off" autocapitalize="off"></textarea></label>
        <button class="b ember" data-act="activate">${ic.check}Activate key</button><button class="b" data-act="keycheck">${ic.refresh}Check again</button>
        <p class="licnote">${esc(li[2])}</p></div>
      <div class="panel"><h3>Superuser</h3><div class="rows">
          <div><span>State</span><b style="color:${rooted ? "var(--sage)" : "var(--honey)"}">${rooted ? "Granted" : "Not granted"}</b></div>
          <div><span>Manager</span><b>${esc(mgr || "Not found yet")}</b></div>
          <div><span>Requested UID</span><b>0 (root)</b></div></div>
        ${rooted ? "" : `<button class="b ember" data-root>${ic.lock}Allow root access</button>`}
        ${mgr && backend.openManager ? `<button class="b" data-act="manager">Open ${esc(mgr)}</button>` : ""}</div>
      <div class="panel"><h3>Catalog</h3><div class="rows">
          <div><span>Source</span><b>${esc(source())}</b></div>
          <div><span>Games</span><b>${gamesN}</b></div>
          <div><span>Mod packs</span><b>${packsN}</b></div></div>
        <button class="b" data-act="reload">${ic.refresh}Reload catalog</button></div>
      <div class="panel"><h3>Device</h3><div class="rows">
          <div><span>Device</span><b>${esc(sys.device || "Unknown")}</b></div>
          <div><span>Android</span><b>${esc(sys.android || "Unknown")}</b></div>
          <div><span>OS build</span><b>${esc(sys.kernel || "Unknown")}</b></div></div></div>
      <div class="panel"><h3>${esc(CFG.name)}</h3><div class="rows">
          <div><span>Version</span><b>v${esc(CFG.version)}</b></div>
          <div><span>Installed games</span><b>${Object.keys(installed).length}</b></div>
          <div><span>Catalog repo</span><b>${esc(repoSet ? CFG.repo : "not set")}</b></div></div>
        <button class="b rose" data-act="reset">Clear installed packs</button></div>
    </div>`;
}

/* ---------- superuser sheet ---------- */
function deniedText(){
  const i = window.__ksRootInfo || {};
  if (!i.manager) return "Superuser was denied. Packs cannot be installed without root.";
  if (i.manager === "none found") return "No root manager found. Install SukiSU, KernelSU or Magisk first.";
  if (/Magisk/.test(i.manager)) return "Superuser was denied. Allow " + CFG.name + " in " + i.manager + ", then try again.";
  return i.manager + " has not granted root yet. Open it, switch on " + CFG.name + " under Superuser, then try again.";
}
function rootSheet(startMode){
  return new Promise(res => {
    let state = startMode === "refused" ? "refused" : "ask", busy = false, done = false;
    const mgrName = () => { const i = window.__ksRootInfo || {}; return i.manager || (sys.manager && sys.manager !== "Simulated" ? sys.manager : "") || "your root manager"; };
    const finish = ok => {
      if (done) return; done = true;
      removeEventListener("focus", retryOnReturn); document.removeEventListener("visibilitychange", retryOnReturn);
      closeSheet();
      if (ok){ rooted = true; render(); }
      res(ok);
    };
    const appRow = `<div class="s-app">${LOGO}<div><b>${esc(CFG.name)}</b><span>com.kestrel.loader</span></div></div>`;
    const show = (title, body) => sheetShell(`<div class="s-kick">Superuser request</div><h2 class="s-title">${title}</h2>${body}`, "dialog");
    const ask = () => {
      state = "ask";
      show(`Let Kestrel<br><em>in?</em>`, `${appRow}
        <p class="s-p">Kestrel copies pack files into the game and starts its <b>run.sh</b> as root. Without root a pack cannot load.</p>
        <div class="s-kv"><div><span>Requested UID</span><span>0 (root)</span></div><div><span>Manager</span><span>${esc(mgrName())}</span></div></div>
        <p class="s-note">You can change this later in your root manager.</p>
        <div class="s-ft"><span class="grow"></span><button class="pb" id="dn">Not now</button><button class="pb go" id="ok">${ic.check}Allow root</button></div>`);
      $("dn").onclick = () => finish(false);
      $("ok").onclick = tryRoot;
    };
    const tryRoot = async () => {
      if (busy || done) return; busy = true; state = "wait";
      show("Asking<br><em>" + esc(mgrName()) + "</em>", `${appRow}
        <p class="s-p">If your root manager opens its own window, allow ${esc(CFG.name)} there.</p>
        <div class="s-ft"><span class="spin"></span><span class="s-note grow" style="margin:0">Waiting for an answer...</span><button class="pb" id="cn">Cancel</button></div>`);
      $("cn").onclick = () => finish(false);
      let ok = false;
      try { ok = await backend.requestRoot(); } catch(e){ window.__ksRootInfo = {detail: String(e && e.message || e)}; }
      busy = false;
      if (done || state !== "wait") return;
      if (ok){ finish(true); return; }
      refused();
    };
    const refused = () => {
      state = "refused";
      const i = window.__ksRootInfo || {};
      show("Root is<br><em>off.</em>", `${appRow}
        <p class="s-p">${esc(deniedText())}</p>
        ${i.detail ? `<div class="s-why">${esc(i.detail)}</div>` : ""}
        <p class="s-note">Kestrel checks again by itself when you come back to the app.</p>
        <div class="s-ft">
          ${i.canOpen && backend.openManager ? `<button class="pb" id="om">Open ${esc(i.manager || mgrName())}</button>` : ""}
          <span class="grow"></span><button class="pb" id="cl">Close</button><button class="pb go" id="ag">Try again</button></div>`);
      if ($("om")) $("om").onclick = () => backend.openManager && backend.openManager();
      $("ag").onclick = tryRoot; $("cl").onclick = () => finish(false);
    };
    const retryOnReturn = () => { if (state === "refused" && !document.hidden && !done) tryRoot(); };
    addEventListener("focus", retryOnReturn); document.addEventListener("visibilitychange", retryOnReturn);
    if (state === "refused") refused(); else ask();
  });
}

/* ---------- launch pipeline ---------- */
let launchSeq = 0;
const FETCH = ["download", "verify", "extract"];
async function quietStop(g){ try { await backend.stop(g); } catch(e){} }
async function ensureRoot(){
  if (rooted) return true;
  const ok = await rootSheet();
  if (ok){ rooted = true; return true; }
  toast("Root access is off. A pack cannot start without it.");
  return false;
}
async function play(g){
  if (!g || job) return;
  if (running === g.id){ await quietStop(g); running = null; render(); return; }
  const v = ver(g);
  if (!v){ toast("No mod packs for " + g.name + " yet."); return; }
  if (!entry(v)){ toast("This pack has no run.sh, so it cannot start."); return; }
  // The license key must be on this headset and locked to it. The app checks again before run.sh.
  await refreshLicense();
  if (!lic || lic.state !== "ok"){
    const code = lic && lic.state === "locked" ? "KEYLOCK" : lic && lic.state === "bad" ? "KEYBAD" : "NOKEY";
    const pick = await problem(code, "run", code === "NOKEY" && lic && lic.file ? "Key file: " + lic.file : "");
    if (pick === "license") go("system");
    else if (pick === "retry") return play(g);
    return;
  }
  if (!await ensureRoot()) return;
  if (route.name !== "game" || route.id !== g.id){ route = {name:"game", id:g.id}; render(); page.scrollTop = 0; reveal(); }
  start(g, v);
}
async function cancel(){
  const g = job && game(job.id); if (!g) return;
  ++launchSeq; job = null; render();
  await quietStop(g);
}
function parseError(e){
  const text = String(e && e.message || e), m = text.match(/^([A-Z]+): ([\s\S]*)$/);
  return m ? {code:m[1], detail:m[2]} : {code:"", detail:text};
}
async function start(g, v){
  const my = gen, me = ++launchSeq, stale = () => gen !== my || me !== launchSeq;
  // Install and start the pack, then hand control back at once. run.sh starts the game
  // and the root bypass, so the app no longer sits on a "Waiting for <game>" step.
  const all = FETCH.concat(["run"]);
  let steps = installed[g.id] === v.version ? ["run"] : all;
  const labels = {download:"Downloading " + base(v.zip), verify:"Verifying checksum", extract:"Unpacking the pack", run:"Running " + base(entry(v)) + " as root"};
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
      if (pick === "license"){ go("system"); return; }
      await quietStop(g); if (stale()) return;
      if (pick === "retry") return start(g, v);
      render(); return;
    }
  }
  rooted = true;
  installed[g.id] = v.version; save();
  if (restored[g.id]){ delete restored[g.id]; saveRestored(); }
  running = g.id; job = null; render();
}

/* ---------- put the stock files back (packs with "restore": true) ---------- */
let restoring = false;
async function askRestore(g){
  if (!g || job || restoring) return;
  const v = instVer(g);
  if (!v || !v.restore){ toast("This pack has no stock restore."); return; }
  restoring = true;
  try {
    if (!await ensureRoot()) return;
    const yes = await new Promise(res => {
      const el = sheetShell(`<div class="s-kick">Stock files</div><h2 class="s-title">Put the stock files <em>back?</em></h2>
        <p class="s-p">${esc(CFG.name)} stops ${esc(g.name)} and puts its stock game file back. The mods stay off until you press Launch again.</p>
        <div class="s-kv"><div><span>Game</span><span>${esc(g.name)}</span></div><div><span>Pack</span><span>v${esc(v.version)}</span></div></div>
        <div class="s-ft"><span class="grow"></span><button class="pb" data-pick="no">Keep mods</button><button class="pb go" data-pick="yes">${ic.refresh}Restore stock</button></div>`, "alertdialog");
      el.querySelectorAll("[data-pick]").forEach(b => b.onclick = () => { closeSheet(); res(b.dataset.pick === "yes"); });
    });
    if (!yes) return;
    await restoreStock(g, v);
  } finally { restoring = false; }
}
async function restoreStock(g, v){
  if (job) return;
  ++launchSeq;   // a launch that is still running stops here
  job = {id: g.id, label: "Putting the stock files back", pct: 50}; render();
  try {
    await backend.task("restore", g, v);
    if (job && job.id === g.id) job = null;
    if (running === g.id) running = null;
    if (installed[g.id] === v.version){ restored[g.id] = v.version; saveRestored(); }
    render();
    toast("Stock files restored. Press Launch to put the mods back.");
  } catch(e){
    if (job && job.id === g.id) job = null;
    render();
    const {code, detail} = parseError(e);
    if (code === "CANCELLED") return;
    const pick = await problem(code, "restore", detail);
    if (pick === "retry") return restoreStock(g, v);
  }
}

/* ---------- remove the mods (all packs) ---------- */
let uninstalling = false;
async function askUninstall(g){
  if (!g || job || uninstalling || restoring) return;
  if (!installed[g.id]){ toast("This pack is not installed."); return; }
  const v = instVer(g);
  uninstalling = true;
  try {
    if (!await ensureRoot()) return;
    const yes = await new Promise(res => {
      const el = sheetShell(`<div class="s-kick">Uninstall</div><h2 class="s-title">Remove the <em>mods?</em></h2>
        <p class="s-p">${esc(CFG.name)} stops ${esc(g.name)}, removes its files and the files it put on the headset, and puts the stock game files back when the pack can. The root bypass hooks loaded into App Safety stay in memory until App Safety restarts. The game then runs as stock again. Press Launch to put the mods back.</p>
        <div class="s-kv"><div><span>Game</span><span>${esc(g.name)}</span></div><div><span>Pack</span><span>v${esc(v ? v.version : installed[g.id])}</span></div></div>
        <div class="s-ft"><span class="grow"></span><button class="pb" data-pick="no">Keep mods</button><button class="pb go" data-pick="yes">${ic.trash}Uninstall</button></div>`, "alertdialog");
      el.querySelectorAll("[data-pick]").forEach(b => b.onclick = () => { closeSheet(); res(b.dataset.pick === "yes"); });
    });
    if (!yes) return;
    await uninstallPack(g, v);
  } finally { uninstalling = false; }
}
async function uninstallPack(g, v){
  if (job) return;
  ++launchSeq;   // a launch that is still running stops here
  job = {id: g.id, label: "Removing the mods", pct: 50}; render();
  try {
    await backend.task("uninstall", g, v || {version: installed[g.id]});
    if (job && job.id === g.id) job = null;
    if (running === g.id) running = null;
    delete installed[g.id]; delete restored[g.id]; save(); saveRestored();
    render();
    toast(g.name + " is back to normal. The mods are removed.");
  } catch(e){
    if (job && job.id === g.id) job = null;
    render();
    const {code, detail} = parseError(e);
    if (code === "CANCELLED") return;
    const pick = await problem(code, "uninstall", detail);
    if (pick === "retry") return uninstallPack(g, v);
  }
}

/* ---------- problem sheet ---------- */
function problem(code, kind, detail){
  const i = window.__ksRootInfo || {}, mgr = i.manager && i.manager !== "none found" ? i.manager : sys.manager && sys.manager !== "Simulated" && sys.manager !== "none found" ? sys.manager : "";
  let title, text, btns;
  if (code === "NOROOT"){
    rooted = false; shell();
    title = "Superuser missing";
    text = CFG.name + " no longer has root. Switch it back on in " + (mgr || "your root manager") + ", then try again.";
    btns = (mgr && backend.openManager ? [["manager", "Open " + mgr]] : []).concat([["root", "Try again"], ["close", "Close"]]);
  } else if (code === "STUCK"){
    if (kind === "restore" || kind === "uninstall"){
      title = kind === "restore" ? "Restore is taking a long time" : "Uninstall is taking a long time";
      text = kind === "restore" ? "The app did not hear that the stock files are back. Try again, or check the game file." : "The app did not hear that the mods were removed. Try again.";
      btns = [["retry", "Try again"], ["close", "Close"]];
    } else {
      title = "Start script looks stuck";
      text = "It has not reported that the mods loaded. If they work in the game, choose It's working.";
      btns = [["retry", "Try again"], ["wait", "Keep waiting"], ["working", "It's working"], ["close", "Stop"]];
    }
  } else     if (code === "MISSING"){
    if (kind === "restore" || kind === "uninstall"){
      title = "Pack files are missing";
      text = kind === "restore" ? "The pack files are not on this device. Press Launch to put the pack back, then try Restore again." : "The pack files are not on this device. Press Uninstall again to finish, or Launch to put the pack back.";
      btns = [["close", "Close"]];
    } else {
      title = "Pack files are missing";
      text = "The pack is not on this device and could not be downloaded again. Open the game page and start it again.";
      btns = [["retry", "Try again"], ["close", "Close"]];
    }
  } else if (code === "NOKEY" || code === "KEYLOCK" || code === "KEYBAD"){
    title = code === "NOKEY" ? "No key on this headset" : code === "KEYLOCK" ? "Key is locked to another headset" : "Key is not valid";
    text = code === "NOKEY"
      ? "Kestrel needs your key before mods can start. Paste the key from your email in System > License, or copy kestrel.key into the app folder on the headset. Then press Try again."
      : code === "KEYLOCK"
        ? "This key belongs to a different headset. Paste your own key from your email in System > License."
        : "The key file on this headset is damaged or is not a Kestrel key. Paste your key from your email again in System > License.";
    btns = code === "NOKEY" ? [["license", "Open License"], ["retry", "Try again"], ["close", "Close"]] : [["license", "Open License"], ["close", "Close"]];
  } else {
    title = FETCH.includes(kind) ? (code === "BADPACK" ? "This pack is broken" : kind === "extract" ? "Could not unpack" : "Download failed") : kind === "restore" ? "Could not restore the stock files" : kind === "uninstall" ? "Could not remove the mods" : "Start script failed";
    text = code === "BADPACK" ? "Trying again will not help until a fixed version is uploaded." : FETCH.includes(kind) ? "It did not work after 3 tries. Check the connection and try again." : kind === "restore" ? "The pack reported an error while it put the stock files back." : kind === "uninstall" ? "The pack reported an error while the mods were removed. The pack is still on this device; try again." : "The start script stopped with an error.";
    btns = code === "BADPACK" ? [["close", "Close"]] : [["retry", "Try again"], ["close", "Close"]];
  }
  return new Promise(res => {
    const el = sheetShell(`<div class="s-kick">${["NOKEY", "KEYLOCK", "KEYBAD"].includes(code) ? "License check" : kind === "restore" ? "Stock files" : kind === "uninstall" ? "Uninstall" : code === "STUCK" ? "A small check" : "Heads up"}</div><h2 class="s-title">${esc(title)}</h2>
      <p class="s-p">${esc(text)}</p>
      ${detail ? `<div class="s-why">${esc(detail)}</div>` : ""}
      <div class="s-ft">${btns.map((b, n) => `<button class="pb${n ? "" : " go"}" data-pick="${b[0]}">${esc(b[1])}</button>`).join("")}</div>`, "alertdialog");
    const close = v => { closeSheet(); res(v); };
    el.querySelectorAll("[data-pick]").forEach(b => b.onclick = async () => {
      const p = b.dataset.pick;
      if (p === "manager"){ if (backend.openManager) backend.openManager(); return; }
      if (p === "root"){
        closeSheet();
        const ok = await rootSheet();
        if (ok){ rooted = true; render(); }
        res(ok ? "retry" : "close"); return;
      }
      close(p);
    });
  });
}

// Back from another app: notice if root was switched off in the meantime.
let checking = false, lastCheck = 0;
async function watchRoot(){
  if (document.hidden || checking || !ready || !rooted || job || sheetOpen || !backend.checkRoot || Date.now() - lastCheck < 5000) return;
  checking = true;
  try {
    if (!await backend.checkRoot() && !job && !sheetOpen && rooted){
      rooted = false; render();
      toast("Superuser was switched off. Press Launch to ask again.");
    }
  } catch(e){}
  checking = false; lastCheck = Date.now();
}
addEventListener("focus", watchRoot); document.addEventListener("visibilitychange", watchRoot);

/* ---------- clicks ---------- */
stage.addEventListener("click", async e => {
  const t = s => e.target.closest(s);
  let x;
  if ((x = t("[data-play]"))){ e.stopPropagation(); play(game(x.dataset.play)); }
  else if ((x = t("[data-restore]"))){ e.stopPropagation(); askRestore(game(x.dataset.restore)); }
  else if ((x = t("[data-uninstall]"))){ e.stopPropagation(); askUninstall(game(x.dataset.uninstall)); }
  else if (t("[data-cancel]")) cancel();
  else if ((x = t("[data-game]"))) go("game", x.dataset.game);
  else if ((x = t("[data-go]"))) go(x.dataset.go);
  else if (t("[data-root]")) rootSheet();
  else if ((x = t("[data-f]"))){ filter = x.dataset.f; render(); }
  else if ((x = t("[data-tab]"))){ tab = x.dataset.tab; render(); }
  else if ((x = t("[data-ver]"))){ chosen[route.id] = +x.dataset.ver; render(); }
  else if ((x = t("[data-act]"))){
    const a = x.dataset.act;
    if (a === "reset"){ installed = {}; restored = {}; running = null; save(); saveRestored(); render(); toast("Installed packs cleared."); }
    else if (a === "reload"){ loadErr = false; loadManifest().then(m => { setCatalog(m); loadErr = false; render(); toast("Catalog reloaded."); }).catch(() => { loadErr = true; render(); toast("Could not load games.json."); }); }
    else if (a === "manager"){ if (backend.openManager) backend.openManager(); }
    else if (a === "activate" || a === "keycheck"){
      if (a === "activate"){
        const box = $("keyin"), key = box ? box.value.trim() : "";
        if (!key){ toast("Paste your key first."); if (box) box.focus(); return; }
        try { lic = await backend.license("activate", key); } catch(e){ lic = {state:"bad", detail:String(e && e.message || e), hwid:lic && lic.hwid, file:lic && lic.file}; }
        if (lic.state === "ok" && SERVER){
          const s = await serverCall("license/activate", {key: key, hwid: lic.hwid || ""});
          lic.server = s && s.state ? s.state : "offline";
        }
        render();
        if (lic.state === "ok") toast(lic.server === "revoked" ? "Key saved on this headset, but the server says it was revoked." : lic.server === "locked" ? "Key saved on this headset, but the server says it is locked to another headset." : lic.server === "offline" ? "Key locked to this headset. The license server did not answer." : "Key locked to this headset.");
        else { const nb = $("keyin"); if (nb){ nb.value = key; nb.focus(); } toast(lic.state === "locked" ? "That key is locked to another headset." : "That key is not valid."); }
      } else {
        await refreshLicense(); render();
        toast(lic && lic.state === "ok" ? "Key is locked to this headset." : "No working key found.");
      }
    }
  }
});

/* ---------- go ---------- */
(async function(){
  fit();
  try { sys = await backend.info(); } catch(e){ sys = {}; }
  await refreshLicense();
  const s = q.get("screen") || "home";
  if (s === "root" || s === "su" || s === "denied"){
    try { setCatalog(await loadManifest()); loadErr = false; } catch(e){ loadErr = true; }
    ready = true;
    route = {name:"home"}; render();
    if (s === "denied" || q.get("mgr")) window.__ksRootInfo = {ok:false, manager:"SukiSU Ultra", canOpen:true, detail:"su: Permission denied; /system/bin/su: exit 1"};
    rootSheet(s === "denied" ? "refused" : "ask");
    return;
  }
  if (s === "game"){
    try { setCatalog(await loadManifest()); loadErr = false; } catch(e){ loadErr = true; }
    rooted = q.get("root") !== "0"; ready = true;
    if (M && M.games.length){
      const g = M.games[+q.get("sel") || 0] || M.games[0];
      route = {name:"game", id:g.id}; tab = q.get("tab") === "editions" ? "editions" : "pack";
      render();
      if (q.get("start")){ const v = ver(g); if (v) start(g, v); }
    } else { route = {name:"home"}; render(); }
    return;
  }
  rooted = q.get("root") !== "0";
  route = {name:(s === "games" || s === "system") ? s : "home"};
  render(); ready = true;
  try { setCatalog(await loadManifest()); loadErr = false; } catch(e){ loadErr = true; toast("Could not load games.json."); }
  if (route.name !== "game") render();
})();
