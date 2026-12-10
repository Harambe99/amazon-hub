"""
Render test for the single page.

Why this exists: the page shipped once with a missing table. `root.append(x)`
returns undefined in the DOM, so `root.append(el(...)).lastChild.append(t)` threw
a TypeError at runtime and the table silently never appeared. The syntax was
perfectly valid, so `node --check` passed and the bug reached production.

Checking syntax is not enough. This executes the real render functions against a
DOM stub in Node, with realistic data, and fails on any thrown error. It will not
catch a visual bug, but it catches anything that throws while drawing.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ui  # noqa: E402

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

# Shaped like a real /api/data response, with every branch populated so the
# tables, notes and totals all get exercised.
SAMPLE = {
    "ok": True,
    "settings": {"baseline_monthly": 1000.0, "commission_pct": 0.2},
    "range": {"start": "2026-01-01", "end": "2026-01-03", "days": 3,
              "bounds": {"min": "2026-01-01", "max": "2026-01-03"},
              "attribution_days_with_data": 2},
    "rows": [
        {"adgroup": "g1", "channel": "Social", "publisher": "Facebook",
         "clicks": 100, "dpv": 60, "atc": 20, "purchases": 5, "sales": 250.0,
         "brb": 10.0, "click_to_dpv": 0.6, "dpv_to_atc": 0.33,
         "atc_to_purchase": 0.25, "cvr": 0.05, "aov": 50.0, "rev_per_click": 2.5,
         "asin": "B0TESTASIN", "dest_url": "https://example.com/dp/B0TESTASIN",
         "tag_id": "AAAA1111"},
        {"adgroup": "g2", "channel": "Social", "publisher": "Facebook",
         "clicks": 0, "dpv": 0, "atc": 0, "purchases": 0, "sales": 0.0, "brb": 0.0,
         "click_to_dpv": None, "dpv_to_atc": None, "atc_to_purchase": None,
         "cvr": None, "aov": None, "rev_per_click": None,
         "asin": "B0TESTASIN", "dest_url": "https://example.com/dp/B0TESTASIN",
         "tag_id": "BBBB2222"},
    ],
    "total": {"adgroup": "TOTAL", "clicks": 100, "dpv": 60, "atc": 20,
              "purchases": 5, "sales": 250.0, "brb": 10.0, "click_to_dpv": 0.6,
              "dpv_to_atc": 0.33, "atc_to_purchase": 0.25, "cvr": 0.05,
              "aov": 50.0, "rev_per_click": 2.5},
    "series": [{"date": "2026-01-01", "clicks": 60, "purchases": 3, "sales": 150.0},
               {"date": "2026-01-02", "clicks": 40, "purchases": 2, "sales": 100.0}],
    "incremental": {"total_sales": 900.0, "baseline_monthly": 1000.0,
                    "baseline_pro_rata": 100.0, "incremental": 800.0,
                    "uplift_pct": 8.0, "days": 3, "attributed_sales": 250.0,
                    "attributed_share_of_incremental": 0.3125,
                    "commission_due": 160.0, "commission_pct": 0.2,
                    "sales_days_with_data": 3},
    "sales_days": [{"date": "2026-01-01", "sales": 300.0},
                   {"date": "2026-01-02", "sales": 300.0},
                   {"date": "2026-01-03", "sales": 300.0}],
    "tags": [{"adgroup": "g1", "channel": "Social", "publisher": "Facebook",
              "tag_id": "AAAA1111", "asin": "B0TESTASIN",
              "dest_url": "https://example.com/dp/B0TESTASIN"}],
    "snapshots": [{"key": "k", "label": "MTD", "start": "2026-01-01",
                   "end": "2026-01-31", "uploaded": "2026-01-31T00:00:00+00:00",
                   "n": 2, "sales": 900.0, "clicks": 400}],
    "uploads": [{"when": "2026-01-03T10:00:00+00:00", "kind": "ADGROUPS",
                 "file": "x.csv", "rows": 2, "detail": "day 2026-01-03"}],
    "has_sales": True, "has_attribution": True, "any_data": True,
    "role": "internal",
    "months": [{"month": "2026-01", "revenue": 21235.19, "source": "manual",
                "note": "<img src=x onerror=alert(1)>", "updated": "2026-02-01T10:00:00+00:00"}],
    "agencies": [{"slug": "scalex", "name": "<svg onload=alert(2)>ScaleX",
                  "active": True, "token": "tok-aaaaaaaaaaaaaaaaaaaaaaaa",
                  "created": "2026-01-01T00:00:00+00:00"},
                 {"slug": "agency-b", "name": "Agency B", "active": True,
                  "token": "tok-bbbbbbbbbbbbbbbbbbbbbbbb", "created": ""}],
    "agency_totals": {"scalex": {"slug": "scalex", "adgroups": 2, "clicks": 100,
                                 "purchases": 5, "sales": 250.0},
                      "": {"slug": "", "adgroups": 1, "clicks": 3,
                           "purchases": 0, "sales": 0.0}},
    "credits": {"2026-01": {"scalex": 1500.0}},
    "published": {"scalex": {"when": "2026-02-01T10:00:00+00:00",
                             "months": ["2026-01"], "ok": True, "detail": "ok"}},
    "agency_base_url": "https://agency.example.com",
    "can_publish": True,
}

HARNESS = r"""
// Minimal DOM stub. append() deliberately returns undefined, exactly as the real
// DOM does — that is the behaviour the production bug relied on being different.
function mkEl(tag){
  const n = {
    tagName:(tag||"div").toUpperCase(), children:[], attrs:{}, style:{}, dataset:{},
    _html:"", _text:"", hidden:false, classList:{add(){},remove(){},toggle(){}},
    setAttribute(k,v){this.attrs[k]=v;}, getAttribute(k){return this.attrs[k];},
    removeAttribute(k){delete this.attrs[k];},
    append(...kids){ kids.forEach(k=>this.children.push(k)); },   // returns undefined
    appendChild(k){ this.children.push(k); return k; },
    replaceChildren(...kids){ this.children = kids.slice(); },     // returns undefined
    remove(){}, contains(){return false;}, focus(){}, closest(){return null;},
    addEventListener(){}, onclick:null, onchange:null,
    get innerHTML(){return this._html;}, set innerHTML(v){this._html=v; this.children=[];},
    get textContent(){return this._text;}, set textContent(v){this._text=v;},
    get lastChild(){return this.children[this.children.length-1];},
    querySelector(){return null;},
    querySelectorAll(sel){
      const want = String(sel).replace(/[\[\]]/g, "");
      const out = [], stack = [this];
      while (stack.length) {
        const n = stack.shift();
        (n.children || []).forEach(c => {
          stack.push(c);
          if (c.attrs && c.attrs[want] != null) out.push(c);
        });
      }
      return out;
    },
    get files(){return [];}, value:"",
  };
  return n;
}
const REG = {};
// body carries data-token / data-admin — the page reads the token from there
// rather than interpolating it into script text, so the stub must provide it.
const BODY = mkEl("body");
BODY.dataset.token = "tok-from-attribute";
BODY.dataset.admin = "1";
global.document = {
  createElement: mkEl,
  // The agency page draws SVG; without this the chart throws and every
  // assertion after it reads a stale value.
  createElementNS: (ns, tag) => mkEl(tag),
  createDocumentFragment: () => mkEl("fragment"),
  body: BODY,
  querySelector(sel){ return REG[sel] || (REG[sel] = mkEl("div")); },
  querySelectorAll(){ return []; },
  addEventListener(){},
};
global.window = { addEventListener(){}, location:{search:""} };
global.FormData = function(){ this.append=function(){}; };
global.fetch = async () => ({ ok:true, status:200, json: async () => SAMPLE_DATA });
global.SAMPLE_DATA = __SAMPLE__;

