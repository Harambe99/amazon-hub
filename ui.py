"""
The single page. Two tabs: Incremental revenue and Attribution.

Served as one self-contained HTML string. No external requests of any kind.

THE TOKEN IS NEVER INTERPOLATED INTO SCRIPT TEXT. It is attribute-escaped onto
a data- attribute and read via dataset, so a crafted token cannot break out of
a JS string literal and execute.

ALL CSV-DERIVED TEXT GOES THROUGH textContent, never innerHTML. Ad group names,
publishers, ASINs, URLs and filenames are attacker-influenceable and an
<img onerror> in a cell would run in the agency's browser.
"""
from __future__ import annotations

import html


def landing() -> str:
    return _LANDING


def page(token: str, admin: bool, role: str = "internal") -> str:
    src = _AGENCY_HTML if role == "agency" else _HTML
    return (src
            .replace("__TOKEN_ATTR__", html.escape(token or "", quote=True))
            .replace("__ADMIN_ATTR__", "1" if admin else "0"))


_LANDING = """<!doctype html><meta charset=utf-8>
<title>Amazon Hub</title>
<style>
 body{font:15px/1.6 ui-sans-serif,system-ui,-apple-system,sans-serif;
      background:#F3EADA;color:#2C150D;margin:0;
      display:grid;place-items:center;min-height:100vh}
 .c{max-width:520px;padding:40px;text-align:center}
 h1{font-size:24px;margin:0 0 10px}
 p{color:#53372A;margin:0 0 6px}
 code{background:#E3D6BE;padding:2px 7px;border-radius:4px;font-size:13px}
</style>
<div class=c>
  <h1>Amazon Hub</h1>
  <p>This page needs an access link.</p>
  <p style="margin-top:18px"><code>/hub?token=…</code> read-only<br>
     <code>/admin?admin=…</code> to upload</p>
</div>"""


