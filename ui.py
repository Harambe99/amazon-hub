"""
The single page. Two tabs: Incremental Revenue and Attribution Performance.

Served as one HTML string. The admin page is the same page with an upload panel,
so there is only ever one renderer to keep correct.

Palette is Nature's Blooms: espresso #2C150D, cream #F7F1E4, mango #F98403.
"""

LANDING = """<!doctype html><meta charset=utf-8>
<title>Nature's Blooms — Amazon Hub</title>
<style>
 body{font:15px/1.6 ui-sans-serif,system-ui,-apple-system,sans-serif;
      background:#F7F1E4;color:#2C150D;margin:0;
      display:grid;place-items:center;min-height:100vh}
 .c{max-width:520px;padding:40px;text-align:center}
 h1{font-size:26px;margin:0 0 10px}
 p{color:#6B5244;margin:0 0 6px}
 code{background:#EFE5D2;padding:2px 7px;border-radius:5px;font-size:13px}
</style>
<div class=c>
  <h1>Nature's Blooms — Amazon Hub</h1>
  <p>This page needs an access link.</p>
  <p style="margin-top:18px"><code>/hub?token=…</code> for the agency view<br>
     <code>/admin?admin=…</code> to upload</p>
</div>"""


def landing() -> str:
    return LANDING


def page(token: str, admin: bool) -> str:
    return (_HTML
            .replace("__TOKEN__", token or "")
            .replace("__ADMIN__", "1" if admin else "0"))