__SCRIPT__

// Drive both tabs with real data, plus every chrome panel that draws from it.
DATA = SAMPLE_DATA;
RANGE = {start:DATA.range.start, end:DATA.range.end};
const problems = [];
for (const v of ["inc","att","mgmt"]) {
  try { VIEW = v; render(); } catch (e) { problems.push(v + ": " + e.message); }
}
for (const fn of ["drawFresh","drawRanger","drawCoverage","drawAlerts","drawUpload"]) {
  try { eval(fn)(); } catch (e) { problems.push(fn + ": " + e.message); }
}

// A panel that silently draws nothing would pass a "did not throw" test, so
// assert the Manage tab actually produced content and escaped what it drew.
VIEW = "mgmt"; render();
const mgmt = document.querySelector("#p-mgmt");
if (!mgmt.children.length) problems.push("mgmt: rendered nothing");
function textOf(n){
  if (n == null) return "";
  if (typeof n === "string") return n;
  return (n._text || "") + (n.children || []).map(textOf).join("");
}
const drawn = textOf(mgmt);
if (!/ScaleX/.test(drawn)) problems.push("mgmt: agency name missing");
if (!/21,?235/.test(drawn)) problems.push("mgmt: monthly revenue missing");
// The hostile strings must appear as TEXT, never as live markup.
if (mgmt._html) problems.push("mgmt: wrote innerHTML");
if (!/<svg onload=alert\(2\)>/.test(drawn))
  problems.push("mgmt: agency name was not rendered as text");