_HTML = r"""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Amazon Hub</title>
<style>
:root{
  color-scheme:light;
  --bg:#F3EADA; --surface:#FFFDF8; --surface-2:#FAF3E4;
  --ink:#2C150D; --ink-2:#53372A; --ink-3:#7D6652;
  --line:#E3D6BE; --line-2:#CBB894;
  --mango:#F98403; --mango-ink:#8A4A00; --mango-tint:#FFEBD2;
  --pos:#1E641C; --pos-tint:#E6EFE1;
  --neg:#A3302B; --neg-tint:#F8E5E2;
  --warn:#8A5A00; --warn-tint:#FBF0D4;
  --hatch-est:repeating-linear-gradient(135deg,#CBB894 0 3px,#E0D2B8 3px 7px);
  --hatch-void:repeating-linear-gradient(45deg,#E3D6BE 0 2px,transparent 2px 6px);
  --f-ui:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  --f-num:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  --t-cap:10px; --t-xs:11.5px; --t-sm:13px; --t-md:14px;
  --t-n1:16px; --t-n2:20px; --t-n3:26px; --t-n4:32px; --t-n5:clamp(32px,7vw,48px);
  --s1:4px; --s2:8px; --s3:12px; --s4:16px; --s5:24px; --s6:32px; --s7:40px;
  --r:6px; --r-s:3px;
}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font:var(--t-md)/1.45 var(--f-ui);margin:0}
.num{font-family:var(--f-num);font-variant-numeric:tabular-nums}
:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
h2{font:650 var(--t-cap)/1 var(--f-ui);letter-spacing:.09em;text-transform:uppercase;
   color:var(--ink-3);margin:var(--s5) 0 var(--s2)}

.bar{position:sticky;top:0;z-index:40;background:var(--surface);
 border-bottom:1px solid var(--line);box-shadow:0 8px 16px -14px rgba(44,21,13,.55)}
.bar__r1{display:flex;align-items:center;gap:var(--s3);min-height:46px;
 padding:4px var(--s4);max-width:1320px;margin:0 auto;flex-wrap:wrap}
.bar__r2{display:flex;align-items:flex-end;gap:var(--s3);padding:6px var(--s4);
 max-width:1320px;margin:0 auto;border-top:1px solid var(--line);flex-wrap:wrap}
.sp{flex:1}
.mark{display:flex;align-items:center;gap:7px;font-weight:700;font-size:15px}
.mark i{width:9px;height:9px;border-radius:50%;background:var(--mango);flex:none}
.seg{display:flex;background:var(--surface-2);border:1px solid var(--line);
 border-radius:var(--r-s);padding:2px}
.seg button{font:650 var(--t-sm)/1 var(--f-ui);padding:7px 14px;border:0;
 border-radius:2px;background:none;color:var(--ink-3);cursor:pointer}
.seg button[aria-selected=true]{background:var(--ink);color:#FFFAF0}
main{max-width:1320px;margin:0 auto;padding:var(--s4) var(--s4) var(--s7)}

.chip{display:inline-flex;align-items:center;gap:5px;font-size:var(--t-cap);
 letter-spacing:.09em;text-transform:uppercase;font-weight:650;padding:3px 7px;
 border-radius:var(--r-s);background:var(--surface-2);color:var(--ink-3);
 border:1px solid var(--line);white-space:nowrap}
.chip b{width:6px;height:6px;border-radius:50%;background:currentColor;flex:none}
.chip--ok{background:var(--pos-tint);color:var(--pos);border-color:#C4D8BB}
.chip--warn{background:var(--warn-tint);color:var(--warn);border-color:#E7D4A4}
.chip--neg{background:var(--neg-tint);color:var(--neg);border-color:#EBC6C1}
.chip--void{background:none;border-style:dashed;border-color:var(--line-2)}

label{display:block;font-size:var(--t-cap);letter-spacing:.09em;
 text-transform:uppercase;color:var(--ink-3);font-weight:650;margin-bottom:3px}
input,select{font:var(--t-sm)/1 var(--f-ui);padding:7px 9px;border:1px solid var(--line);
 border-radius:var(--r-s);background:var(--surface);color:var(--ink)}
input[type=date],input[type=number],input[type=text]{font-size:16px;padding:5px 8px}
.btn{font:650 var(--t-sm)/1 var(--f-ui);padding:8px 13px;border:1px solid var(--line);
 border-radius:var(--r-s);background:var(--surface);color:var(--ink);cursor:pointer}
.btn--go{background:var(--ink);color:#FFFAF0;border-color:var(--ink)}
.btn--danger{color:var(--neg);border-color:#EBC6C1}
.btn:disabled{opacity:.45;cursor:default}
.presets{display:flex;gap:5px;flex-wrap:wrap}
.presets button{font:650 var(--t-xs)/1 var(--f-ui);padding:6px 10px;border-radius:999px;
 border:1px solid var(--line);background:var(--surface-2);color:var(--ink-3);cursor:pointer}
.presets button[aria-pressed=true]{background:var(--ink);color:#FFFAF0;border-color:var(--ink)}

.cov{display:flex;flex-direction:column;gap:2px}
.cov__row{display:flex;align-items:center;gap:6px;height:15px}
.cov__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);width:30px;text-align:right}
.cov__cells{display:flex;gap:1px}
.cov__cells button{width:5px;height:11px;border:0;padding:0;border-radius:1px;
 background:var(--mango);cursor:pointer}
.cov__cells .zero{background:var(--ink-3)}
.cov__cells .off{background:var(--hatch-void);box-shadow:inset 0 0 0 1px var(--line)}
.cov__n{font-size:var(--t-xs);color:var(--ink-3)}

.alert{border:1px solid var(--line);border-left:3px solid var(--ink-3);
 border-radius:var(--r);padding:11px 14px;margin:0 0 var(--s3);font-size:var(--t-sm);
 max-width:70ch;background:var(--surface)}
.alert b{display:block;margin-bottom:2px}
.alert--err{background:var(--neg-tint);border-color:#EBC6C1;border-left-color:var(--neg);color:#6E201C}
.alert--warn{background:var(--warn-tint);border-color:#E7D4A4;border-left-color:var(--warn);color:#6B4600}
.alert--info{background:var(--mango-tint);border-color:#F2D4AC;border-left-color:var(--mango);color:#6B3A00}

.sheet{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,.9fr);
 gap:var(--s4);align-items:start}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
 padding:var(--s4)}
.panel--key{border-top:2px solid var(--mango)}
.panel--key.is-neg{border-top-color:var(--neg)}
.panel--key.is-blocked{border-top-color:var(--warn)}
.hero{font:650 var(--t-n5)/1.02 var(--f-num);letter-spacing:-.02em;
 font-variant-numeric:tabular-nums;margin:var(--s1) 0;min-height:1.02em}
.hero.neg{color:var(--neg)}
.hero.void{color:var(--ink-3)}
.sub{font-size:var(--t-sm);color:var(--ink-2)}

.recpt{width:100%;border-collapse:collapse;font-size:var(--t-sm);margin-top:var(--s3)}
.recpt td{padding:6px 0;border-bottom:1px solid var(--line)}
.recpt td:last-child{text-align:right;font-family:var(--f-num);
 font-variant-numeric:tabular-nums}
.recpt tr.res td{border-bottom:3px double var(--ink);font-weight:700;
 font-size:var(--t-n1);padding-top:9px}
.recpt tr.sub td{border-bottom:0;padding-top:0;font-size:var(--t-xs);color:var(--ink-3)}
.est{background:var(--hatch-est);padding:0 4px;border-radius:2px}

.figures{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
 gap:1px;background:var(--line);border:1px solid var(--line);border-radius:var(--r);
 overflow:hidden}
.fig{background:var(--surface);padding:var(--s3) var(--s4)}
.fig__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);font-weight:650}
.fig__v{font:650 var(--t-n2)/1.1 var(--f-num);font-variant-numeric:tabular-nums;
 margin-top:3px}
.fig__n{font-size:var(--t-xs);color:var(--ink-3);margin-top:2px}

.fun{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);
 border:1px solid var(--line);border-radius:var(--r);overflow:hidden}
.fun__s{background:var(--surface);padding:var(--s3) var(--s4);position:relative}
.fun__bar{height:4px;border-radius:2px;background:var(--ink);margin-bottom:var(--s2)}
.fun__s:last-child .fun__bar{background:var(--mango)}
.fun__v{font:650 var(--t-n4)/1 var(--f-num);font-variant-numeric:tabular-nums}
.fun__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);font-weight:650;margin-top:4px}
.fun__r{font-size:var(--t-xs);color:var(--ink-3);margin-top:2px}

.wrap{overflow-x:auto;background:var(--surface);border:1px solid var(--line);
 border-radius:var(--r)}
table.grid{border-collapse:collapse;width:100%;font-size:var(--t-sm)}
.grid th,.grid td{padding:8px 11px;text-align:right;white-space:nowrap;
 border-bottom:1px solid var(--line)}
.grid th{background:var(--surface-2);font-size:var(--t-cap);letter-spacing:.09em;
 text-transform:uppercase;color:var(--ink-3);font-weight:650;position:sticky;top:0}
.grid th:first-child,.grid td:first-child{text-align:left}
.grid td.n{font-family:var(--f-num);font-variant-numeric:tabular-nums}
.grid tbody tr:last-child td{border-bottom:0}
.grid tr.tot td{font-weight:700;background:var(--surface-2);
 border-top:3px double var(--ink)}
.bar2{height:7px;border-radius:3px;background:var(--surface-2);min-width:60px;
 overflow:hidden;display:block}
.bar2 i{display:block;height:100%;background:var(--mango)}
.tick{display:inline-block;width:2px;height:11px;background:var(--ink-3)}
.muted{color:var(--ink-3)}
a{color:var(--mango-ink)}

.empty{background:var(--surface);border:1px dashed var(--line-2);border-radius:var(--r);
 padding:var(--s6);text-align:center;color:var(--ink-2);max-width:62ch;margin:0 auto}
.empty h3{margin:0 0 var(--s2);font-size:var(--t-n1)}

details.up{background:var(--surface);border:1px solid var(--line);
 border-left:3px solid var(--mango);border-radius:var(--r);margin-bottom:var(--s4)}
details.up>summary{cursor:pointer;padding:12px 16px;font-weight:700;font-size:var(--t-md)}
details.up .body{padding:0 16px 16px}
.row{display:flex;gap:var(--s3);align-items:flex-end;flex-wrap:wrap}

@media (max-width:980px){ .sheet{grid-template-columns:1fr} .fun{grid-template-columns:repeat(2,1fr)} }
@media (max-width:720px){
  .grid thead{display:none}
  .grid tr{display:block;border-bottom:1px solid var(--line);padding:var(--s2) 0}
  .grid td{display:flex;justify-content:space-between;border:0;padding:3px var(--s3);
   white-space:normal;text-align:right}
  .grid td::before{content:attr(data-k);font-size:var(--t-cap);letter-spacing:.09em;
   text-transform:uppercase;color:var(--ink-3);font-weight:650;text-align:left;
   margin-right:var(--s3)}
  .grid th{position:static}
}
@media print{
  .bar,.up,.presets,.btn{display:none!important}
  body{background:#fff} .panel,.wrap,.figures{break-inside:avoid}
  [hidden]{display:revert!important}
}
</style>

<body data-token="__TOKEN_ATTR__" data-admin="__ADMIN_ATTR__">
<header class=bar>
  <div class=bar__r1>
    <span class=mark><i></i>Amazon Hub</span>
    <div class=seg role=tablist id=tabs>
      <button role=tab data-v=inc aria-selected=true aria-controls=p-inc id=t-inc>Incremental</button>
      <button role=tab data-v=att aria-selected=false aria-controls=p-att id=t-att>Attribution</button>
      <button role=tab data-v=mgmt aria-selected=false aria-controls=p-mgmt id=t-mgmt hidden>Manage</button>
    </div>
    <div class=sp></div>
    <span class="chip chip--void" id=fresh><b></b>loading</span>
    <span class=chip id=role></span>
  </div>
  <div class=bar__r2 id=ranger></div>
</header>
<div id=alerts style="max-width:1320px;margin:var(--s4) auto 0;padding:0 var(--s4)"></div>
<main>
  <div id=uphost></div>
  <section id=p-inc role=tabpanel aria-labelledby=t-inc></section>
  <section id=p-att role=tabpanel aria-labelledby=t-att hidden></section>
  <section id=p-mgmt role=tabpanel aria-labelledby=t-mgmt hidden></section>
</main>

<script>
"use strict";
const TOKEN = document.body.dataset.token || "";
const IS_ADMIN = document.body.dataset.admin === "1";
let DATA = null, VIEW = "inc", RANGE = {start:"", end:""}, BUSY = false;

/* ---------- tiny DOM helpers. txt() is the default; html() is opt-in ---------- */
const $ = s => document.querySelector(s);
function el(tag, attrs, text){
  const n = document.createElement(tag);
  if (attrs) for (const k in attrs) { if (attrs[k] != null) n.setAttribute(k, attrs[k]); }
  if (text != null) n.textContent = String(text);   /* never innerHTML */
  return n;
}
function add(parent, ...kids){ kids.forEach(k => k != null && parent.append(k)); return parent; }
function frag(){ return document.createDocumentFragment(); }

/* ---------- formatting. null means unknown and renders as a dash ---------- */
const m = n => (n == null || n === "" || !isFinite(n)) ? "—"
  : (n < 0 ? "−" : "") + "$" + Math.abs(n).toLocaleString("en-US",
      {minimumFractionDigits:2, maximumFractionDigits:2});
const i0 = n => (n == null || !isFinite(n)) ? "—" : Number(n).toLocaleString("en-US");
const pc = n => (n == null || !isFinite(n)) ? "—" : (n*100).toFixed(1) + "%";

/* ---------- dates: UTC throughout, so the frame never shifts by timezone ---------- */
const dayAdd = (iso, k) => { const d = new Date(iso + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + k); return d.toISOString().slice(0,10); };
const eachDay = (a, b) => { const out = []; let d = a, guard = 0;
  while (d <= b && guard++ < 1200) { out.push(d); d = dayAdd(d, 1); } return out; };
const monthStart = iso => iso.slice(0,8) + "01";
const daysBetween = (a, b) =>
  Math.round((Date.parse(b+"T00:00:00Z") - Date.parse(a+"T00:00:00Z")) / 86400000);
const shortDate = iso => { const d = new Date(iso + "T00:00:00Z");
  return d.getUTCDate() + " " + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug",
    "Sep","Oct","Nov","Dec"][d.getUTCMonth()]; };

/* ---------- load ---------- */
async function load(){
  BUSY = true;
  const q = new URLSearchParams({token: TOKEN});
  if (RANGE.start) q.set("start", RANGE.start);
  if (RANGE.end) q.set("end", RANGE.end);
  let r, j;
  try { r = await fetch("/api/data?" + q); } catch (e) { return fail("Could not reach the server.", e.message); }
  try { j = await r.json(); } catch (e) { return fail("The server sent something unreadable.", "HTTP " + r.status); }
  if (!r.ok) return fail("Could not load the data.", j.detail || ("HTTP " + r.status));
  DATA = j; RANGE = {start: j.range.start, end: j.range.end};
  BUSY = false; render();
}
function fail(title, detail){
  BUSY = false;
  const a = $("#alerts"); a.replaceChildren();
  const box = el("div", {class:"alert alert--err"});
  add(box, el("b", null, title), el("div", null, detail || ""));
  const again = el("button", {class:"btn", style:"margin-top:10px"}, "Try again");
  again.onclick = load; add(box, again); a.append(box);
}

/* ---------- render ---------- */
function render(){
  const d = DATA, r = d.range;
  $("#role").textContent = IS_ADMIN ? "admin" : "read-only";
  drawFresh(); drawRanger(); drawAlerts();
  if (IS_ADMIN) drawUpload();
  $("#t-mgmt").hidden = !IS_ADMIN;
  if (!IS_ADMIN && VIEW === "mgmt") VIEW = "inc";
  document.querySelectorAll("#tabs button").forEach(b =>
    b.setAttribute("aria-selected", String(b.dataset.v === VIEW)));
  $("#p-inc").hidden = VIEW !== "inc";
  $("#p-att").hidden = VIEW !== "att";
  $("#p-mgmt").hidden = VIEW !== "mgmt";
  /* Admin tooling lives on Manage. Leaving it above the tab panels pushed
     the actual content below the fold once the upload log filled up, which
     read as "the tabs do nothing". */
  $("#uphost").hidden = VIEW !== "mgmt";
  viewInc($("#p-inc")); viewAtt($("#p-att"));
  if (IS_ADMIN) viewMgmt($("#p-mgmt"));
}

/* The upload panel is built once; its agency list has to follow the data. */
function syncAgencyPicker(){
  const sel = $("#f-agency"); if (!sel) return;
  const keep = sel.value;
  sel.replaceChildren();
  const ags = DATA.agencies || [];
  if (!ags.length) {
    const o = el("option", {value:""}, "— add an agency first —");
    o.disabled = true; add(sel, o); sel.value = ""; return;
  }
  ags.forEach(a => add(sel, el("option", {value:a.slug}, a.name)));
  sel.value = ags.some(a => a.slug === keep) ? keep : ags[0].slug;
}

/* ---------- Manage: monthly revenue, agencies, credit, publish ---------- */

const thisMonth = () => new Date().toISOString().slice(0,7);
const monthLabel = s => {
  if (!/^\d{4}-\d{2}$/.test(s)) return s;
  return new Date(s + "-01T00:00:00Z")
    .toLocaleDateString("en-GB", {month:"short", year:"numeric", timeZone:"UTC"});
};

async function post(path, fields, btn){
  if (BUSY) return null;
  BUSY = true; if (btn) btn.disabled = true;
  const fd = new FormData();
  fd.append("admin", TOKEN);
  for (const k in fields) if (fields[k] != null) fd.append(k, fields[k]);
  let out;
  try {
    const r = await fetch(path, {method:"POST", body:fd});
    out = await r.json().catch(() => ({detail:r.status + " " + r.statusText}));
    if (!r.ok) out = {error: out.detail || ("HTTP " + r.status)};
  } catch (e) { out = {error: String(e)}; }
  BUSY = false; if (btn) btn.disabled = false;
  return out;
}

function say(host, text, kind){
  const n = el("div", {class:"alert alert--" + (kind || "info")}, text);
  host.replaceChildren(n);
}

function viewMgmt(root){
  root.replaceChildren();
  const msg = el("div"); add(root, msg);

  /* ---- monthly revenue ---- */
  add(root, el("h2", null, "Monthly revenue"));
  const rp = el("div", {class:"panel"});
  const intro = el("p", {class:"sub"},
    "Type the month's revenue. A manual month overrides any daily rows for that "
    + "month, and a part-month date range is pro-rated from it.");
  intro.style.marginTop = "0";
  add(rp, intro);

  const rform = el("div");
  rform.style.cssText = "display:flex;gap:var(--s3);align-items:flex-end;flex-wrap:wrap;margin:var(--s3) 0";
  const mwrap = el("div"); add(mwrap, el("label", {for:"rv-m"}, "Month"));
  const mi = el("input", {type:"month", id:"rv-m", value:thisMonth()}); add(mwrap, mi);
  const vwrap = el("div"); add(vwrap, el("label", {for:"rv-v"}, "Revenue"));
  const vi = el("input", {type:"number", id:"rv-v", step:"0.01", min:"0",
                          placeholder:"21235.19", inputmode:"decimal"});
  vi.style.width = "150px"; add(vwrap, vi);
  const nwrap = el("div"); add(nwrap, el("label", {for:"rv-n"}, "Note (optional)"));
  const ni = el("input", {type:"text", id:"rv-n", placeholder:"settlement basis"});
  ni.style.width = "200px"; add(nwrap, ni);
  const rsave = el("button", {class:"btn btn--go"}, "Save month");
  rsave.onclick = async () => {
    if (!vi.value.trim()) return say(msg, "Enter a revenue figure first.", "warn");
    const o = await post("/api/month", {month: mi.value, revenue: vi.value,
                                        note: ni.value}, rsave);
    if (o.error) return say(msg, o.error, "err");
    say(msg, o.detail, "info"); vi.value = ""; ni.value = ""; load();
  };
  add(rform, mwrap, vwrap, nwrap, rsave);
  add(rp, rform);

  const months = DATA.months || [];
  if (months.length) {
    const t = el("table", {class:"tbl"});
    const hh = el("tr");
    ["Month","Revenue","Source","Note","Updated",""].forEach(h => add(hh, el("th", null, h)));
    add(t, add(el("thead"), hh));
    const tb = el("tbody");
    months.forEach(mo => {
      const tr = el("tr");
      add(tr, el("td", null, monthLabel(mo.month)),
          el("td", {class:"num"}, m(mo.revenue)),
          el("td", null, mo.source || "manual"),
          el("td", null, mo.note || "—"),
          el("td", null, (mo.updated || "").slice(0,10)));
      const td = el("td");
      const del = el("button", {class:"btn btn--danger"}, "Clear");
      del.onclick = async () => {
        const o = await post("/api/month", {month: mo.month, clear:"1"}, del);
        if (o.error) return say(msg, o.error, "err");
        say(msg, o.detail, "info"); load();
      };
      add(td, del); add(tr, td); add(tb, tr);
    });
    add(t, tb);
    const w = el("div", {class:"wrap"}); add(w, t); add(rp, w);
  }
  add(root, rp);

  /* ---- agencies ---- */
  add(root, el("h2", null, "Agencies"));
  const ap = el("div", {class:"panel"});
  const aintro = el("p", {class:"sub"},
    "Each agency gets its own link into the agency site. They see only their own "
    + "tracking links and the credit you set — never revenue, the baseline, or "
    + "each other.");
  aintro.style.marginTop = "0"; add(ap, aintro);

  const aform = el("div");
  aform.style.cssText = "display:flex;gap:var(--s3);align-items:flex-end;flex-wrap:wrap;margin:var(--s3) 0";
  const anw = el("div"); add(anw, el("label", {for:"ag-n"}, "Agency name"));
  const an = el("input", {type:"text", id:"ag-n", placeholder:"ScaleX"}); add(anw, an);
  const aadd = el("button", {class:"btn btn--go"}, "Add agency");
  aadd.onclick = async () => {
    if (!an.value.trim()) return say(msg, "Give the agency a name.", "warn");
    const o = await post("/api/agency", {name: an.value}, aadd);
    if (o.error) return say(msg, o.error, "err");
    say(msg, o.detail, "info"); an.value = ""; load();
  };
  add(aform, anw, aadd); add(ap, aform);

  const ags = DATA.agencies || [];
  const base = DATA.agency_base_url || "";
  if (!ags.length) {
    add(ap, el("p", {class:"sub"}, "No agencies yet. Add one before uploading "
                                   + "an attribution export."));
  } else {
    const t = el("table", {class:"tbl"});
    const hh = el("tr");
    ["Agency","Their link","Attributed in range","Incremental",""]
      .forEach(h => add(hh, el("th", null, h)));
    add(t, add(el("thead"), hh));
    const tb = el("tbody");
    const curM = mi.value || thisMonth();
    const tots = DATA.agency_totals || {};
    ags.forEach(a => {
      const tr = el("tr");
      const c1 = el("td");
      add(c1, el("div", null, a.name));
      const sl = el("div", null, a.slug);
      sl.style.cssText = "font-weight:400;font-size:var(--t-xs);color:var(--ink-3)";
      add(c1, sl); add(tr, c1);

      const c2 = el("td");
      if (base && a.token) {
        const url = base + "/hub?token=" + encodeURIComponent(a.token);
        const cp = el("button", {class:"btn", type:"button"}, "Copy link");
        cp.onclick = async () => {
          try { await navigator.clipboard.writeText(url); cp.textContent = "Copied"; }
          catch (e) { cp.textContent = "Press ⌘C"; window.prompt("Agency link", url); }
          setTimeout(() => { cp.textContent = "Copy link"; }, 1600);
        };
        add(c2, cp);
      } else {
        add(c2, el("span", {class:"sub"}, base ? "no token" : "set AGENCY_BASE_URL"));
      }
      add(tr, c2);

      const mine = tots[a.slug] || {sales:0, clicks:0};
      add(tr, el("td", {class:"num"}, m(mine.sales)));

      /* Incremental is computed from the same figures as the dashboard.
         Nothing to type unless you want to disagree with it. */
      const cv = ((DATA.credit_view || {})[a.slug]) || {};
      const months = (DATA.months_with_rows || {})[a.slug] || [];
      const c4 = el("td");
      if (!months.length) {
        add(c4, el("span", {class:"sub"}, "no data yet"));
      } else {
        months.forEach(mo => {
          const v = cv[mo] || {};
          const line = el("div");
          line.style.cssText = "display:flex;align-items:center;gap:6px;margin-bottom:3px";
          const amt = v.override != null ? v.override : v.amount;
          const lbl = el("span", {class:"num"},
            monthLabel(mo) + "  " + (amt == null ? "\u2014" : m(amt)));
          add(line, lbl);
          if (v.override != null)
            add(line, el("span", {class:"chip chip--warn"}, "override"));
          const sw = el("button",
            {class:"chip " + (v.released ? "chip--ok" : "chip--void"),
             type:"button", title: v.released
               ? "Released. Click to withhold again."
               : "Withheld. Click to release once the month closes."},
            v.released ? "released" : "held");
          sw.style.cursor = "pointer";
          sw.onclick = async () => {
            const o = await post("/api/release",
              {month: mo, agency: a.slug, on: v.released ? "0" : "1"}, sw);
            if (o.error) return say(msg, o.error, "err");
            say(msg, o.detail, "info"); load();
          };
          add(line, sw);
          const ov = el("button", {class:"btn", type:"button"},
                        v.override != null ? "edit" : "override");
          ov.style.cssText = "padding:3px 7px;font-size:var(--t-xs)";
          ov.onclick = async () => {
            const cur = v.override != null ? v.override
                      : (v.amount == null ? "" : v.amount);
            const got = window.prompt(
              "Incremental credited to " + a.name + " for " + monthLabel(mo)
              + ".\nComputed: " + (v.amount == null ? "not yet calculable" : m(v.amount))
              + "\n\nLeave blank to use the computed figure.", cur);
            if (got === null) return;
            const o = got.trim() === ""
              ? await post("/api/credit", {month: mo, agency: a.slug, clear:"1"}, ov)
              : await post("/api/credit", {month: mo, agency: a.slug, amount: got}, ov);
            if (o.error) return say(msg, o.error, "err");
            say(msg, o.detail, "info"); load();
          };
          add(line, ov);
          add(c4, line);
        });
      }
      add(tr, c4);

      const c5 = el("td");
      const pb = el("button", {class:"btn btn--go"}, "Publish");
      if (!DATA.can_publish) { pb.disabled = true;
        pb.title = "Set AGENCY_BASE_URL and PUBLISH_SECRET to publish."; }
      pb.title = pb.title || "Push every month of attribution. Incremental "
                           + "only goes for months marked released.";
      pb.onclick = async () => {
        const o = await post("/api/publish", {agency: a.slug}, pb);
        if (o.error) return say(msg, o.error, "err");
        say(msg, o.detail, "info"); load();
      };
      add(c5, pb);
      const last = (DATA.published || {})[a.slug];
      if (last) {
        const ls = el("div", null,
          (last.ok ? "published " : "FAILED ") + (last.when || "").slice(0,10)
          + " · " + (last.months || []).join(", "));
        ls.style.cssText = "font-size:var(--t-xs);margin-top:3px;color:"
          + (last.ok ? "var(--ink-3)" : "var(--neg)");
        add(c5, ls);
      }
      add(tr, c5); add(tb, tr);
    });
    add(t, tb);
    const w = el("div", {class:"wrap"}); add(w, t); add(ap, w);
    const hint = el("p", {class:"sub"});
    hint.style.marginTop = "var(--s3)";
    hint.textContent = "Publish sends every month of attribution in one click, "
      + "so what they see matches this dashboard. Incremental is computed from "
      + "the same figures and is withheld until you mark a month released \u2014 "
      + "click the held chip when the month closes.";
    add(ap, hint);
  }
  add(root, ap);

  /* ---- unassigned rows ---- */
  const un = (DATA.agency_totals || {})[""];
  if (un && un.adgroups) {
    const up = el("div", {class:"alert alert--warn"});
    add(up, el("b", null, un.adgroups + " ad group(s) are not assigned to an agency."),
        el("div", null, "They were uploaded before agencies existed. They count in "
                        + "your totals but will not publish to anyone. Reassign them "
                        + "on the Attribution tab."));
    add(root, up);
  }
}

function drawFresh(){
  const c = $("#fresh"), r = DATA.range;
  c.replaceChildren(el("b"));
  if (!DATA.any_data){ c.className = "chip chip--void"; c.append("nothing uploaded"); return; }
  const lag = daysBetween(r.bounds.max, r.today);
  c.className = "chip " + (lag <= 1 ? "chip--ok" : lag <= 3 ? "chip--warn" : "chip--neg");
  c.append(lag <= 1 ? "live · thru " + shortDate(r.bounds.max)
         : lag + " days behind · thru " + shortDate(r.bounds.max));
}

function drawRanger(){
  const r = DATA.range, host = $("#ranger"); host.replaceChildren();
  const mk = (lab, val, on) => { const w = el("div");
    const id = "d-" + lab.toLowerCase();
    const l = el("label", {for:id}, lab); const i = el("input", {type:"date", id, value:val});
    if (r.bounds.min) i.min = r.bounds.min;
    if (r.bounds.max) i.max = r.bounds.max;
    i.onchange = () => on(i.value); return add(w, l, i); };
  add(host, mk("From", r.start, v => { if(v){ RANGE.start = v; load(); } }),
            mk("To",   r.end,   v => { if(v){ RANGE.end   = v; load(); } }));
  if (DATA.any_data){
    const max = r.bounds.max, min = r.bounds.min;
    const P = [["Latest day",[max,max]], ["7 days",[dayAdd(max,-6),max]],
               ["30 days",[dayAdd(max,-29),max]], ["This month",[monthStart(max),max]],
               ["All",[min,max]]];
    const box = el("div", {class:"presets"});
    P.forEach(([lab,[a,b]]) => { const btn = el("button", null, lab);
      btn.setAttribute("aria-pressed", String(a === r.start && b === r.end));
      btn.onclick = () => { RANGE = {start:a, end:b}; load(); }; box.append(btn); });
    add(host, el("div", {class:"sp"}), box, drawCoverage());
  }
}

function drawCoverage(){
  const r = DATA.range;
  const sales = new Map(DATA.sales_days.map(x => [x.date, x.sales]));
  const attr  = new Map(DATA.series.map(x => [x.date, x.clicks]));
  const days = eachDay(r.start, r.end);
  const wrap = el("div", {class:"cov"});
  const row = (key, map, fmt) => {
    const line = el("div", {class:"cov__row"});
    add(line, el("span", {class:"cov__k"}, key));
    const cells = el("div", {class:"cov__cells"});
    let have = 0;
    days.forEach(dy => {
      const v = map.get(dy), has = v !== undefined;
      if (has) have++;
      const b = el("button", {
        class: !has ? "off" : (v === 0 ? "zero" : ""),
        title: shortDate(dy) + " · " + (!has ? "no data uploaded"
             : (v === 0 ? "recorded, and it was zero" : fmt(v)))});
      if (days.length > 62) { b.style.width = "3px"; }
      b.onclick = () => { RANGE = {start:dy, end:dy}; load(); };
      cells.append(b);
    });
    add(line, cells, el("span", {class:"cov__n num"}, have + "/" + days.length));
    return line;
  };
  add(wrap, row("rev", sales, m), row("attr", attr, v => i0(v) + " clicks"));
  return wrap;
}

function drawAlerts(){
  const host = $("#alerts"), n = DATA.incremental, r = DATA.range;
  host.replaceChildren();
  const alert = (cls, title, body) => { const b = el("div", {class:"alert " + cls});
    add(b, el("b", null, title), el("div", null, body)); host.append(b); };

  if (!n.baseline_set && DATA.has_sales){
    alert("alert--err", "No baseline is set, so there is no uplift to measure.",
      "With the baseline at $0 the formula treats all " + m(n.total_sales) +
      " of revenue as incremental. No commission figure is shown, because it " +
      "would be a share of gross revenue rather than of uplift. Set the frozen " +
      "baseline before any number here is used for an invoice.");
  }
  if (n.missing_days > 0 && n.baseline_set){
    const names = (r.missing_sales_days || []).slice(0,8).map(shortDate).join(", ");
    alert("alert--warn",
      "Baseline covers " + n.days + " days; revenue covers " + n.days_with_data + ".",
      "The baseline is pro-rated across every day in the range while revenue only " +
      "covers the days uploaded, so incremental is UNDERSTATED by roughly " +
      m(n.understated_by) + ". Upload the missing days before invoicing." +
      (names ? "  Missing: " + names : ""));
  }
  if (!DATA.any_data){
    alert("alert--info", "Nothing uploaded yet.",
      IS_ADMIN ? "Use the upload panel below. Start with the Attribution Tags export, "
               + "then a day of ad-group data, then a sales export."
               : "The brand owner has not uploaded any exports yet.");
  }
}

/* ---------- tab 1 ---------- */
function viewInc(root){
  root.replaceChildren();
  const n = DATA.incremental;
  if (!DATA.any_data){ root.append(firstRun()); return; }

  const sheet = el("div", {class:"sheet"});
  const key = el("div", {class:"panel panel--key"
    + (!n.baseline_set ? " is-blocked" : (n.incremental < 0 ? " is-neg" : ""))});
  add(key, el("div", {class:"fig__k"}, "Incremental revenue"));
  const heroVal = !n.baseline_set ? "—" : m(n.incremental);
  add(key, el("div", {class:"hero" + (!n.baseline_set ? " void"
      : (n.incremental < 0 ? " neg" : ""))}, heroVal));
  add(key, el("div", {class:"sub"}, !n.baseline_set
      ? "No baseline set — see the note above."
      : (n.uplift_pct == null ? "" : pc(n.uplift_pct) + " against the baseline")));

  const t = el("table", {class:"recpt"});
  const tb = el("tbody");
  const line = (lab, val, cls) => { const tr = el("tr", cls ? {class:cls} : null);
    add(tr, el("td", null, lab), el("td", null, val)); tb.append(tr); return tr; };
  line("Revenue in range", m(n.total_sales));
  const br = line("Baseline, pro-rated", n.baseline_set ? "− " + m(n.baseline_pro_rata) : "—");
  if (n.baseline_set) br.lastChild.classList.add("est");
  line(m(n.baseline_monthly) + "/month ÷ " + n.baseline_period_days +
       " × " + n.days + " days", "", "sub");
  line("Incremental", n.baseline_set ? m(n.incremental) : "—", "res");
  add(t, tb); add(key, t);

  if (n.baseline_set){
    add(key, el("div", {class:"sub", style:"margin-top:10px"},
      "The baseline is frozen deliberately. A rolling baseline would raise the bar " +
      "every time the agency succeeds."));
  }

  const side = el("div");
  const figs = el("div", {class:"figures"});
  const fig = (k, v, note) => { const f = el("div", {class:"fig"});
    add(f, el("div", {class:"fig__k"}, k), el("div", {class:"fig__v"}, v));
    if (note) add(f, el("div", {class:"fig__n"}, note)); figs.append(f); };
  fig("Revenue in range", m(n.total_sales),
      n.days_with_data + " of " + n.days + " days with data");
  fig("Attributed", m(n.attributed_sales),
      n.attributed_share_of_incremental == null
        ? "no uplift to apportion"
        : pc(n.attributed_share_of_incremental) + " of incremental");
  fig("Commission" + (n.commission_pct ? " @ " + pc(n.commission_pct) : ""),
      n.commission_due == null ? "—" : m(n.commission_due),
      n.commission_due == null ? "blocked: no baseline" : "on incremental, floored at zero");
  add(side, figs);
  add(sheet, key, side); root.append(sheet);

  if (DATA.sales_days.length){
    root.append(el("h2", null, "Revenue by day"));
    const days = eachDay(DATA.range.start, DATA.range.end);
    const map = new Map(DATA.sales_days.map(x => [x.date, x.sales]));
    const mx = Math.max(1, ...DATA.sales_days.map(x => x.sales));
    const tbl = el("table", {class:"grid"});
    const th = el("tr");
    ["Date","Revenue",""].forEach(h => th.append(el("th", null, h)));
    add(tbl, add(el("thead"), th));
    const body = el("tbody");
    days.forEach(dy => {
      const v = map.get(dy), has = v !== undefined;
      const tr = el("tr");
      add(tr, el("td", {"data-k":"Date"}, shortDate(dy)));
      const cell = el("td", {"data-k":"Revenue", class:"n"},
                      has ? m(v) : "not uploaded");
      if (!has) cell.classList.add("muted");
      add(tr, cell);
      const bc = el("td", {"data-k":""});
      if (!has){ bc.append(el("span", {class:"chip chip--void"}, "no data")); }
      else if (v === 0){ bc.append(el("span", {class:"tick", title:"a measured zero"})); }
      else { const b = el("span", {class:"bar2"});
             const i = el("i"); i.style.width = (v/mx*100).toFixed(1) + "%";
             b.append(i); bc.append(b); }
      add(tr, bc); body.append(tr);
    });
    add(tbl, body);
    root.append(add(el("div", {class:"wrap"}), tbl));
  }
}

function firstRun(){
  const box = el("div", {class:"empty"});
  add(box, el("h3", null, "Nothing uploaded yet"));
  add(box, el("p", null, IS_ADMIN
    ? "Upload the Attribution Tags export first, then a day of ad-group data, then a sales export."
    : "The brand owner has not uploaded any exports yet. This page will fill in once they do."));
  return box;
}

/* ---------- tab 2 ---------- */
function viewAtt(root){
  root.replaceChildren();
  if (!DATA.any_data){ root.append(firstRun()); return; }
  const t = DATA.total, r = DATA.range;

  if (!DATA.has_attribution){
    const box = el("div", {class:"empty"});
    add(box, el("h3", null, "No attribution data in this range"));
    add(box, el("p", null, "Attribution exists for other dates — widen the range, or "
      + "upload the ad-group export for these days."));
    root.append(box);
  } else {
    const fun = el("div", {class:"fun"});
    const stage = (k, v, rate, rateLabel) => {
      const s = el("div", {class:"fun__s"});
      const bar = el("div", {class:"fun__bar"});
      bar.style.width = (t.clicks ? Math.max(2, v / t.clicks * 100) : 0) + "%";
      add(s, bar, el("div", {class:"fun__v num"}, i0(v)), el("div", {class:"fun__k"}, k));
      add(s, el("div", {class:"fun__r"}, rate == null ? "—" : pc(rate) + " " + rateLabel));
      fun.append(s);
    };
    stage("Clicks", t.clicks, null, "");
    stage("Detail page views", t.dpv, t.click_to_dpv, "of clicks");
    stage("Add to cart", t.atc, t.dpv_to_atc, "of DPV");
    stage("Purchases", t.purchases, t.cvr, "of clicks");
    root.append(fun);

    const figs = el("div", {class:"figures", style:"margin-top:var(--s3)"});
    const fig = (k, v, note) => { const f = el("div", {class:"fig"});
      add(f, el("div", {class:"fig__k"}, k), el("div", {class:"fig__v"}, v));
      if (note) add(f, el("div", {class:"fig__n"}, note)); figs.append(f); };
    fig("Attributed sales", m(t.sales), t.aov == null ? "" : "AOV " + m(t.aov));
    fig("Revenue per click", m(t.rev_per_click));
    fig("Brand Referral Bonus", m(t.brb), "credited back by Amazon");
    root.append(figs);

    if (t.clicks === 0){
      const a = el("div", {class:"alert alert--info", style:"margin-top:var(--s4)"});
      add(a, el("b", null, "No traffic recorded in this range."),
             el("div", null, "Every ad group is at zero, so the tags are live but "
               + "nothing has been driven through them. Nothing is wrong with the setup."));
      root.append(a);
    }
    if (r.attribution_days_with_data < r.days){
      const a = el("div", {class:"alert alert--warn", style:"margin-top:var(--s4)"});
      add(a, el("b", null, r.attribution_days_with_data + " of " + r.days
             + " days have attribution data."),
             el("div", null, "The totals above cover only the days uploaded, so they "
               + "are not a full-range figure yet."));
      root.append(a);
    }

    root.append(el("h2", null, "By ad group"));
    const tbl = el("table", {class:"grid"});
    const cols = ["Ad group","Product","Clicks","DPV","ATC","Purchases","CVR",
                  "ATC→buy","Sales","AOV","$/click","Referral bonus"];
    const hr = el("tr"); cols.forEach(h => hr.append(el("th", null, h)));
    add(tbl, add(el("thead"), hr));
    const body = el("tbody");
    DATA.rows.forEach(row => {
      const tr = el("tr");
      const c0 = el("td", {"data-k":"Ad group"});
      add(c0, el("b", null, row.adgroup));
      if (row.publisher) add(c0, el("div", {class:"muted", style:"font-size:11.5px"},
                                    row.publisher));
      const owner = (DATA.agencies || []).find(a => a.slug === row.agency);
      if (IS_ADMIN && (DATA.agencies || []).length) {
        const pick = el("select");
        pick.style.cssText = "margin-top:4px;font-size:11.5px;padding:3px 5px";
        add(pick, el("option", {value:""}, "— unassigned —"));
        (DATA.agencies || []).forEach(a =>
          add(pick, el("option", {value:a.slug}, a.name)));
        pick.value = row.agency || "";
        pick.onchange = async () => {
          const o = await post("/api/reassign",
                               {key: row.key || row.adgroup, agency: pick.value});
          if (o && o.error) { alert(o.error); return; }
          load();
        };
        add(c0, pick);
      } else if (owner) {
        add(c0, el("div", {class:"muted", style:"font-size:11.5px"}, owner.name));
      }
      add(tr, c0);
      const c1 = el("td", {"data-k":"Product"});
      if (row.asin && /^https?:\/\//i.test(row.dest_url || "")){
        const a = el("a", {href:row.dest_url, target:"_blank", rel:"noopener noreferrer"},
                     row.asin);
        c1.append(a);
      } else if (row.asin){ c1.append(document.createTextNode(row.asin)); }
      else { c1.append(el("span", {class:"muted"}, "unmapped")); }
      add(tr, c1);
      [["Clicks",i0(row.clicks)],["DPV",i0(row.dpv)],["ATC",i0(row.atc)],
       ["Purchases",i0(row.purchases)],["CVR",pc(row.cvr)],
       ["ATC→buy",pc(row.atc_to_purchase)],["Sales",m(row.sales)],
       ["AOV",m(row.aov)],["$/click",m(row.rev_per_click)],
       ["Referral bonus",m(row.brb)]]
        .forEach(([k,v]) => add(tr, el("td", {"data-k":k, class:"n"}, v)));
      body.append(tr);
    });
    const tr = el("tr", {class:"tot"});
    add(tr, el("td", {"data-k":"Ad group"}, "TOTAL"), el("td", {"data-k":"Product"}, ""));
    [["Clicks",i0(t.clicks)],["DPV",i0(t.dpv)],["ATC",i0(t.atc)],
     ["Purchases",i0(t.purchases)],["CVR",pc(t.cvr)],
     ["ATC→buy",pc(t.atc_to_purchase)],["Sales",m(t.sales)],["AOV",m(t.aov)],
     ["$/click",m(t.rev_per_click)],["Referral bonus",m(t.brb)]]
      .forEach(([k,v]) => add(tr, el("td", {"data-k":k, class:"n"}, v)));
    body.append(tr); add(tbl, body);
    root.append(add(el("div", {class:"wrap"}), tbl));

    const asins = new Set(DATA.rows.map(x => x.asin).filter(Boolean));
    if (asins.size === 1 && DATA.rows.length > 1){
      const a = el("div", {class:"alert alert--info", style:"margin-top:var(--s3)"});
      add(a, el("b", null, "All ad groups point at the same product."),
             el("div", null, "Every tag resolves to " + [...asins][0] + ", so this table "
               + "compares placements, not products. Create a separate attribution tag "
               + "per ASIN to split by product."));
      root.append(a);
    }
  }

  if (DATA.snapshots.length){
    root.append(el("h2", null, "Snapshots — reconciliation only"));
    const a = el("div", {class:"alert alert--info"});
    add(a, el("b", null, "Snapshots are never added to the daily totals."),
           el("div", null, "A month-to-date export already contains every day inside "
             + "it, so summing both would double-count."));
    root.append(a);
    const tbl = el("table", {class:"grid"});
    const hr = el("tr");
    ["Label","From","To","Ad groups","Clicks","Sales"].forEach(h => hr.append(el("th",null,h)));
    add(tbl, add(el("thead"), hr));
    const body = el("tbody");
    DATA.snapshots.forEach(x => { const tr = el("tr");
      add(tr, el("td", {"data-k":"Label"}, x.label));
      [["From",x.start],["To",x.end],["Ad groups",i0(x.n)],["Clicks",i0(x.clicks)],
       ["Sales",m(x.sales)]].forEach(([k,v]) => add(tr, el("td",{"data-k":k,class:"n"},v)));
      body.append(tr); });
    add(tbl, body); root.append(add(el("div", {class:"wrap"}), tbl));
  }

  if (DATA.tags.length){
    root.append(el("h2", null, "Tag mapping"));
    const tbl = el("table", {class:"grid"});
    const hr = el("tr");
    ["Ad group","Channel","Publisher","ASIN","Tag id"].forEach(h => hr.append(el("th",null,h)));
    add(tbl, add(el("thead"), hr));
    const body = el("tbody");
    DATA.tags.forEach(x => { const tr = el("tr");
      add(tr, el("td", {"data-k":"Ad group"}, x.adgroup),
              el("td", {"data-k":"Channel"}, x.channel || "—"),
              el("td", {"data-k":"Publisher"}, x.publisher || "—"));
      const c = el("td", {"data-k":"ASIN"});
      if (x.asin && /^https?:\/\//i.test(x.dest_url || "")){
        c.append(el("a", {href:x.dest_url, target:"_blank", rel:"noopener noreferrer"}, x.asin));
      } else { c.append(document.createTextNode(x.asin || "—")); }
      add(tr, c, el("td", {"data-k":"Tag id", class:"n muted"},
                    (x.tag_id || "").slice(0,16) + (x.tag_id ? "…" : "")));
      body.append(tr); });
    add(tbl, body); root.append(add(el("div", {class:"wrap"}), tbl));
  }
}

/* ---------- admin ---------- */
function drawUpload(){
  const host = $("#uphost");
  if (host.dataset.done) { refreshLog(); return; }
  host.dataset.done = "1";
  const d = el("details", {class:"up", open:""});
  d.append(el("summary", null, "Upload exports & settings"));
  const b = el("div", {class:"body"});

  add(b, el("p", {class:"sub"}, "The file's own header decides what it is, so the "
    + "filename does not matter. An ad-group export needs a window: a single day is "
    + "summable across ranges, a snapshot is kept separately for reconciliation."));

  const row = el("div", {class:"row"});
  const f = el("input", {type:"file", id:"f-file", accept:".csv,.txt,.tsv"});
  const scope = el("select", {id:"f-scope"});
  scope.append(el("option", {value:"day"}, "Single day"),
               el("option", {value:"range"}, "Snapshot (range)"));
  const dy = el("input", {type:"date", id:"f-day"});
  const st = el("input", {type:"date", id:"f-start"});
  const en = el("input", {type:"date", id:"f-end"});
  const go = el("button", {class:"btn btn--go"}, "Upload");
  const wrapf = (id, lab, node) => add(el("div"), el("label", {for:id}, lab), node);
  const wDay = wrapf("f-day","Day",dy), wSt = wrapf("f-start","Start",st),
        wEn = wrapf("f-end","End",en);
  wSt.hidden = wEn.hidden = true;
  scope.onchange = () => { const rng = scope.value === "range";
    wDay.hidden = rng; wSt.hidden = wEn.hidden = !rng; };
  const ag = el("select", {id:"f-agency"});
  const wAg = wrapf("f-agency","Agency",ag);
  add(row, wrapf("f-file","File",f), wAg, wrapf("f-scope","Window",scope),
      wDay, wSt, wEn, go);
  add(b, row);
  add(b, el("p", {class:"sub"},
    "Attribution rows are stamped with the agency at upload. That stamp is what "
    + "keeps one agency from ever being shown another's links, so pick carefully — "
    + "a wrong stamp needs reassigning on the Attribution tab."));
  const out = el("div", {style:"margin-top:10px", role:"status"}); add(b, out);

  go.onclick = async () => {
    if (!f.files[0]) { out.replaceChildren(el("span", {class:"chip chip--neg"},
      "choose a file first")); return; }
    go.disabled = true; out.replaceChildren(el("span", {class:"chip"}, "uploading…"));
    const fd = new FormData();
    fd.append("admin", TOKEN); fd.append("file", f.files[0]);
    fd.append("agency", ag.value || "");
    if (scope.value === "range") { fd.append("start", st.value); fd.append("end", en.value); }
    else fd.append("day", dy.value);
    try{
      const r = await fetch("/api/upload", {method:"POST", body:fd});
      let j = {}; try { j = await r.json(); } catch(e){}
      out.replaceChildren(el("div", {class:"alert " + (r.ok ? "alert--info" : "alert--err")},
        r.ok ? (j.detail || "Uploaded.") : (j.detail || ("Upload failed — HTTP " + r.status))));
      if (r.ok) { f.value = ""; RANGE = {start:"", end:""}; await load(); }
    } catch(e){
      out.replaceChildren(el("div", {class:"alert alert--err"}, e.message));
    }
    go.disabled = false;
  };

  /* settings, with a two-step commit because these two numbers move every invoice */
  add(b, el("div", {style:"border-top:1px solid var(--line);margin:16px 0 12px"}));
  const r2 = el("div", {class:"row"});
  const bb = el("input", {type:"number", id:"s-base", step:"1", min:"0",
                          value:DATA.settings.baseline_monthly || ""});
  const cc = el("input", {type:"number", id:"s-comm", step:"1", min:"0", max:"100",
                          value:Math.round((DATA.settings.commission_pct || 0) * 100)});
  const sv = el("button", {class:"btn"}, "Save");
  add(r2, add(el("div"), el("label", {for:"s-base"}, "Baseline $/month"), bb),
          add(el("div"), el("label", {for:"s-comm"}, "Commission %"), cc), sv);
  add(b, r2);
  const so = el("div", {style:"margin-top:9px", role:"status"}); add(b, so);
  sv.onclick = async () => {
    const nb = Number(bb.value), nc = Number(cc.value) / 100;
    const ob = DATA.settings.baseline_monthly, oc = DATA.settings.commission_pct;
    so.replaceChildren();
    const box = el("div", {class:"alert alert--warn"});
    add(box, el("b", null, "Confirm the change"));
    add(box, el("div", null, "Baseline " + m(ob) + " → " + m(nb)
      + "   ·   Commission " + pc(oc) + " → " + pc(nc)
      + ". These two numbers determine every figure the agency is shown."));
    const yes = el("button", {class:"btn btn--go", style:"margin-top:9px"}, "Confirm");
    const no = el("button", {class:"btn", style:"margin:9px 0 0 8px"}, "Cancel");
    no.onclick = () => so.replaceChildren();
    yes.onclick = async () => {
      const fd = new FormData(); fd.append("admin", TOKEN);
      fd.append("baseline_monthly", String(nb));
      fd.append("commission_pct", String(nc));
      const r = await fetch("/api/settings", {method:"POST", body:fd});
      let j = {}; try { j = await r.json(); } catch(e){}
      so.replaceChildren(el("div", {class:"alert " + (r.ok ? "alert--info" : "alert--err")},
        r.ok ? "Saved." : (j.detail || "Failed.")));
      if (r.ok) await load();
    };
    add(box, yes, no); so.append(box);
  };

  add(b, el("div", {class:"alert alert--info", style:"margin-top:14px"},
    "Freeze the baseline before the campaign starts, measured from the months "
    + "immediately before the agency began. A rolling baseline punishes them for "
    + "their own success. Agree the figure in writing before any invoice."));

  const logHost = el("div", {id:"uplog"}); add(b, logHost);
  d.append(b); host.append(d);
  refreshLog();
}

function refreshLog(){
  syncAgencyPicker();
  const host = $("#uplog"); if (!host) return;
  host.replaceChildren();
  if (!DATA.uploads.length) return;
  host.append(el("h2", null, "Recent uploads"));
  const tbl = el("table", {class:"grid"});
  const hr = el("tr");
  ["When","Kind","File","Rows","Scope",""].forEach(h => hr.append(el("th", null, h)));
  add(tbl, add(el("thead"), hr));
  const body = el("tbody");
  const SHOW = 8;
  const shown = DATA.uploads.slice(0, SHOW);
  if (DATA.uploads.length > SHOW) {
    const more = el("p", {class:"sub"},
      "Showing the newest " + SHOW + " of " + DATA.uploads.length + ".");
    more.style.margin = "0 0 var(--s2)";
    host.append(more);
  }
  shown.forEach(u => {
    const tr = el("tr");
    add(tr, el("td", {"data-k":"When"}, u.when.replace("T"," ").slice(0,16)));
    const k = el("td", {"data-k":"Kind"});
    k.append(el("span", {class:"chip"}, u.kind)); add(tr, k);
    add(tr, el("td", {"data-k":"File"}, u.file),
            el("td", {"data-k":"Rows", class:"n"}, i0(u.rows)),
            el("td", {"data-k":"Scope"}, u.detail || "—"));
    const act = el("td", {"data-k":""});
    const dm = /day (\d{4}-\d{2}-\d{2})/.exec(u.detail || "");
    if (dm){
      const x = el("button", {class:"btn btn--danger", title:"delete " + dm[1]}, "Delete");
      x.onclick = async () => {
        if (!confirm("Delete the attribution stored for " + dm[1] + "?")) return;
        const fd = new FormData(); fd.append("admin", TOKEN); fd.append("day", dm[1]);
        const r = await fetch("/api/delete", {method:"POST", body:fd});
        if (r.ok) await load();
      };
      act.append(x);
    }
    add(tr, act); body.append(tr);
  });
  add(tbl, body); host.append(add(el("div", {class:"wrap"}), tbl));
}

document.querySelectorAll("#tabs button").forEach(b =>
  b.onclick = () => { VIEW = b.dataset.v; render(); });
window.addEventListener("beforeprint", () =>
  document.querySelectorAll("details").forEach(d => d.open = true));
load();
</script>"""