_HTML = r"""<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Nature's Blooms — Amazon Hub</title>
<style>
:root{
  --ink:#2C150D; --bg:#F7F1E4; --panel:#fff; --line:#E2D5BE; --mut:#6B5244;
  --faint:#9C8572; --mango:#F98403; --green:#1E641C; --red:#A3302B; --r:14px;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
     font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
header{padding:20px 28px 0;max-width:1240px;margin:0 auto}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:20px}
.dot{width:10px;height:10px;border-radius:50%;background:var(--mango)}
.sub{color:var(--mut);font-size:13px;margin-top:3px}
nav{display:flex;gap:4px;margin:18px 0 0;border-bottom:1px solid var(--line)}
nav button{background:none;border:0;padding:10px 16px;font:inherit;font-size:14px;
  color:var(--mut);cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px}
nav button.on{color:var(--ink);font-weight:600;border-bottom-color:var(--mango)}
main{max-width:1240px;margin:0 auto;padding:22px 28px 60px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px}
.card .k{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--faint)}
.card .v{font-size:25px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums}
.card .n{font-size:12px;color:var(--mut);margin-top:3px}
.pos{color:var(--green)} .neg{color:var(--red)}
h2{font-size:15px;margin:26px 0 10px;letter-spacing:.01em}
.wrap{overflow-x:auto;background:var(--panel);border:1px solid var(--line);
      border-radius:var(--r)}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{padding:9px 12px;text-align:right;white-space:nowrap;
      border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}
th{background:#FBF7EE;font-size:11px;letter-spacing:.05em;text-transform:uppercase;
   color:var(--faint);font-weight:600;position:sticky;top:0}
th:first-child,td:first-child{text-align:left}
tbody tr:last-child td{border-bottom:0}
tr.tot td{font-weight:700;background:#FBF7EE;border-top:2px solid var(--ink)}
.muted{color:var(--faint)}
.note{background:#FFF6E6;border:1px solid #F0DCB4;border-left:3px solid var(--mango);
      border-radius:10px;padding:11px 14px;font-size:13px;color:#5C4428;margin:14px 0}
.warn{background:#FDECEC;border-color:#F0C9C9;border-left-color:var(--red);color:#7A2B27}
.empty{background:var(--panel);border:1px dashed var(--line);border-radius:var(--r);
       padding:34px;text-align:center;color:var(--mut)}
.bar{height:7px;border-radius:4px;background:#EFE5D2;overflow:hidden;min-width:70px}
.bar>i{display:block;height:100%;background:var(--mango)}
label{font-size:12px;color:var(--mut);display:block;margin-bottom:4px}
select,input[type=text],input[type=number],input[type=file]{
  font:inherit;font-size:13px;padding:7px 9px;border:1px solid var(--line);
  border-radius:9px;background:#fff;color:var(--ink)}
button.go{background:var(--ink);color:#F9F4EA;border:0;border-radius:9px;
  padding:9px 15px;font:inherit;font-size:13px;font-weight:600;cursor:pointer}
button.go:disabled{opacity:.5;cursor:default}
.row{display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);
       padding:16px;margin-bottom:16px}
.ok{color:var(--green);font-size:13px} .er{color:var(--red);font-size:13px}
.pill{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;
      background:#EFE5D2;color:var(--mut)}
code{background:#EFE5D2;padding:1px 6px;border-radius:5px;font-size:12px}
.ranger{display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap;
  background:var(--panel);border:1px solid var(--line);border-radius:var(--r);
  padding:12px 14px;margin-top:16px}
.quick{display:flex;gap:6px;flex-wrap:wrap;margin-left:auto}
.chip{background:#EFE5D2;border:0;border-radius:999px;padding:6px 12px;
  font:inherit;font-size:12px;color:var(--mut);cursor:pointer}
.chip:hover{background:#E2D5BE;color:var(--ink)}
input[type=date]{font:inherit;font-size:13px;padding:6px 9px;border:1px solid var(--line);
  border-radius:9px;background:#fff;color:var(--ink)}
.up{display:block;background:var(--panel);border:1px solid var(--line);
  border-left:3px solid var(--mango);border-radius:var(--r);margin-top:16px}
.uphead{padding:12px 16px 0;font-size:14px;font-weight:700;letter-spacing:.01em;
  display:flex;align-items:center;gap:8px}
.updot{width:7px;height:7px;border-radius:50%;background:var(--mango);
  display:inline-block}
.up .body{padding:8px 16px 16px}
.up .row{align-items:flex-end}
.up input[type=file]{padding:7px 9px;background:#FBF7EE}
</style>

<header>
  <div class=brand><span class=dot></span>Nature's Blooms — Amazon Hub</div>
  <div class=sub id=sub>Loading…</div>
  <div id=adminbar></div>
  <div id=ranger></div>
  <nav>
    <button data-v=inc class=on>Incremental revenue</button>
    <button data-v=att>Attribution performance</button>
  </nav>
</header>
<main id=main></main>

<script>
const TOKEN="__TOKEN__", IS_ADMIN="__ADMIN__"==="1";
let DATA=null, VIEW="inc";

const $=s=>document.querySelector(s);
const el=(t,a,h)=>{const n=document.createElement(t);
  if(a)for(const k in a)n.setAttribute(k,a[k]); if(h!=null)n.innerHTML=h; return n;};
const m=n=>n==null||n===""||!isFinite(n)?"—":
  (n<0?"-":"")+"$"+Math.abs(n).toLocaleString("en-US",
    {minimumFractionDigits:2,maximumFractionDigits:2});
const m0=n=>n==null||!isFinite(n)?"—":
  (n<0?"-":"")+"$"+Math.abs(n).toLocaleString("en-US",{maximumFractionDigits:0});
const i0=n=>n==null||!isFinite(n)?"—":Number(n).toLocaleString("en-US");
const pc=n=>n==null||!isFinite(n)?"—":(n*100).toFixed(1)+"%";

let RANGE={start:"",end:""};
async function load(){
  const q=new URLSearchParams({token:TOKEN});
  if(RANGE.start)q.set("start",RANGE.start);
  if(RANGE.end)q.set("end",RANGE.end);
  const r=await fetch("/api/data?"+q);
  if(!r.ok){$("#main").innerHTML=
      `<div class="note warn">Could not load (${r.status}). Check the access link.</div>`;
    return;}
  DATA=await r.json();
  RANGE={start:DATA.range.start,end:DATA.range.end};
  render();
}

function render(){
  const d=DATA, r=d.range;
  $("#sub").textContent = d.any_data
    ? `${r.start} to ${r.end} · ${r.days} day${r.days===1?"":"s"}`
    : "No data uploaded yet";
  drawRanger();
  if(IS_ADMIN)drawAdminBar();
  document.querySelectorAll("nav button").forEach(b=>
    b.classList.toggle("on",b.dataset.v===VIEW));
  const fn={inc:viewInc,att:viewAtt}[VIEW];
  $("#main").innerHTML=""; fn($("#main"));
}

/* ---------------- date range ---------------- */
function drawRanger(){
  const r=DATA.range, host=$("#ranger"); host.innerHTML="";
  const bar=el("div",{class:"ranger"});
  const mk=(lab,val,on)=>{const w=el("div");w.append(el("label",null,lab));
    const i=el("input",{type:"date",value:val});
    if(r.bounds.min)i.setAttribute("min",r.bounds.min);
    if(r.bounds.max)i.setAttribute("max",r.bounds.max);
    i.onchange=()=>on(i.value); w.append(i); return w;};
  bar.append(mk("From",r.start,v=>{RANGE.start=v;load();}));
  bar.append(mk("To",r.end,v=>{RANGE.end=v;load();}));
  const quick=el("div",{class:"quick"});
  const add=(lab,fn)=>{const b=el("button",{class:"chip"},lab);
    b.onclick=()=>{const[s,e]=fn();RANGE={start:s,end:e};load();};quick.append(b);};
  const iso=d=>d.toISOString().slice(0,10);
  const maxD=()=>r.bounds.max?new Date(r.bounds.max+"T00:00:00"):new Date();
  add("Yesterday",()=>{const d=maxD();return[iso(d),iso(d)];});
  add("Last 7",()=>{const e=maxD(),s=new Date(e);s.setDate(s.getDate()-6);
    return[iso(s),iso(e)];});
  add("Last 30",()=>{const e=maxD(),s=new Date(e);s.setDate(s.getDate()-29);
    return[iso(s),iso(e)];});
  add("This month",()=>{const e=maxD(),s=new Date(e.getFullYear(),e.getMonth(),1);
    return[iso(s),iso(e)];});
  add("All",()=>[r.bounds.min||r.start,r.bounds.max||r.end]);
  bar.append(quick);
  host.append(bar);
}

/* ---------------- incremental ---------------- */
function viewInc(root){
  const n=DATA.incremental;
  if(!DATA.has_sales){
    root.append(el("div",{class:"empty"},
      "<b>No sales data yet.</b><br>Upload a sales export and this fills in. "+
      "Incremental revenue is total Amazon revenue less the frozen baseline."));
  }
  const cards=el("div",{class:"cards"});
  const card=(k,v,note,cls)=>cards.append(el("div",{class:"card"},
    `<div class=k>${k}</div><div class="v ${cls||''}">${v}</div>`+
    (note?`<div class=n>${note}</div>`:"")));
  card("Total Amazon revenue",m(n.total_sales),
       `${n.sales_days_with_data} of ${n.days} day${n.days===1?"":"s"} with data`);
  card("Baseline (pro-rata)",m(n.baseline_pro_rata),
       `${m0(n.baseline_monthly)}/month, frozen`);
  card("Incremental revenue",m(n.incremental),
       n.uplift_pct==null?"no baseline":pc(n.uplift_pct)+" vs baseline",
       n.incremental>=0?"pos":"neg");
  card("Attributed to the agency",m(n.attributed_sales),
       n.attributed_share_of_incremental==null?"—":
       pc(n.attributed_share_of_incremental)+" of incremental");
  card(`Commission @ ${pc(n.commission_pct)}`,m(n.commission_due),
       "on incremental, floored at zero");
  root.append(cards);

  if(n.incremental<0){
    root.append(el("div",{class:"note warn"},
      "<b>Incremental is negative.</b> Revenue in this window is below the frozen "+
      "baseline, so no commission is due. The figure is shown as-is rather than "+
      "floored, because a shortfall is information."));
  }
  if(DATA.has_sales && n.attributed_sales>0 && n.incremental>0 &&
     n.attributed_sales>n.incremental){
    root.append(el("div",{class:"note"},
      "<b>Attributed sales exceed incremental.</b> The agency's tracked sales are larger "+
      "than the total uplift, which means some attributed orders would likely have "+
      "happened anyway, or another channel went backwards. Worth agreeing how that "+
      "is treated before invoicing."));
  }
  root.append(el("div",{class:"note"},
    "<b>How incremental is calculated.</b> Total Amazon revenue in the window, less "+
    "the monthly baseline scaled to the same number of days. The baseline is frozen "+
    "deliberately: a rolling baseline punishes the agency for its own success, "+
    "because every good month raises the bar."));

  if(DATA.sales_days.length){
    root.append(el("h2",null,"Daily revenue"));
    const mx=Math.max(...DATA.sales_days.map(r=>r.sales),1);
    const t=el("table"); t.innerHTML=
      "<thead><tr><th>Date</th><th>Revenue</th><th style=width:45%>&nbsp;</th></tr></thead>";
    const tb=el("tbody");
    DATA.sales_days.forEach(r=>{
      const tr=el("tr");
      tr.append(el("td",null,r.date), el("td",null,m(r.sales)),
        el("td",null,`<div class=bar><i style="width:${(r.sales/mx*100).toFixed(1)}%"></i></div>`));
      tb.append(tr);
    });
    t.append(tb); {const _w=el("div",{class:"wrap"});_w.append(t);root.append(_w);}
  }
}

/* ---------------- attribution ---------------- */
function viewAtt(root){
  if(!DATA.has_attribution){
    root.append(el("div",{class:"empty"},
      "<b>No attribution data in this date range.</b><br>"+
      "Upload an Amazon Attribution ad-group export and tag it with the day it covers."));
    return;
  }
  const t=DATA.total, cards=el("div",{class:"cards"});
  const card=(k,v,n)=>cards.append(el("div",{class:"card"},
    `<div class=k>${k}</div><div class=v>${v}</div>`+(n?`<div class=n>${n}</div>`:"")));
  card("Clicks",i0(t.clicks));
  card("Detail page views",i0(t.dpv),t.click_to_dpv==null?"":pc(t.click_to_dpv)+" of clicks");
  card("Add to cart",i0(t.atc),t.dpv_to_atc==null?"":pc(t.dpv_to_atc)+" of DPV");
  card("Purchases",i0(t.purchases),t.cvr==null?"":pc(t.cvr)+" of clicks");
  card("Attributed sales",m(t.sales),t.aov==null?"":"AOV "+m(t.aov));
  card("Brand Referral Bonus",m(t.brb),"paid back by Amazon");
  root.append(cards);

  if(t.clicks===0){
    root.append(el("div",{class:"note"},
      "<b>No traffic recorded yet.</b> Every ad group is at zero, so the tags are "+
      "live but nothing has been driven through them. Nothing is wrong with the setup."));
  }

  root.append(el("h2",null,"By ad group"));
  const tbl=el("table");
  tbl.innerHTML="<thead><tr><th>Ad group</th><th>Product</th><th>Clicks</th>"+
    "<th>DPV</th><th>ATC</th><th>Purchases</th><th>CVR</th><th>Sales</th>"+
    "<th>AOV</th><th>$/click</th><th>Referral bonus</th></tr></thead>";
  const tb=el("tbody");
  DATA.rows.forEach(r=>{
    const tr=el("tr");
    const prod=r.asin?`<a href="${r.dest_url}" target=_blank rel=noopener>${r.asin}</a>`
                     :'<span class=muted>unmapped</span>';
    [`<b>${r.adgroup}</b><div class=muted style=font-size:11px>${r.publisher||""}</div>`,
     prod,i0(r.clicks),i0(r.dpv),i0(r.atc),i0(r.purchases),pc(r.cvr),
     m(r.sales),m(r.aov),m(r.rev_per_click),m(r.brb)]
      .forEach(v=>tr.append(el("td",null,v)));
    tb.append(tr);
  });
  const tr=el("tr",{class:"tot"});
  ["TOTAL","",i0(t.clicks),i0(t.dpv),i0(t.atc),i0(t.purchases),pc(t.cvr),
   m(t.sales),m(t.aov),m(t.rev_per_click),m(t.brb)]
    .forEach(v=>tr.append(el("td",null,v)));
  tb.append(tr); tbl.append(tb);
  {const _w=el("div",{class:"wrap"});_w.append(tbl);root.append(_w);}

  const asins=new Set(DATA.rows.map(r=>r.asin).filter(Boolean));
  if(asins.size===1 && DATA.rows.length>1){
    root.append(el("div",{class:"note"},
      "<b>All ad groups point at the same product.</b> Every tag resolves to "+
      `<code>${[...asins][0]}</code>, so this table compares placements, not products. `+
      "To see which product each one sells, create a separate attribution tag per ASIN."));
  }
  if(DATA.series.length>1){
    root.append(el("h2",null,"By day"));
    const mx=Math.max(...DATA.series.map(r=>r.sales),1);
    const t3=el("table");
    t3.innerHTML="<thead><tr><th>Date</th><th>Clicks</th><th>Purchases</th>"+
      "<th>Attributed sales</th><th style=width:35%>&nbsp;</th></tr></thead>";
    const b3=el("tbody");
    DATA.series.forEach(r=>{const tr=el("tr");
      [r.date,i0(r.clicks),i0(r.purchases),m(r.sales),
       `<div class=bar><i style="width:${(r.sales/mx*100).toFixed(1)}%"></i></div>`]
        .forEach(v=>tr.append(el("td",null,v)));
      b3.append(tr);});
    t3.append(b3); {const _w=el("div",{class:"wrap"});_w.append(t3);root.append(_w);}
  }

  const dd=DATA.range.attribution_days_with_data, nd=DATA.range.days;
  if(dd<nd){
    root.append(el("div",{class:"note"},
      `<b>${dd} of ${nd} days in this range have attribution data.</b> `+
      "The totals above cover only the days uploaded, so they are not a full-range "+
      "figure until every day is in."));
  }

  if(DATA.snapshots.length){
    root.append(el("h2",null,"Snapshots — reconciliation only"));
    root.append(el("div",{class:"note"},
      "<b>Snapshots are never added to the daily totals.</b> A month-to-date export "+
      "already contains every day inside it, so summing both would double-count. "+
      "These are here to check the dailies add up."));
    const t4=el("table");
    t4.innerHTML="<thead><tr><th>Label</th><th>From</th><th>To</th>"+
      "<th>Ad groups</th><th>Clicks</th><th>Sales</th></tr></thead>";
    const b4=el("tbody");
    DATA.snapshots.forEach(x=>{const tr=el("tr");
      [x.label,x.start,x.end,i0(x.n),i0(x.clicks),m(x.sales)]
        .forEach(v=>tr.append(el("td",null,v)));
      b4.append(tr);});
    t4.append(b4); {const _w=el("div",{class:"wrap"});_w.append(t4);root.append(_w);}
  }

  if(DATA.tags.length){
    root.append(el("h2",null,"Tag mapping"));
    const t2=el("table");
    t2.innerHTML="<thead><tr><th>Ad group</th><th>Channel</th><th>Publisher</th>"+
      "<th>ASIN</th><th>Tag id</th></tr></thead>";
    const b2=el("tbody");
    DATA.tags.forEach(x=>{
      const tr=el("tr");
      [x.adgroup,x.channel,x.publisher,
       x.asin?`<a href="${x.dest_url}" target=_blank rel=noopener>${x.asin}</a>`:"—",
       `<span class=muted style=font-size:11px>${(x.tag_id||"").slice(0,16)}…</span>`]
        .forEach(v=>tr.append(el("td",null,v)));
      b2.append(tr);
    });
    t2.append(b2); {const _w=el("div",{class:"wrap"});_w.append(t2);root.append(_w);}
  }
}

/* ---------------- admin strip ---------------- */
function drawAdminBar(){
  const host=$("#adminbar"); if(host.dataset.done)return; host.dataset.done="1";
  const det=el("section",{class:"up open"});
  det.append(el("div",{class:"uphead"},
    "<span class=updot></span>Upload exports"));
  const b=el("div",{class:"body"});

  b.append(el("div",{class:"sub",style:"margin-bottom:10px"},
    "The file's own header decides what it is, so the filename does not matter. "+
    "An ad-group export needs a window: pick a single day for something summable, "+
    "or a start and end for a snapshot."));
  const row=el("div",{class:"row"});
  const f=el("input",{type:"file",accept:".csv,.txt,.tsv"});
  const scope=el("select");
  scope.append(el("option",{value:"day"},"Single day"),
               el("option",{value:"range"},"Snapshot (range)"));
  const dy=el("input",{type:"date"});
  const st=el("input",{type:"date"}); const en=el("input",{type:"date"});
  const lab=el("input",{type:"text",placeholder:"label",size:"12"});
  const btn=el("button",{class:"go"},"Upload");
  const wf=el("div"); wf.append(el("label",null,"File")); wf.append(f);
  const ws=el("div"); ws.append(el("label",null,"Window")); ws.append(scope);
  const wd=el("div"); wd.append(el("label",null,"Day")); wd.append(dy);
  const w1=el("div",{style:"display:none"}); w1.append(el("label",null,"Start")); w1.append(st);
  const w2=el("div",{style:"display:none"}); w2.append(el("label",null,"End")); w2.append(en);
  const w3=el("div",{style:"display:none"}); w3.append(el("label",null,"Label")); w3.append(lab);
  scope.onchange=()=>{const r=scope.value==="range";
    wd.style.display=r?"none":""; w1.style.display=w2.style.display=w3.style.display=r?"":"none";};
  row.append(wf,ws,wd,w1,w2,w3,btn); b.append(row);
  const out=el("div",{style:"margin-top:9px"}); b.append(out);
  btn.onclick=async()=>{
    if(!f.files[0]){out.innerHTML='<span class=er>Choose a file first.</span>';return;}
    btn.disabled=true; out.textContent="Uploading…";
    const fd=new FormData();
    fd.append("admin",TOKEN); fd.append("file",f.files[0]);
    if(scope.value==="range"){fd.append("start",st.value);fd.append("end",en.value);
      fd.append("label",lab.value);}
    else fd.append("day",dy.value);
    try{
      const r=await fetch("/api/upload",{method:"POST",body:fd});
      const j=await r.json();
      out.innerHTML=r.ok?`<span class=ok>✓ ${j.detail}</span>`
                        :`<span class=er>${j.detail||j.message||"Upload failed"}</span>`;
      if(r.ok){f.value=""; RANGE={start:"",end:""}; await load();}
    }catch(e){out.innerHTML=`<span class=er>${e.message}</span>`;}
    btn.disabled=false;
  };

  b.append(el("div",{style:"border-top:1px solid var(--line);margin:14px 0 12px"}));
  const r2=el("div",{class:"row"});
  const bb=el("input",{type:"number",step:"1",value:DATA.settings.baseline_monthly});
  const cc=el("input",{type:"number",step:"1",min:"0",max:"100",
                       value:Math.round((DATA.settings.commission_pct||0)*100)});
  const sb=el("button",{class:"go"},"Save");
  const q1=el("div"); q1.append(el("label",null,"Baseline $/month")); q1.append(bb);
  const q2=el("div"); q2.append(el("label",null,"Commission %")); q2.append(cc);
  r2.append(q1,q2,sb); b.append(r2);
  const so=el("div",{style:"margin-top:8px"}); b.append(so);
  sb.onclick=async()=>{
    const fd=new FormData(); fd.append("admin",TOKEN);
    fd.append("baseline_monthly",bb.value);
    fd.append("commission_pct",String(Number(cc.value)/100));
    const r=await fetch("/api/settings",{method:"POST",body:fd});
    so.innerHTML=r.ok?'<span class=ok>✓ saved</span>':'<span class=er>failed</span>';
    if(r.ok)await load();
  };
  b.append(el("div",{class:"note",style:"margin-bottom:0"},
    "Freeze the baseline before the campaign starts, measured from the months "+
    "immediately before the agency began. A rolling baseline punishes them for "+
    "their own success. Agree the figure in writing before any invoice."));

  if(DATA.uploads.length){
    const t=el("table",{style:"margin-top:14px"});
    t.innerHTML="<thead><tr><th>When</th><th>Kind</th><th>File</th><th>Rows</th>"+
                "<th>Scope</th></tr></thead>";
    const tb=el("tbody");
    DATA.uploads.forEach(u=>{const tr=el("tr");
      [u.when.replace("T"," ").slice(0,16),`<span class=pill>${u.kind}</span>`,
       u.file,i0(u.rows),u.detail||"—"].forEach(v=>tr.append(el("td",null,v)));
      tb.append(tr);});
    t.append(tb);
    const w=el("div",{class:"wrap"}); w.append(t); b.append(w);
  }
  det.append(b); host.append(det);
}
document.querySelectorAll("nav button").forEach(b=>
  b.onclick=()=>{VIEW=b.dataset.v; render();});
load();
</script>"""