if (problems.length) { console.error("RENDER ERRORS:\n" + problems.join("\n")); process.exit(1); }
console.log("OK");
"""


def _script() -> str:
    html = ui.page(token="TESTTOKEN", admin=True)
    return re.search(r"<script>(.*)</script>", html, re.S).group(1)


def test_both_tabs_render_without_throwing(tmp_path):
    js = (HARNESS
          .replace("__SAMPLE__", json.dumps(SAMPLE))
          .replace("__SCRIPT__", _script()))
    f = tmp_path / "render.js"
    f.write_text(js)
    r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"render threw:\n{r.stderr or r.stdout}"
    assert "OK" in r.stdout


def test_placeholders_are_substituted():
    html = ui.page(token="TESTTOKEN", admin=True)
    assert "__TOKEN__" not in html and "__ADMIN__" not in html
    assert "TESTTOKEN" in html


def test_tab_content_is_not_buried_under_the_upload_panel(tmp_path):
    """
    The tabs worked, but the upload panel and a 25-row upload log sat between
    the tab bar and the tab content, so switching tabs changed nothing you
    could see. Admin tooling belongs on Manage.
    """
    js = (HARNESS
          .replace("__SAMPLE__", json.dumps(SAMPLE))
          .replace("__SCRIPT__", _script())
          .replace('console.log("OK");', r'''
const checks = [];
for (const v of ["inc", "att", "mgmt"]) {
  VIEW = v; render();
  const up = document.querySelector("#uphost");
  const want = (v === "mgmt");
  if (up.hidden !== !want)
    checks.push(v + ": uphost hidden=" + up.hidden + " expected " + !want);
}
if (checks.length) { console.error("TAB LAYOUT:\n" + checks.join("\n")); process.exit(1); }
console.log("OK");'''))
    f = tmp_path / "tabs.js"
    f.write_text(js)
    r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr or r.stdout


def test_one_stylesheet_serves_every_page():
    """
    The three pages each carried their own copy of the tokens and had begun to
    drift. They now share one, so a change lands everywhere at once.
    """
    import ui as _ui
    pages = {"internal": _ui.page("t", True, role="internal"),
             "agency": _ui.page("t", False, role="agency"),
             "upload": _ui.upload_page("t")}
    for name, html in pages.items():
        assert "__CSS__" not in html, f"{name} shipped the placeholder"
        assert "--accent:#0B5D55" in html, f"{name} missing the shared tokens"
        assert html.count("<style>") == 1, f"{name} has more than one style block"
    # Page-specific rules must survive alongside the shared sheet.
    assert ".kpi{" in pages["agency"]
    assert ".card{" in pages["upload"]
    assert "#kinds" in pages["upload"]


def test_no_class_used_in_markup_is_left_unstyled():
    """
    A redesign that silently drops a selector leaves an element unstyled and
    nothing fails. Compare what the pages reference against what CSS defines.
    """
    import re
    import ui as _ui
    styled = set(re.findall(r"\.([A-Za-z][\w-]*)", _ui.CSS))
    for role, html in (("internal", _ui.page("t", True, role="internal")),
                       ("agency", _ui.page("t", False, role="agency"))):
        body = html.split("</style>", 1)[1]
        used = set()
        for blob in re.findall(r'class[=:]\s*"?\'?([A-Za-z][\w\s\-]*)', body):
            used.update(blob.split())
        # Artefacts of scraping source rather than a rendered DOM: a class built
        # by concatenation ("alert alert--" + kind) leaves a dangling stem, and
        # the attribute-name capture picks up neighbouring keys.
        used = {c for c in used
                if not c.endswith("--") and c not in {"cls", "id", "role", "type"}}
        page_css = set(re.findall(r"\.([A-Za-z][\w-]*)",
                                  html.split("</style>")[0]))
        missing = sorted(c for c in used if c not in styled and c not in page_css)
        assert not missing, f"{role}: classes with no CSS: {missing}"


def test_receipt_result_row_is_the_strongest_line():
    """
    A redesign greyed out the Incremental row because .res was read as a
    muted 'residual' rather than the RESULT. It is the one figure the panel
    exists to show, so it must be bolder than the lines above it.
    """
    import re
    import ui as _ui
    rule = re.search(r"\.recpt tr\.res td\{([^}]*)\}", _ui.CSS)
    assert rule, ".recpt tr.res has no rule"
    body = rule.group(1)
    assert "font-weight:700" in body
    assert "var(--ink-3)" not in body and "var(--ink-4)" not in body
    # And the footnote row under it stays quiet.
    sub = re.search(r"\.recpt tr\.sub td\{([^}]*)\}", _ui.CSS)
    assert sub and "var(--ink-3)" in sub.group(1)


def test_revenue_calendar_lays_days_out_on_the_right_weekday(tmp_path):
    """
    A calendar that starts the month on the wrong column is worse than a list:
    it looks authoritative and is silently wrong. 1 Nov 2026 is a Sunday, so a
    Monday-first grid needs six blanks before it.
    """
    sample = dict(SAMPLE)
    sample["range"] = {"start": "2026-11-01", "end": "2026-11-30", "days": 30,
                       "bounds": {"min": "2026-11-01", "max": "2026-11-30"},
                       "attribution_days_with_data": 2}
    sample["sales_days"] = [{"date": "2026-11-01", "sales": 100.0},
                            {"date": "2026-11-05", "sales": 0.0},
                            {"date": "2026-11-30", "sales": 900.0}]
    js = (HARNESS
          .replace("__SAMPLE__", json.dumps(sample))
          .replace("__SCRIPT__", _script())
          .replace('console.log("OK");', r'''
const host = calendar("2026-11-01", "2026-11-30",
                      new Map(SAMPLE_DATA.sales_days.map(x => [x.date, x.sales])));
function walk(n, out){ (n.children||[]).forEach(c => { out.push(c); walk(c, out); }); return out; }
const all = walk(host, []);
const grid = all.find(n => (n.attrs.class||"") === "cal__g");
if (!grid) { console.error("no calendar grid"); process.exit(1); }
const kids = grid.children;
const weekdays = kids.filter(k => (k.attrs.class||"") === "cal__w");
const pads = kids.filter(k => (k.attrs.class||"") === "cal__pad");
const days = kids.filter(k => (k.attrs.class||"").startsWith("cal__d"));
const bad = [];
if (weekdays.length !== 7) bad.push("weekday headers: " + weekdays.length);
if (pads.length !== 6) bad.push("1 Nov 2026 is a Sunday, expected 6 lead pads, got " + pads.length);
if (days.length !== 30) bad.push("day cells: " + days.length);
const void_ = days.filter(d => (d.attrs.class||"").includes("is-void"));
if (void_.length !== 27) bad.push("uploaded 3 of 30, expected 27 void, got " + void_.length);
const zero = days.filter(d => (d.attrs.class||"").includes("is-zero"));
if (zero.length !== 1) bad.push("one measured zero expected, got " + zero.length);
if (bad.length) { console.error("CALENDAR:\n" + bad.join("\n")); process.exit(1); }
console.log("OK");'''))
    f = tmp_path / "cal.js"
    f.write_text(js)
    r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr or r.stdout


def test_calendar_wash_never_swallows_the_text():
    """
    The shade ramp ran to 0.65 opacity, which hid the date number on exactly
    the days worth reading. Cap it where the text stays legible.
    """
    import re
    import ui as _ui
    ramp = re.search(r"f\.style\.opacity = \(([\d.]+) \+ ([\d.]+) \*", _ui.CSS
                     if "f.style.opacity" in _ui.CSS else
                     _ui.page("t", True, role="internal"))
    assert ramp, "opacity ramp not found"
    base, span = float(ramp.group(1)), float(ramp.group(2))
    assert base + span <= 0.40, f"max wash {base + span} is too dark for text on top"
    assert "var(--ink-3)" not in re.search(r"\.cal__n\{([^}]*)\}", _ui.CSS).group(1)


AGENCY_SAMPLE = {
    "ok": True, "role": "agency", "is_admin": False,
    "agency": {"slug": "scalex", "name": "<svg onload=alert(1)>ScaleX"},
    "months": ["2026-12", "2026-11"],
    "any_data": True,
    "periods": [
        {"month": "2026-12", "credited_incremental": None,
         "published_at": "2026-12-10T08:00:00+00:00", "days_with_data": 2,
         "rows": [{"adgroup": "scaleX1", "asin": "B0X", "publisher": "Facebook",
                   "clicks": 30, "dpv": 12, "atc": 5, "purchases": 2,
                   "sales": 110.0, "brb": 0.0}],
         "days": {"2026-12-01": [{"adgroup": "scaleX1", "clicks": 10, "dpv": 4,
                                  "atc": 2, "purchases": 1, "sales": 50.0,
                                  "brb": 0.0}],
                  "2026-12-02": [{"adgroup": "scaleX1", "clicks": 20, "dpv": 8,
                                  "atc": 3, "purchases": 1, "sales": 60.0,
                                  "brb": 0.0}]}},
        {"month": "2026-11", "credited_incremental": None,
         "published_at": "2026-12-01T08:00:00+00:00", "days_with_data": 1,
         "rows": [{"adgroup": "scaleX2", "asin": "B0Y", "publisher": "TikTok",
                   "clicks": 5, "dpv": 2, "atc": 1, "purchases": 0,
                   "sales": 0.0, "brb": 0.0}],
         "days": {"2026-11-30": [{"adgroup": "scaleX2", "clicks": 5, "dpv": 2,
                                  "atc": 1, "purchases": 0, "sales": 0.0,
                                  "brb": 0.0}]}},
    ],
}

AGENCY_HARNESS = HARNESS.replace(
    '''// Drive both tabs with real data, plus every chrome panel that draws from it.''',
    '''// The agency page drives itself from load(); just let it settle.
global.__AGENCY__ = true;
const problems = [];
if (false) {''').split("if (false) {")[0] + r'''
// Give the stub what the agency page needs beyond the admin one.
mkEl("x");  // keep mkEl referenced
'''


def _agency_script() -> str:
    html = ui.page(token="TESTTOKEN", admin=False, role="agency")
    return re.search(r"<script>(.*)</script>", html, re.S).group(1)


def test_agency_page_ranges_and_charts_without_throwing(tmp_path):
    """
    The client-facing page now does real work in the browser: it flattens every
    published month into one day map, filters by date range, and draws SVG. If
    any of that throws, the agency sees a blank page and tells the brand.
    """
    js = (HARNESS
          .replace("__SAMPLE__", json.dumps(AGENCY_SAMPLE))
          .replace("__SCRIPT__", _agency_script())
          .replace('''DATA = SAMPLE_DATA;
RANGE = {start:DATA.range.start, end:DATA.range.end};''', "DATA = SAMPLE_DATA;")
          .replace('''const problems = [];
for (const v of ["inc","att","mgmt"]) {
  try { VIEW = v; render(); } catch (e) { problems.push(v + ": " + e.message); }
}
for (const fn of ["drawFresh","drawRanger","drawCoverage","drawAlerts","drawUpload"]) {
  try { eval(fn)(); } catch (e) { problems.push(fn + ": " + e.message); }
}''', r'''
const problems = [];
const days = Object.keys(allDays()).sort();
if (days.length !== 3) problems.push("allDays flattened " + days.length + " of 3");
FROM = days[0]; TO = days[days.length-1];
try { render(); } catch (e) { problems.push("full range: " + e.message); }
let agg;
try { agg = aggregate(); } catch (e) { problems.push("aggregate: " + e.message); }
if (agg) {
  if (agg.tot.clicks !== 35) problems.push("full-range clicks " + agg.tot.clicks + " != 35");
  if (agg.rows.length !== 2) problems.push("links " + agg.rows.length + " != 2");
}
// Narrow the range and the figures must actually move.
FROM = "2026-12-01"; TO = "2026-12-02";
try { render(); agg = aggregate(); } catch (e) { problems.push("narrow: " + e.message); }
if (agg && agg.tot.clicks !== 30) problems.push("narrowed clicks " + agg.tot.clicks + " != 30");
if (agg && agg.rows.length !== 1) problems.push("narrowed links " + agg.rows.length + " != 1");
// The per-link chart must build.
try { chart(agg.series); } catch (e) { problems.push("chart: " + e.message); }
''')
          .replace('''// A panel that silently draws nothing would pass a "did not throw" test, so
// assert the Manage tab actually produced content and escaped what it drew.
VIEW = "mgmt"; render();
const mgmt = document.querySelector("#p-mgmt");
if (!mgmt.children.length) problems.push("mgmt: rendered nothing");''', "")
          .replace('''function textOf(n){''', '''const mgmt = {children: [], _html: ""};
function textOf(n){''')
          .replace('''const drawn = textOf(mgmt);
if (!/ScaleX/.test(drawn)) problems.push("mgmt: agency name missing");
if (!/21,?235/.test(drawn)) problems.push("mgmt: monthly revenue missing");
// The hostile strings must appear as TEXT, never as live markup.
if (mgmt._html) problems.push("mgmt: wrote innerHTML");
if (!/<svg onload=alert\\(2\\)>/.test(drawn))
  problems.push("mgmt: agency name was not rendered as text");''',
'''const root = document.querySelector("#root");
if (!root.children.length) problems.push("agency page rendered nothing");
const drawn = textOf(root);
// The brand goes in the header, not #root — assert on what the body drew.
if (!/scaleX1/.test(drawn)) problems.push("link table missing from the page");
if (!/Pulling incremental GMV/.test(drawn))
  problems.push("pending-credit wording missing");
if (root._html) problems.push("wrote innerHTML");'''))
    f = tmp_path / "agency.js"
    f.write_text(js)
    r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr or r.stdout