_AGENCY_HTML = r"""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Attribution Report</title>
<style>
:root{
  color-scheme:light;
  --bg:#F3EADA; --surface:#FFFDF8; --surface-2:#FAF3E4;
  --ink:#2C150D; --ink-2:#53372A; --ink-3:#7D6652;
  --line:#E3D6BE; --line-2:#CBB894;
  --mango:#F98403; --mango-ink:#8A4A00; --mango-tint:#FFEBD2;
  --pos:#1E641C; --pos-tint:#E6EFE1;
  --neg:#A3302B; --neg-tint:#F8E5E2;
  --warn:#8A5A00; --warn-tint:#FBF0D4;
  --hatch-est:repeating-linear-gradient(135deg,#CBB894 0 3px,#E0D2B8 3px 7px);
  --hatch-void:repeating-linear-gradient(45deg,#E3D6BE 0 2px,transparent 2px 6px);
  --f-ui:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  --f-num:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  --t-cap:10px; --t-xs:11.5px; --t-sm:13px; --t-md:14px;
  --t-n1:16px; --t-n2:20px; --t-n3:26px; --t-n4:32px; --t-n5:clamp(32px,7vw,48px);
  --s1:4px; --s2:8px; --s3:12px; --s4:16px; --s5:24px; --s6:32px; --s7:40px;
  --r:6px; --r-s:3px;
}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font:var(--t-md)/1.45 var(--f-ui);margin:0}
.num{font-family:var(--f-num);font-variant-numeric:tabular-nums}
:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
h2{font:650 var(--t-cap)/1 var(--f-ui);letter-spacing:.09em;text-transform:uppercase;
   color:var(--ink-3);margin:var(--s5) 0 var(--s2)}

.bar{position:sticky;top:0;z-index:40;background:var(--surface);
 border-bottom:1px solid var(--line);box-shadow:0 8px 16px -14px rgba(44,21,13,.55)}
.bar__r1{display:flex;align-items:center;gap:var(--s3);min-height:46px;
 padding:4px var(--s4);max-width:1320px;margin:0 auto;flex-wrap:wrap}
.bar__r2{display:flex;align-items:flex-end;gap:var(--s3);padding:6px var(--s4);
 max-width:1320px;margin:0 auto;border-top:1px solid var(--line);flex-wrap:wrap}
.sp{flex:1}
.mark{display:flex;align-items:center;gap:7px;font-weight:700;font-size:15px}
.mark i{width:9px;height:9px;border-radius:50%;background:var(--mango);flex:none}
.seg{display:flex;background:var(--surface-2);border:1px solid var(--line);
 border-radius:var(--r-s);padding:2px}
.seg button{font:650 var(--t-sm)/1 var(--f-ui);padding:7px 14px;border:0;
 border-radius:2px;background:none;color:var(--ink-3);cursor:pointer}
.seg button[aria-selected=true]{background:var(--ink);color:#FFFAF0}
main{max-width:1320px;margin:0 auto;padding:var(--s4) var(--s4) var(--s7)}

.chip{display:inline-flex;align-items:center;gap:5px;font-size:var(--t-cap);
 letter-spacing:.09em;text-transform:uppercase;font-weight:650;padding:3px 7px;
 border-radius:var(--r-s);background:var(--surface-2);color:var(--ink-3);
 border:1px solid var(--line);white-space:nowrap}
.chip b{width:6px;height:6px;border-radius:50%;background:currentColor;flex:none}
.chip--ok{background:var(--pos-tint);color:var(--pos);border-color:#C4D8BB}
.chip--warn{background:var(--warn-tint);color:var(--warn);border-color:#E7D4A4}
.chip--neg{background:var(--neg-tint);color:var(--neg);border-color:#EBC6C1}
.chip--void{background:none;border-style:dashed;border-color:var(--line-2)}

label{display:block;font-size:var(--t-cap);letter-spacing:.09em;
 text-transform:uppercase;color:var(--ink-3);font-weight:650;margin-bottom:3px}
input,select{font:var(--t-sm)/1 var(--f-ui);padding:7px 9px;border:1px solid var(--line);
 border-radius:var(--r-s);background:var(--surface);color:var(--ink)}
input[type=date],input[type=number],input[type=text]{font-size:16px;padding:5px 8px}
.btn{font:650 var(--t-sm)/1 var(--f-ui);padding:8px 13px;border:1px solid var(--line);
 border-radius:var(--r-s);background:var(--surface);color:var(--ink);cursor:pointer}
.btn--go{background:var(--ink);color:#FFFAF0;border-color:var(--ink)}
.btn--danger{color:var(--neg);border-color:#EBC6C1}
.btn:disabled{opacity:.45;cursor:default}
.presets{display:flex;gap:5px;flex-wrap:wrap}
.presets button{font:650 var(--t-xs)/1 var(--f-ui);padding:6px 10px;border-radius:999px;
 border:1px solid var(--line);background:var(--surface-2);color:var(--ink-3);cursor:pointer}
.presets button[aria-pressed=true]{background:var(--ink);color:#FFFAF0;border-color:var(--ink)}

.cov{display:flex;flex-direction:column;gap:2px}
.cov__row{display:flex;align-items:center;gap:6px;height:15px}
.cov__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);width:30px;text-align:right}
.cov__cells{display:flex;gap:1px}
.cov__cells button{width:5px;height:11px;border:0;padding:0;border-radius:1px;
 background:var(--mango);cursor:pointer}
.cov__cells .zero{background:var(--ink-3)}
.cov__cells .off{background:var(--hatch-void);box-shadow:inset 0 0 0 1px var(--line)}
.cov__n{font-size:var(--t-xs);color:var(--ink-3)}

.alert{border:1px solid var(--line);border-left:3px solid var(--ink-3);
 border-radius:var(--r);padding:11px 14px;margin:0 0 var(--s3);font-size:var(--t-sm);
 max-width:70ch;background:var(--surface)}
.alert b{display:block;margin-bottom:2px}
.alert--err{background:var(--neg-tint);border-color:#EBC6C1;border-left-color:var(--neg);color:#6E201C}
.alert--warn{background:var(--warn-tint);border-color:#E7D4A4;border-left-color:var(--warn);color:#6B4600}
.alert--info{background:var(--mango-tint);border-color:#F2D4AC;border-left-color:var(--mango);color:#6B3A00}

.sheet{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,.9fr);
 gap:var(--s4);align-items:start}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
 padding:var(--s4)}
.panel--key{border-top:2px solid var(--mango)}
.panel--key.is-neg{border-top-color:var(--neg)}
.panel--key.is-blocked{border-top-color:var(--warn)}
.hero{font:650 var(--t-n5)/1.02 var(--f-num);letter-spacing:-.02em;
 font-variant-numeric:tabular-nums;margin:var(--s1) 0;min-height:1.02em}
.hero.neg{color:var(--neg)}
.hero.void{color:var(--ink-3)}
.sub{font-size:var(--t-sm);color:var(--ink-2)}

.recpt{width:100%;border-collapse:collapse;font-size:var(--t-sm);margin-top:var(--s3)}
.recpt td{padding:6px 0;border-bottom:1px solid var(--line)}
.recpt td:last-child{text-align:right;font-family:var(--f-num);
 font-variant-numeric:tabular-nums}
.recpt tr.res td{border-bottom:3px double var(--ink);font-weight:700;
 font-size:var(--t-n1);padding-top:9px}
.recpt tr.sub td{border-bottom:0;padding-top:0;font-size:var(--t-xs);color:var(--ink-3)}
.est{background:var(--hatch-est);padding:0 4px;border-radius:2px}

.figures{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
 gap:1px;background:var(--line);border:1px solid var(--line);border-radius:var(--r);
 overflow:hidden}
.fig{background:var(--surface);padding:var(--s3) var(--s4)}
.fig__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);font-weight:650}
.fig__v{font:650 var(--t-n2)/1.1 var(--f-num);font-variant-numeric:tabular-nums;
 margin-top:3px}
.fig__n{font-size:var(--t-xs);color:var(--ink-3);margin-top:2px}

.fun{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);
 border:1px solid var(--line);border-radius:var(--r);overflow:hidden}
.fun__s{background:var(--surface);padding:var(--s3) var(--s4);position:relative}
.fun__bar{height:4px;border-radius:2px;background:var(--ink);margin-bottom:var(--s2)}
.fun__s:last-child .fun__bar{background:var(--mango)}
.fun__v{font:650 var(--t-n4)/1 var(--f-num);font-variant-numeric:tabular-nums}
.fun__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);font-weight:650;margin-top:4px}
.fun__r{font-size:var(--t-xs);color:var(--ink-3);margin-top:2px}

.wrap{overflow-x:auto;background:var(--surface);border:1px solid var(--line);
 border-radius:var(--r)}
table.grid{border-collapse:collapse;width:100%;font-size:var(--t-sm)}
.grid th,.grid td{padding:8px 11px;text-align:right;white-space:nowrap;
 border-bottom:1px solid var(--line)}
.grid th{background:var(--surface-2);font-size:var(--t-cap);letter-spacing:.09em;
 text-transform:uppercase;color:var(--ink-3);font-weight:650;position:sticky;top:0}
.grid th:first-child,.grid td:first-child{text-align:left}
.grid td.n{font-family:var(--f-num);font-variant-numeric:tabular-nums}
.grid tbody tr:last-child td{border-bottom:0}
.grid tr.tot td{font-weight:700;background:var(--surface-2);
 border-top:3px double var(--ink)}
.bar2{height:7px;border-radius:3px;background:var(--surface-2);min-width:60px;
 overflow:hidden;display:block}
.bar2 i{display:block;height:100%;background:var(--mango)}
.tick{display:inline-block;width:2px;height:11px;background:var(--ink-3)}
.muted{color:var(--ink-3)}
a{color:var(--mango-ink)}

.empty{background:var(--surface);border:1px dashed var(--line-2);border-radius:var(--r);
 padding:var(--s6);text-align:center;color:var(--ink-2);max-width:62ch;margin:0 auto}
.empty h3{margin:0 0 var(--s2);font-size:var(--t-n1)}

details.up{background:var(--surface);border:1px solid var(--line);
 border-left:3px solid var(--mango);border-radius:var(--r);margin-bottom:var(--s4)}
details.up>summary{cursor:pointer;padding:12px 16px;font-weight:700;font-size:var(--t-md)}
details.up .body{padding:0 16px 16px}
.row{display:flex;gap:var(--s3);align-items:flex-end;flex-wrap:wrap}

@media (max-width:980px){ .sheet{grid-template-columns:1fr} .fun{grid-template-columns:repeat(2,1fr)} }
@media (max-width:720px){
  .grid thead{display:none}
  .grid tr{display:block;border-bottom:1px solid var(--line);padding:var(--s2) 0}
  .grid td{display:flex;justify-content:space-between;border:0;padding:3px var(--s3);
   white-space:normal;text-align:right}
  .grid td::before{content:attr(data-k);font-size:var(--t-cap);letter-spacing:.09em;
   text-transform:uppercase;color:var(--ink-3);font-weight:650;text-align:left;
   margin-right:var(--s3)}
  .grid th{position:static}
}
@media print{
  .bar,.up,.presets,.btn{display:none!important}
  body{background:#fff} .panel,.wrap,.figures{break-inside:avoid}
  [hidden]{display:revert!important}
}
.hero{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
 padding:var(--s5);margin-bottom:var(--s4)}
.hero h1{font:700 var(--t-n2)/1.2 var(--f-ui);margin:0 0 4px}
.hero p{margin:0;color:var(--ink-3);font-size:var(--t-sm)}
.big{font:700 var(--t-n5)/1 var(--f-num);font-variant-numeric:tabular-nums;
 letter-spacing:-.02em;margin:var(--s3) 0 2px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
 gap:1px;background:var(--line);border:1px solid var(--line);
 border-radius:var(--r);overflow:hidden;margin-bottom:var(--s4)}
.kpi{background:var(--surface);padding:var(--s4)}
.kpi b{display:block;font:700 var(--t-n3)/1 var(--f-num);
 font-variant-numeric:tabular-nums;margin-bottom:3px}
.kpi span{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);font-weight:650}
.kpi em{display:block;font-style:normal;font-size:var(--t-xs);color:var(--ink-3);
 margin-top:3px}
table{width:100%;border-collapse:collapse;background:var(--surface);
 border:1px solid var(--line);border-radius:var(--r);overflow:hidden}
th{font:650 var(--t-cap)/1 var(--f-ui);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);text-align:right;padding:9px 10px;border-bottom:1px solid var(--line);
 background:var(--surface-2);white-space:nowrap}
th:first-child{text-align:left}
td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:right;
 font-family:var(--f-num);font-variant-numeric:tabular-nums;font-size:var(--t-sm)}
td:first-child{text-align:left;font-family:var(--f-ui);font-weight:600}
tr:last-child td{border-bottom:0}
tfoot td{font-weight:700;border-top:2px solid var(--ink);background:var(--surface-2)}
.note{background:var(--warn-tint);border:1px solid #E7D4A4;border-radius:var(--r);
 padding:var(--s3) var(--s4);margin-bottom:var(--s4);font-size:var(--t-sm);
 color:var(--warn)}
.note b{display:block;margin-bottom:2px}
.wrap{overflow-x:auto}
@media print{.bar{position:static}.btn,select{display:none}}
</style>
<body data-token="__TOKEN_ATTR__" data-admin="0">
<header class=bar>
  <div class=bar__r1>
    <span class=mark><i></i><span id=brand>Attribution Report</span></span>
    <div class=sp></div>
    <label for=msel style="margin:0 6px 0 0">Month</label>
    <select id=msel></select>
    <span class=chip id=stamp></span>
  </div>
</header>
<main id=root></main>

<script>
"use strict";
const TOKEN = document.body.dataset.token || "";
let DATA = null, MONTH = "";

const $ = s => document.querySelector(s);
function el(tag, attrs, text){
  const n = document.createElement(tag);
  if (attrs) for (const k in attrs) { if (attrs[k] != null) n.setAttribute(k, attrs[k]); }
  if (text != null) n.textContent = String(text);   /* never innerHTML */
  return n;
}
function add(parent, ...kids){ kids.forEach(k => k != null && parent.append(k)); return parent; }

const m = n => (n == null || n === "" || !isFinite(n)) ? "\u2014"
  : (n < 0 ? "\u2212" : "") + "$" + Math.abs(Number(n)).toLocaleString("en-US",
      {minimumFractionDigits:2, maximumFractionDigits:2});
const i0 = n => (n == null || !isFinite(n)) ? "\u2014" : Number(n).toLocaleString("en-US");
const pc = n => (n == null || !isFinite(n)) ? "\u2014" : (n*100).toFixed(1) + "%";
const monthName = s => {
  if (!/^\d{4}-\d{2}$/.test(s)) return s;
  const d = new Date(s + "-01T00:00:00Z");
  return d.toLocaleDateString("en-GB", {month:"long", year:"numeric", timeZone:"UTC"});
};

async function load(){
  let r;
  try { r = await fetch("/api/data?token=" + encodeURIComponent(TOKEN),
                        {headers:{"Accept":"application/json"}}); }
  catch (e) { return fail("Could not reach the server.", String(e)); }
  if (!r.ok) {
    let msg = r.status + " " + r.statusText;
    try { const j = await r.json(); if (j && j.detail) msg = j.detail; } catch (e) {}
    return fail(r.status === 401 ? "That link is not valid." : "Could not load.", msg);
  }
  DATA = await r.json();
  const sel = $("#msel");
  sel.replaceChildren();
  (DATA.months || []).forEach(mo => add(sel, el("option", {value:mo}, monthName(mo))));
  MONTH = DATA.months && DATA.months.length ? DATA.months[0] : "";
  sel.value = MONTH;
  sel.onchange = () => { MONTH = sel.value; render(); };
  if (DATA.agency && DATA.agency.name) {
    $("#brand").textContent = DATA.agency.name;
    document.title = DATA.agency.name + " \u2014 Attribution";
  }
  render();
}

function fail(title, detail){
  const root = $("#root"); root.replaceChildren();
  const b = el("div", {class:"note"});
  add(b, el("b", null, title), el("div", null, detail));
  add(root, b);
}

function period(){
  if (!DATA || !DATA.periods) return null;
  return DATA.periods.find(p => p.month === MONTH) || null;
}

function render(){
  const root = $("#root"); root.replaceChildren();
  if (!DATA || !DATA.any_data) {
    const b = el("div", {class:"note"});
    add(b, el("b", null, "Nothing published yet."),
           el("div", null, "Your report will appear here once the brand publishes a month."));
    return add(root, b);
  }
  const p = period();
  if (!p) return fail("That month is not available.", "Pick another month.");

  $("#stamp").textContent = p.published_at
    ? "published " + p.published_at.slice(0,10) : "";

  const hero = el("div", {class:"hero"});
  add(hero, el("h1", null, monthName(p.month)));
  if (p.credited_incremental == null) {
    add(hero, el("p", null,
      "Attributed performance for your tracking links. Incremental credit for this "
      + "month has not been finalised."));
  } else {
    add(hero, el("p", null, "Incremental revenue credited to you this month"));
    const big = el("div", {class:"big"}, m(p.credited_incremental));
    big.style.color = p.credited_incremental < 0 ? "var(--neg)" : "var(--ink)";
    add(hero, big);
    add(hero, el("p", null, "Agreed with the brand for " + monthName(p.month) + "."));
  }
  add(root, hero);

  const t = p.totals || {};
  const kp = el("div", {class:"kpis"});
  const card = (label, value, sub) => {
    const c = el("div", {class:"kpi"});
    add(c, el("b", null, value), el("span", null, label));
    if (sub) add(c, el("em", null, sub));
    return c;
  };
  add(kp,
    card("Clicks", i0(t.clicks)),
    card("Detail page views", i0(t.dpv), t.clicks ? pc(t.dpv/t.clicks) + " of clicks" : null),
    card("Purchases", i0(t.purchases), t.clicks ? pc(t.purchases/t.clicks) + " of clicks" : null),
    card("Attributed sales", m(t.sales),
         t.purchases ? "AOV " + m(t.sales/t.purchases) : null));
  add(root, kp);

  if (!p.rows || !p.rows.length) {
    const b = el("div", {class:"note"});
    add(b, el("b", null, "No traffic recorded for this month."),
           el("div", null, "Your tags are live. Nothing has been driven through them yet."));
    return add(root, b);
  }

  add(root, el("h2", null, "By tracking link"));
  const wrap = el("div", {class:"wrap"});
  const tbl = el("table");
  const thead = el("thead"), tr = el("tr");
  ["Ad group","Product","Clicks","DPV","Add to cart","Purchases","CVR","Sales","AOV","$/click"]
    .forEach(h => add(tr, el("th", null, h)));
  add(thead, tr); add(tbl, thead);
  const tb = el("tbody");
  p.rows.forEach(r => {
    const row = el("tr");
    const first = el("td");
    add(first, el("div", null, r.adgroup));
    if (r.publisher) {
      const sub = el("div", null, r.publisher);
      sub.style.cssText = "font-weight:400;font-size:var(--t-xs);color:var(--ink-3)";
      add(first, sub);
    }
    add(row, first, el("td", null, r.asin || "\u2014"),
        el("td", null, i0(r.clicks)), el("td", null, i0(r.dpv)),
        el("td", null, i0(r.atc)), el("td", null, i0(r.purchases)),
        el("td", null, r.clicks ? pc(r.purchases/r.clicks) : "\u2014"),
        el("td", null, m(r.sales)),
        el("td", null, r.purchases ? m(r.sales/r.purchases) : "\u2014"),
        el("td", null, r.clicks ? m(r.sales/r.clicks) : "\u2014"));
    add(tb, row);
  });
  add(tbl, tb);
  const tf = el("tfoot"), ftr = el("tr");
  add(ftr, el("td", null, "TOTAL"), el("td", null, ""),
      el("td", null, i0(t.clicks)), el("td", null, i0(t.dpv)),
      el("td", null, i0(t.atc)), el("td", null, i0(t.purchases)),
      el("td", null, t.clicks ? pc(t.purchases/t.clicks) : "\u2014"),
      el("td", null, m(t.sales)),
      el("td", null, t.purchases ? m(t.sales/t.purchases) : "\u2014"),
      el("td", null, t.clicks ? m(t.sales/t.clicks) : "\u2014"));
  add(tf, ftr); add(tbl, tf);
  add(wrap, tbl); add(root, wrap);

  const foot = el("p");
  foot.style.cssText = "color:var(--ink-3);font-size:var(--t-xs);margin-top:var(--s4)";
  foot.textContent = "Figures cover " + (p.days_with_data || 0)
    + " day(s) of recorded attribution in " + monthName(p.month)
    + ". Published by the brand; this report is read-only.";
  add(root, foot);
}

load();
</script>
"""


def upload_page(token: str) -> str:
    return _UPLOAD_HTML.replace("__TOKEN_ATTR__", html.escape(token or "", quote=True))


_UPLOAD_HTML = r"""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Upload exports</title>
<style>
:root{
  color-scheme:light;
  --bg:#F3EADA; --surface:#FFFDF8; --surface-2:#FAF3E4;
  --ink:#2C150D; --ink-2:#53372A; --ink-3:#7D6652;
  --line:#E3D6BE; --line-2:#CBB894;
  --mango:#F98403; --mango-ink:#8A4A00; --mango-tint:#FFEBD2;
  --pos:#1E641C; --pos-tint:#E6EFE1;
  --neg:#A3302B; --neg-tint:#F8E5E2;
  --warn:#8A5A00; --warn-tint:#FBF0D4;
  --hatch-est:repeating-linear-gradient(135deg,#CBB894 0 3px,#E0D2B8 3px 7px);
  --hatch-void:repeating-linear-gradient(45deg,#E3D6BE 0 2px,transparent 2px 6px);
  --f-ui:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  --f-num:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  --t-cap:10px; --t-xs:11.5px; --t-sm:13px; --t-md:14px;
  --t-n1:16px; --t-n2:20px; --t-n3:26px; --t-n4:32px; --t-n5:clamp(32px,7vw,48px);
  --s1:4px; --s2:8px; --s3:12px; --s4:16px; --s5:24px; --s6:32px; --s7:40px;
  --r:6px; --r-s:3px;
}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font:var(--t-md)/1.45 var(--f-ui);margin:0}
.num{font-family:var(--f-num);font-variant-numeric:tabular-nums}
:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
h2{font:650 var(--t-cap)/1 var(--f-ui);letter-spacing:.09em;text-transform:uppercase;
   color:var(--ink-3);margin:var(--s5) 0 var(--s2)}

.bar{position:sticky;top:0;z-index:40;background:var(--surface);
 border-bottom:1px solid var(--line);box-shadow:0 8px 16px -14px rgba(44,21,13,.55)}
.bar__r1{display:flex;align-items:center;gap:var(--s3);min-height:46px;
 padding:4px var(--s4);max-width:1320px;margin:0 auto;flex-wrap:wrap}
.bar__r2{display:flex;align-items:flex-end;gap:var(--s3);padding:6px var(--s4);
 max-width:1320px;margin:0 auto;border-top:1px solid var(--line);flex-wrap:wrap}
.sp{flex:1}
.mark{display:flex;align-items:center;gap:7px;font-weight:700;font-size:15px}
.mark i{width:9px;height:9px;border-radius:50%;background:var(--mango);flex:none}
.seg{display:flex;background:var(--surface-2);border:1px solid var(--line);
 border-radius:var(--r-s);padding:2px}
.seg button{font:650 var(--t-sm)/1 var(--f-ui);padding:7px 14px;border:0;
 border-radius:2px;background:none;color:var(--ink-3);cursor:pointer}
.seg button[aria-selected=true]{background:var(--ink);color:#FFFAF0}
main{max-width:1320px;margin:0 auto;padding:var(--s4) var(--s4) var(--s7)}

.chip{display:inline-flex;align-items:center;gap:5px;font-size:var(--t-cap);
 letter-spacing:.09em;text-transform:uppercase;font-weight:650;padding:3px 7px;
 border-radius:var(--r-s);background:var(--surface-2);color:var(--ink-3);
 border:1px solid var(--line);white-space:nowrap}
.chip b{width:6px;height:6px;border-radius:50%;background:currentColor;flex:none}
.chip--ok{background:var(--pos-tint);color:var(--pos);border-color:#C4D8BB}
.chip--warn{background:var(--warn-tint);color:var(--warn);border-color:#E7D4A4}
.chip--neg{background:var(--neg-tint);color:var(--neg);border-color:#EBC6C1}
.chip--void{background:none;border-style:dashed;border-color:var(--line-2)}

label{display:block;font-size:var(--t-cap);letter-spacing:.09em;
 text-transform:uppercase;color:var(--ink-3);font-weight:650;margin-bottom:3px}
input,select{font:var(--t-sm)/1 var(--f-ui);padding:7px 9px;border:1px solid var(--line);
 border-radius:var(--r-s);background:var(--surface);color:var(--ink)}
input[type=date],input[type=number],input[type=text]{font-size:16px;padding:5px 8px}
.btn{font:650 var(--t-sm)/1 var(--f-ui);padding:8px 13px;border:1px solid var(--line);
 border-radius:var(--r-s);background:var(--surface);color:var(--ink);cursor:pointer}
.btn--go{background:var(--ink);color:#FFFAF0;border-color:var(--ink)}
.btn--danger{color:var(--neg);border-color:#EBC6C1}
.btn:disabled{opacity:.45;cursor:default}
.presets{display:flex;gap:5px;flex-wrap:wrap}
.presets button{font:650 var(--t-xs)/1 var(--f-ui);padding:6px 10px;border-radius:999px;
 border:1px solid var(--line);background:var(--surface-2);color:var(--ink-3);cursor:pointer}
.presets button[aria-pressed=true]{background:var(--ink);color:#FFFAF0;border-color:var(--ink)}

.cov{display:flex;flex-direction:column;gap:2px}
.cov__row{display:flex;align-items:center;gap:6px;height:15px}
.cov__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);width:30px;text-align:right}
.cov__cells{display:flex;gap:1px}
.cov__cells button{width:5px;height:11px;border:0;padding:0;border-radius:1px;
 background:var(--mango);cursor:pointer}
.cov__cells .zero{background:var(--ink-3)}
.cov__cells .off{background:var(--hatch-void);box-shadow:inset 0 0 0 1px var(--line)}
.cov__n{font-size:var(--t-xs);color:var(--ink-3)}

.alert{border:1px solid var(--line);border-left:3px solid var(--ink-3);
 border-radius:var(--r);padding:11px 14px;margin:0 0 var(--s3);font-size:var(--t-sm);
 max-width:70ch;background:var(--surface)}
.alert b{display:block;margin-bottom:2px}
.alert--err{background:var(--neg-tint);border-color:#EBC6C1;border-left-color:var(--neg);color:#6E201C}
.alert--warn{background:var(--warn-tint);border-color:#E7D4A4;border-left-color:var(--warn);color:#6B4600}
.alert--info{background:var(--mango-tint);border-color:#F2D4AC;border-left-color:var(--mango);color:#6B3A00}

.sheet{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,.9fr);
 gap:var(--s4);align-items:start}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
 padding:var(--s4)}
.panel--key{border-top:2px solid var(--mango)}
.panel--key.is-neg{border-top-color:var(--neg)}
.panel--key.is-blocked{border-top-color:var(--warn)}
.hero{font:650 var(--t-n5)/1.02 var(--f-num);letter-spacing:-.02em;
 font-variant-numeric:tabular-nums;margin:var(--s1) 0;min-height:1.02em}
.hero.neg{color:var(--neg)}
.hero.void{color:var(--ink-3)}
.sub{font-size:var(--t-sm);color:var(--ink-2)}

.recpt{width:100%;border-collapse:collapse;font-size:var(--t-sm);margin-top:var(--s3)}
.recpt td{padding:6px 0;border-bottom:1px solid var(--line)}
.recpt td:last-child{text-align:right;font-family:var(--f-num);
 font-variant-numeric:tabular-nums}
.recpt tr.res td{border-bottom:3px double var(--ink);font-weight:700;
 font-size:var(--t-n1);padding-top:9px}
.recpt tr.sub td{border-bottom:0;padding-top:0;font-size:var(--t-xs);color:var(--ink-3)}
.est{background:var(--hatch-est);padding:0 4px;border-radius:2px}

.figures{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
 gap:1px;background:var(--line);border:1px solid var(--line);border-radius:var(--r);
 overflow:hidden}
.fig{background:var(--surface);padding:var(--s3) var(--s4)}
.fig__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);font-weight:650}
.fig__v{font:650 var(--t-n2)/1.1 var(--f-num);font-variant-numeric:tabular-nums;
 margin-top:3px}
.fig__n{font-size:var(--t-xs);color:var(--ink-3);margin-top:2px}

.fun{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);
 border:1px solid var(--line);border-radius:var(--r);overflow:hidden}
.fun__s{background:var(--surface);padding:var(--s3) var(--s4);position:relative}
.fun__bar{height:4px;border-radius:2px;background:var(--ink);margin-bottom:var(--s2)}
.fun__s:last-child .fun__bar{background:var(--mango)}
.fun__v{font:650 var(--t-n4)/1 var(--f-num);font-variant-numeric:tabular-nums}
.fun__k{font-size:var(--t-cap);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);font-weight:650;margin-top:4px}
.fun__r{font-size:var(--t-xs);color:var(--ink-3);margin-top:2px}

.wrap{overflow-x:auto;background:var(--surface);border:1px solid var(--line);
 border-radius:var(--r)}
table.grid{border-collapse:collapse;width:100%;font-size:var(--t-sm)}
.grid th,.grid td{padding:8px 11px;text-align:right;white-space:nowrap;
 border-bottom:1px solid var(--line)}
.grid th{background:var(--surface-2);font-size:var(--t-cap);letter-spacing:.09em;
 text-transform:uppercase;color:var(--ink-3);font-weight:650;position:sticky;top:0}
.grid th:first-child,.grid td:first-child{text-align:left}
.grid td.n{font-family:var(--f-num);font-variant-numeric:tabular-nums}
.grid tbody tr:last-child td{border-bottom:0}
.grid tr.tot td{font-weight:700;background:var(--surface-2);
 border-top:3px double var(--ink)}
.bar2{height:7px;border-radius:3px;background:var(--surface-2);min-width:60px;
 overflow:hidden;display:block}
.bar2 i{display:block;height:100%;background:var(--mango)}
.tick{display:inline-block;width:2px;height:11px;background:var(--ink-3)}
.muted{color:var(--ink-3)}
a{color:var(--mango-ink)}

.empty{background:var(--surface);border:1px dashed var(--line-2);border-radius:var(--r);
 padding:var(--s6);text-align:center;color:var(--ink-2);max-width:62ch;margin:0 auto}
.empty h3{margin:0 0 var(--s2);font-size:var(--t-n1)}

details.up{background:var(--surface);border:1px solid var(--line);
 border-left:3px solid var(--mango);border-radius:var(--r);margin-bottom:var(--s4)}
details.up>summary{cursor:pointer;padding:12px 16px;font-weight:700;font-size:var(--t-md)}
details.up .body{padding:0 16px 16px}
.row{display:flex;gap:var(--s3);align-items:flex-end;flex-wrap:wrap}

@media (max-width:980px){ .sheet{grid-template-columns:1fr} .fun{grid-template-columns:repeat(2,1fr)} }
@media (max-width:720px){
  .grid thead{display:none}
  .grid tr{display:block;border-bottom:1px solid var(--line);padding:var(--s2) 0}
  .grid td{display:flex;justify-content:space-between;border:0;padding:3px var(--s3);
   white-space:normal;text-align:right}
  .grid td::before{content:attr(data-k);font-size:var(--t-cap);letter-spacing:.09em;
   text-transform:uppercase;color:var(--ink-3);font-weight:650;text-align:left;
   margin-right:var(--s3)}
  .grid th{position:static}
}
@media print{
  .bar,.up,.presets,.btn{display:none!important}
  body{background:#fff} .panel,.wrap,.figures{break-inside:avoid}
  [hidden]{display:revert!important}
}
main{max-width:860px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
 padding:var(--s5);margin-bottom:var(--s4)}
.card h1{font:700 var(--t-n2)/1.2 var(--f-ui);margin:0 0 4px}
.grid{display:flex;gap:var(--s3);align-items:flex-end;flex-wrap:wrap;margin:var(--s4) 0}
.days{display:flex;flex-wrap:wrap;gap:3px;margin-top:var(--s2)}
.days button{font:650 var(--t-xs)/1 var(--f-num);padding:5px 7px;border-radius:var(--r-s);
 border:1px solid var(--line);background:var(--surface-2);color:var(--ink-3);cursor:pointer}
.days button.miss{background:var(--warn-tint);border-color:#E7D4A4;color:var(--warn)}
.days button[aria-pressed=true]{background:var(--ink);color:#FFFAF0;border-color:var(--ink)}
table{width:100%;border-collapse:collapse;font-size:var(--t-sm);margin-top:var(--s3)}\n#kinds td:first-child{font-weight:600}\ninput:disabled,select:disabled{opacity:.45}
th{font:650 var(--t-cap)/1 var(--f-ui);letter-spacing:.09em;text-transform:uppercase;
 color:var(--ink-3);text-align:left;padding:7px 8px;border-bottom:1px solid var(--line)}
td{padding:7px 8px;border-bottom:1px solid var(--line)}
</style>
<body data-token="__TOKEN_ATTR__">
<header class=bar>
  <div class=bar__r1>
    <span class=mark><i></i>Upload exports</span>
    <div class=sp></div>
    <span class=chip id=scope></span>
  </div>
</header>
<main>
  <div class=card>
    <h1>Upload an Amazon export</h1>
    <p class=sub style="margin:0">This page takes <b>three</b> kinds of export.
      The file's own header decides which, so the filename does not matter.
      Re-uploading a day you already sent replaces it, so running twice is safe.</p>
    <table id=kinds>
      <thead><tr><th>Export</th><th>Where from</th><th>Agency</th><th>Day</th></tr></thead>
      <tbody>
        <tr><td>Attribution &mdash; ad groups</td><td>Attribution &rarr; Campaigns</td>
            <td>required</td><td>required</td></tr>
        <tr><td>Attribution &mdash; tags</td><td>Attribution &rarr; Tags</td>
            <td>not used</td><td>not used</td></tr>
        <tr><td>Sales / revenue</td><td>Seller Central business or sales report</td>
            <td>not used</td><td>not used &mdash; dates are read from the file</td></tr>
      </tbody>
    </table>
    <div class=grid id=form></div>
    <div id=kind></div>
    <div id=out role=status aria-live=polite></div>
  </div>
  <div class=card id=gaps></div>
  <div class=card id=log></div>
</main>

<script>
"use strict";
const TOKEN = document.body.dataset.token || "";
let CTX = null, DAY = "";

const $ = s => document.querySelector(s);
function el(tag, attrs, text){
  const n = document.createElement(tag);
  if (attrs) for (const k in attrs) { if (attrs[k] != null) n.setAttribute(k, attrs[k]); }
  if (text != null) n.textContent = String(text);   /* never innerHTML */
  return n;
}
function add(p, ...k){ k.forEach(x => x != null && p.append(x)); return p; }

/* Mirrors parse.sniff on the server. Advisory only — the server decides. */
function kindOf(header){
  const head = header.replace(/^\uFEFF/, "").toLowerCase();
  const cells = head.split(",").map(c => c.replace(/^"|"$/g, "").trim());
  const has = n => cells.includes(n);
  if (has("attribution tags") && has("ad group")) return "TAGS";
  if (has("ad group") && (has("total purchases") || has("click-throughs")))
    return "ADGROUPS";
  const dateish = cells.some(c => /date|time/.test(c));
  const amountish = cells.some(c => /sales|revenue|amount|total/.test(c));
  if (dateish && amountish) return "SALES";
  return "UNKNOWN";
}

function classify(f){
  const host = $("#kind");
  if (!f) { host.replaceChildren(); return; }
  const r = new FileReader();
  r.onload = () => {
    const kind = kindOf(String(r.result).split(/\r?\n/)[0] || "");
    const needsDay = kind === "ADGROUPS";
    $("#agency").disabled = !needsDay;
    $("#day").disabled = !needsDay;
    const msg = {
      ADGROUPS: "Ad-group export. Set Agency and Day below.",
      TAGS: "Tags export \u2014 link mapping. Agency and Day are not used.",
      SALES: "Sales export. Agency and Day are not used; dates come from the file.",
      UNKNOWN: "Header not recognised. The server will reject this unless it is "
             + "an Attribution or sales export.",
    }[kind];
    host.replaceChildren(el("div",
      {class:"alert alert--" + (kind === "UNKNOWN" ? "warn" : "info")},
      "DETECTED " + kind + " \u2014 " + msg));
  };
  r.readAsText(f.slice(0, 4096));
}

async function boot(){
  const r = await fetch("/api/upload-context?token=" + encodeURIComponent(TOKEN));
  if (!r.ok) { return note($("#out"), "That link is not valid.", "err"); }
  CTX = await r.json();
  DAY = CTX.yesterday;
  $("#scope").textContent = CTX.scope;
  draw();
}

function note(host, text, kind){
  host.replaceChildren(el("div", {class:"alert alert--" + (kind||"info")}, text));
}

function draw(){
  const f = $("#form"); f.replaceChildren();
  const wrap = (lab, node) => add(el("div"), el("label", null, lab), node);

  const file = el("input", {type:"file", id:"file", accept:".csv,.txt,.tsv"});
  file.onchange = () => classify(file.files[0]);
  const ag = el("select", {id:"agency"});
  (CTX.agencies || []).forEach(a => add(ag, el("option", {value:a.slug}, a.name)));
  if (!(CTX.agencies || []).length)
    add(ag, el("option", {value:""}, "\u2014 no agencies \u2014"));
  const day = el("input", {type:"date", id:"day", value:DAY, max:CTX.yesterday});
  day.onchange = () => { DAY = day.value; };
  const go = el("button", {class:"btn btn--go", id:"go"}, "Upload");
  go.onclick = send;
  add(f, wrap("File", file), wrap("Agency", ag), wrap("Day", day), go);

  const g = $("#gaps"); g.replaceChildren();
  add(g, el("h2", null, "Days not yet uploaded, last 30"));
  const miss = CTX.missing_last_30 || [];
  if (!miss.length) {
    add(g, el("p", {class:"sub"}, "None \u2014 every day of the last 30 is in."));
  } else {
    add(g, el("p", {class:"sub"}, miss.length + " missing. Click one to target it."));
    const row = el("div", {class:"days"});
    miss.slice(-30).forEach(dd => {
      const b = el("button", {type:"button", class:"miss"}, dd.slice(5));
      b.setAttribute("aria-pressed", String(dd === DAY));
      b.onclick = () => { DAY = dd; $("#day").value = dd; draw(); };
      add(row, b);
    });
    add(g, row);
  }
  if (!CTX.has_tags)
    add(g, el("div", {class:"alert alert--warn"},
      "No tag mapping uploaded yet. Send the Attribution Tags export first, "
      + "or ad groups will show as unmapped."));

  const l = $("#log"); l.replaceChildren();
  add(l, el("h2", null, "Last 10 uploads"));
  if (!(CTX.uploads || []).length) {
    add(l, el("p", {class:"sub"}, "Nothing uploaded yet."));
  } else {
    const t = el("table"), hh = el("tr");
    ["When","Kind","File","Rows","Scope"].forEach(h => add(hh, el("th", null, h)));
    add(t, add(el("thead"), hh));
    const tb = el("tbody");
    CTX.uploads.forEach(u => {
      const tr = el("tr");
      add(tr, el("td", null, (u.when||"").replace("T"," ").slice(0,16)),
          el("td", null, u.kind), el("td", null, u.file),
          el("td", null, u.rows), el("td", null, u.detail || "\u2014"));
      add(tb, tr);
    });
    add(t, tb); add(l, t);
  }
}

async function send(){
  const file = $("#file"), go = $("#go"), out = $("#out");
  if (!file.files[0]) return note(out, "Choose a file first.", "err");
  go.disabled = true;
  note(out, "Uploading\u2026");
  const fd = new FormData();
  fd.append("admin", TOKEN);
  fd.append("file", file.files[0]);
  fd.append("agency", $("#agency").value || "");
  fd.append("day", $("#day").value || "");
  let j = {}, ok = false;
  try {
    const r = await fetch("/api/upload", {method:"POST", body:fd});
    ok = r.ok;
    try { j = await r.json(); } catch(e) {}
    if (!ok && !j.detail) j.detail = "HTTP " + r.status;
  } catch(e) { j = {detail: String(e)}; }
  go.disabled = false;
  /* A machine reading this page needs one unambiguous marker, not a colour. */
  note(out, (ok ? "UPLOAD OK \u2014 " : "UPLOAD FAILED \u2014 ")
            + (j.detail || ""), ok ? "info" : "err");
  if (ok) { file.value = ""; await boot(); }
}

boot();
</script>
"""
