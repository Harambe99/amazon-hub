"""
Amazon Hub — upload-driven reporting for Amazon Seller Central.

ONE CODEBASE, TWO SERVICES. HUB_ROLE picks which:

  internal   the full hub. Manual monthly revenue, attribution uploads tagged
             per agency, hand-set incremental credit per agency per month, and
             a publish action that pushes one agency's slice outward.

  agency     a read-only box that holds NOTHING but the slices published to it.
             No revenue, no baseline, no other agency's links — those are not
             withheld by a permission check, they were never written to its
             disk. An agency poking at its own box has nothing to find.

That separation is the point. A role flag inside one service would put every
agency's numbers one bug away from each other.

Access:
  internal   ADMIN_TOKEN  /admin?admin=...      AGENCY_TOKEN  /hub?token=...
  agency     per-agency token                   /hub?token=...
  publish    PUBLISH_SECRET, internal -> agency, POST /api/receive

These numbers settle an agency invoice, so the service refuses rather than
guesses: an unreadable amount, an unreadable date, or an unset baseline all
produce an explicit error or an explicit null, never a plausible number.
"""
from __future__ import annotations

import hmac
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

import parse
import store
import ui

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
AGENCY_TOKEN = os.getenv("AGENCY_TOKEN", "")
# A token for whatever drives the browser on your behalf. It can POST exports
# and nothing else — no settings, no publish, no wipe. A bot that gets confused,
# or a link that leaks, cannot change a number or show a client the wrong one.
UPLOAD_TOKEN = os.getenv("UPLOAD_TOKEN", "")
# The wipe needs this ON TOP of the admin token, and there is no button for it
# anywhere in the UI. Holding the admin link — which is pasted into browsers,
# chats and bookmarks — must not be enough to empty the store. Unset means the
# wipe is disabled outright rather than open.
RESET_SECRET = os.getenv("RESET_SECRET", "")
PUBLISH_SECRET = os.getenv("PUBLISH_SECRET", "")
AGENCY_BASE_URL = os.getenv("AGENCY_BASE_URL", "").rstrip("/")
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
MAX_RANGE_DAYS = 1100
MIN_DATE, MAX_DATE = date(2015, 1, 1), date(2100, 1, 1)

ROLE = store.ROLE
IS_AGENCY = store.IS_AGENCY

app = FastAPI(title="Amazon Hub" + (" — Agency" if IS_AGENCY else ""))
log = logging.getLogger("hub")

_SECRET_QS = re.compile(r"((?:admin|token)=)[^&\s]+")


@app.middleware("http")
async def scrub_and_guard(request: Request, call_next):
    """
    Keep secrets out of the access log, and reject an oversized body before
    anything buffers it. Starlette spools a multipart body to a temp file
    BEFORE the handler's dependencies run, so a size check inside the handler
    is already too late.
    """
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > MAX_UPLOAD_BYTES:
        return JSONResponse(
            {"detail": f"Upload too large. The limit is "
                       f"{MAX_UPLOAD_BYTES // (1024*1024)} MB."}, status_code=413)
    try:
        return await call_next(request)
    except store.StoreUnreadable as e:
        log.error("store unreadable: %s", e)
        return JSONResponse({"detail": str(e)}, status_code=503)


class _Scrub(logging.Filter):
    def filter(self, rec: logging.LogRecord) -> bool:
        if rec.args and isinstance(rec.args, tuple):
            rec.args = tuple(
                _SECRET_QS.sub(r"\1***", a) if isinstance(a, str) else a
                for a in rec.args)
        rec.msg = _SECRET_QS.sub(r"\1***", str(rec.msg))
        return True


logging.getLogger("uvicorn.access").addFilter(_Scrub())


# ---------------------------------------------------------------- auth

def _eq(a: str, b: str) -> bool:
    """compare_digest raises TypeError on non-ASCII; encode first."""
    try:
        return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
    except (AttributeError, UnicodeError):
        return False


def _require(token: Optional[str], expected: str, what: str) -> None:
    if not expected or not token or not _eq(token, expected):
        raise HTTPException(401, f"{what} token required")


def internal_only() -> None:
    """
    Every mutating route is barred on an agency box, whatever token is shown.
    The route simply does not exist there, so a leaked admin token from the
    internal service is useless against it.
    """
    if IS_AGENCY:
        raise HTTPException(404, "Not found")


def require_admin(t: Optional[str]) -> None:
    internal_only()
    _require(t, ADMIN_TOKEN, "admin")


def is_admin(t: Optional[str]) -> bool:
    if IS_AGENCY:
        return False
    return bool(ADMIN_TOKEN and t and _eq(t, ADMIN_TOKEN))


def require_uploader(t: Optional[str]) -> None:
    """Admin may upload. So may the upload-only token. Nothing else may."""
    internal_only()
    if is_admin(t):
        return
    if UPLOAD_TOKEN and t and _eq(t, UPLOAD_TOKEN):
        return
    raise HTTPException(401, "upload token required")


def is_uploader_only(t: Optional[str]) -> bool:
    return bool(UPLOAD_TOKEN and t and _eq(t, UPLOAD_TOKEN) and not is_admin(t))


def require_publisher(secret: Optional[str]) -> None:
    if not PUBLISH_SECRET:
        raise HTTPException(503, "This box accepts no publishes: PUBLISH_SECRET "
                                 "is not configured.")
    _require(secret, PUBLISH_SECRET, "publish")


def require_view(t: Optional[str]) -> None:
    if is_admin(t):
        return
    if IS_AGENCY:
        resolve_agency(t)
        return
    _require(t, AGENCY_TOKEN, "agency")


def resolve_agency(t: Optional[str]) -> Dict[str, Any]:
    """On an agency box the token names which agency is asking. One box may
    hold several agencies only if you deploy it that way; by default it holds
    one. Either way the token decides, and nothing wider is reachable."""
    if not t:
        raise HTTPException(401, "agency token required")
    d = store.load()
    own = d.get("agency") or {}
    tok = (d.get("settings") or {}).get("agency_token") or AGENCY_TOKEN
    if tok and _eq(t, tok):
        return {"slug": own.get("slug", ""), "name": own.get("name", "")}
    raise HTTPException(401, "agency token required")


# ---------------------------------------------------------------- helpers

def _iso(s: str, field: str = "date") -> str:
    s = (s or "").strip()
    try:
        d = date.fromisoformat(s)
    except ValueError:
        raise HTTPException(400, f"{field} must be YYYY-MM-DD, got {s!r}")
    if not (MIN_DATE <= d < MAX_DATE):
        raise HTTPException(400, f"{field} {s} is outside {MIN_DATE}..{MAX_DATE}. "
                                 f"Check for a mistyped year.")
    return d.isoformat()


def _num(v: str, field: str) -> float:
    """Reuse the money parser so a thousands separator cannot read as a decimal."""
    try:
        return parse.money(v, field=field)
    except parse.ParseError as e:
        raise HTTPException(400, str(e))


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


# ---------------------------------------------------------------- upload

@app.post("/api/upload")
async def upload(admin: str = Form(...), file: UploadFile = File(...),
                 day: str = Form(""), start: str = Form(""), end: str = Form(""),
                 label: str = Form(""), agency: str = Form("")):
    require_uploader(admin)
    agency = (agency or "").strip()
    if agency:
        known = store.load()["agencies"]
        if agency not in known:
            raise HTTPException(400, f"Unknown agency {agency!r}. Add it first "
                                     f"on the Agencies panel.")
    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"Upload too large. The limit is "
                                 f"{MAX_UPLOAD_BYTES // (1024*1024)} MB.")
    if not raw_bytes.strip():
        raise HTTPException(400, "That file is empty.")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw_bytes.decode("cp1252")
        except UnicodeDecodeError:
            raise HTTPException(400, "That file is not text. Export as CSV.")
    if "\x00" in text[:4096]:
        raise HTTPException(400, "That looks like a binary file, not a CSV. "
                                 "If it is .xlsx, export as CSV first.")
    try:
        kind, rows = parse.sniff(text)
    except parse.ParseError as e:
        raise HTTPException(400, f"Could not read the file: {e}")

    try:
        if kind == "TAGS":
            parsed = parse.parse_tags(rows)
            if not parsed:
                raise HTTPException(400, "Recognised as a Tags export but it has no rows.")
            n = store.upsert_tags(parsed)
            store.log_upload(kind, file.filename, n, "tag mapping updated")
            return {"ok": True, "kind": kind, "rows": n,
                    "detail": f"{n} ad-group tags updated."}

        if kind == "ADGROUPS":
            parsed = parse.parse_adgroups(rows)
            if not parsed:
                raise HTTPException(400, "Recognised as an ad-group export but it "
                                         "has no rows.")
            if not agency:
                raise HTTPException(400, "Pick which agency this export belongs to. "
                                         "Rows are stamped at upload so one agency "
                                         "can never be shown another's links.")
            store.tag_rows(parsed, agency)
            if day:
                d = _iso(day, "day")
                if d > _today():
                    raise HTTPException(400, f"{d} is in the future.")
                n, existed = store.put_daily(d, parsed, agency=agency)
                store.log_upload(kind, file.filename, n, f"day {d}")
                store.audit("upload-daily", f"{file.filename} -> {d}",
                            after={"rows": n, "replaced": existed})
                pushed = try_autopublish(agency)
                return {"ok": True, "kind": kind, "rows": n, "scope": "daily",
                        "day": d, "replaced": existed, "autopublish": pushed,
                        "detail": (f"{n} ad groups stored for {d} under "
                                   f"{agency}."
                                   + (f" This replaced {agency}'s earlier rows "
                                      f"for that day; other agencies were left "
                                      f"alone." if existed else "")
                                   + (f" {pushed}." if pushed else ""))}
            if start and end:
                a, b = _iso(start, "start"), _iso(end, "end")
                if b < a:
                    raise HTTPException(400, "End date is before start date.")
                key = f"{a}_{b}"
                n = store.put_snapshot(key, a, b, parsed, label)
                store.log_upload(kind, file.filename, n, f"snapshot {a} to {b}")
                return {"ok": True, "kind": kind, "rows": n, "scope": "snapshot",
                        "detail": f"{n} ad groups stored as a snapshot, {a} to {b}. "
                                  f"Snapshots are kept for reconciliation and are "
                                  f"never added to the daily totals."}
            raise HTTPException(400, "An ad-group export needs a window: a single "
                                     "day, or a start and end date for a snapshot.")

        if kind == "SALES":
            parsed = parse.parse_sales(rows)
            if not parsed:
                raise HTTPException(400, "No dated rows found in that sales export.")
            lo, hi = parse.sales_date_span(parsed)
            n, over = store.put_sales(parsed)
            store.log_upload(kind, file.filename, n, f"{lo} to {hi}")
            store.audit("upload-sales", f"{file.filename} {lo}..{hi}",
                        after={"days": n, "overwritten": over})
            return {"ok": True, "kind": kind, "rows": n,
                    "detail": (f"{n} day(s) of revenue stored, {lo} to {hi}."
                               + (f" {over} day(s) already held were replaced."
                                  if over else ""))}
    except parse.ParseError as e:
        raise HTTPException(400, str(e))

    raise HTTPException(400,
        f"Could not recognise {file.filename!r}. Expected an Attribution Tags "
        f"export, an Attribution ad-group export, or a sales export with a date "
        f"column and an amount column.")


# ------------------------------------------------- monthly revenue (manual)

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _month(s: str) -> str:
    s = (s or "").strip()
    if not _MONTH.match(s):
        raise HTTPException(400, f"month must be YYYY-MM, got {s!r}")
    if not (2015 <= int(s[:4]) <= 2100):
        raise HTTPException(400, f"{s} is outside 2015..2100. Check the year.")
    return s


@app.post("/api/month")
async def month_revenue(admin: str = Form(...), month: str = Form(...),
                        revenue: str = Form(""), note: str = Form(""),
                        clear: str = Form("")):
    """Type a month's revenue by hand. Overrides any daily rows for that month."""
    require_admin(admin)
    m = _month(month)
    if clear.strip() in ("1", "true", "yes"):
        store.set_month_revenue(m, None)
        return {"ok": True, "month": m, "cleared": True,
                "detail": f"{m} cleared. It will fall back to daily revenue rows."}
    if not str(revenue).strip():
        raise HTTPException(400, "Enter a revenue figure, or tick clear.")
    v = _num(revenue, "revenue")
    if v < 0:
        raise HTTPException(400, "Revenue cannot be negative.")
    store.set_month_revenue(m, v, note.strip()[:200])
    return {"ok": True, "month": m, "revenue": v,
            "detail": f"{m} set to {v:,.2f}. This overrides daily rows for {m}."}


# ---------------------------------------------------------------- agencies

@app.post("/api/agency")
async def agency_put(admin: str = Form(...), name: str = Form(...),
                     token: str = Form(""), slug: str = Form(""),
                     active: str = Form("1"), delete: str = Form("")):
    require_admin(admin)
    if delete.strip() in ("1", "true", "yes"):
        sl = (slug or "").strip()
        if not sl:
            raise HTTPException(400, "Which agency? Pass its slug.")
        if not store.delete_agency(sl):
            raise HTTPException(404, f"No agency {sl!r}.")
        return {"ok": True, "deleted": sl,
                "detail": f"{sl} removed. Its uploaded rows stay, still stamped "
                          f"with the old slug — reassign them if you need to."}
    nm = (name or "").strip()
    if not nm:
        raise HTTPException(400, "An agency needs a name.")
    tok = (token or "").strip()
    if tok and len(tok) < 20:
        raise HTTPException(400, "An agency token must be at least 20 characters. "
                                 "Leave it blank to have one generated.")
    if not tok:
        import secrets
        tok = secrets.token_urlsafe(32)
    sl = store.put_agency(nm, tok, (slug or "").strip(),
                          active.strip() not in ("0", "false", "no"))
    return {"ok": True, "slug": sl, "name": nm, "token": tok,
            "detail": f"{nm} saved. Give them this token — it is shown once here "
                      f"but is stored, so you can read it back on this panel."}


@app.post("/api/reassign")
async def reassign(admin: str = Form(...), key: str = Form(...),
                   agency: str = Form(...)):
    require_admin(admin)
    sl = agency.strip()
    if sl and sl not in store.load()["agencies"]:
        raise HTTPException(400, f"Unknown agency {sl!r}.")
    n = store.reassign_adgroup(key.strip(), sl)
    return {"ok": True, "moved": n,
            "detail": f"{key} reassigned to {sl or 'unassigned'} across {n} row(s)."}


@app.post("/api/credit")
async def credit(admin: str = Form(...), month: str = Form(...),
                 agency: str = Form(...), amount: str = Form(""),
                 clear: str = Form("")):
    """
    Override the computed share for one month. Normally you do not need this —
    the credit is worked out from the same figures on the dashboard. Clearing
    the override hands the month back to that calculation.
    """
    require_admin(admin)
    m = _month(month)
    sl = agency.strip()
    d = store.load()
    if sl not in d["agencies"]:
        raise HTTPException(400, f"Unknown agency {sl!r}.")
    if clear.strip() in ("1", "true", "yes"):
        store.set_credit(m, sl, None)
        auto = auto_credit(store.load(), m, sl)["amount"]
        return {"ok": True, "detail": f"Override removed. {sl} is back on the "
                                      f"computed figure for {m} "
                                      f"({'not yet known' if auto is None else f'{auto:,.2f}'})."}
    if not str(amount).strip():
        raise HTTPException(400, "Enter an amount, or tick clear.")
    v = _num(amount, "amount")
    store.set_credit(m, sl, v)
    auto = auto_credit(store.load(), m, sl)["amount"]
    note = ""
    if auto is not None and abs(auto - v) > 0.005:
        note = f" The computed figure was {auto:,.2f}; you have overridden it."
    return {"ok": True, "month": m, "agency": sl, "amount": v,
            "detail": f"{sl} set to {v:,.2f} for {m}.{note}"}


@app.post("/api/release")
async def release(admin: str = Form(...), agency: str = Form(...),
                  days: str = Form(""), month: str = Form(""),
                  on: str = Form("1")):
    """
    Choose which revenue days may reach this agency.

    Pass days as a comma-separated list, or a month to take all of its days at
    once. Nothing revenue-derived reaches an agency until a day is released.
    """
    require_admin(admin)
    sl = agency.strip()
    d = store.load()
    if sl not in d["agencies"]:
        raise HTTPException(400, f"Unknown agency {sl!r}.")
    want = on.strip() not in ("0", "false", "no")
    picked: List[str] = []
    if month.strip():
        m = _month(month)
        picked = [f"{m}-{i:02d}" for i in range(1, store.days_in_month(m) + 1)]
    for x in days.split(","):
        x = x.strip()
        if x:
            picked.append(_iso(x, "day"))
    if not picked:
        raise HTTPException(400, "Pass days=YYYY-MM-DD,... or month=YYYY-MM.")
    total = store.set_released_days(sl, picked, want)
    return {"ok": True, "released_total": total, "changed": len(picked),
            "detail": (f"{len(picked)} day(s) {'released to' if want else 'withheld from'} "
                       f"{sl}. {total} day(s) released in total. "
                       f"Publish to push the change.")}


@app.post("/api/autopublish")
async def autopublish(admin: str = Form(...), agency: str = Form(...),
                      on: str = Form("1")):
    """Push attribution to this agency the moment an upload lands."""
    require_admin(admin)
    sl = agency.strip()
    if sl not in store.load()["agencies"]:
        raise HTTPException(400, f"Unknown agency {sl!r}.")
    want = on.strip() not in ("0", "false", "no")
    store.set_autopublish(sl, want)
    return {"ok": True, "autopublish": want,
            "detail": (f"Attribution will now reach {sl} automatically on "
                       f"upload." if want else
                       f"{sl} will only update when you press Publish.")}


# ---------------------------------------------------------------- publish

def _months_with_rows(d: Dict[str, Any], slug: str) -> List[str]:
    out = set()
    for day, rows in d["daily"].items():
        if any((r.get("agency") or "") == slug for r in rows):
            out.add(day[:7])
    return sorted(out)


def auto_credit(d: Dict[str, Any], month: str, slug: str) -> Dict[str, Any]:
    """
    This agency's share of incremental, measured over ONLY the revenue days
    released to them, and apportioned by their share of attributed sales on
    those same days.

    Scoping both sides to the same days is the point. When a second agency
    starts mid-month, each is measured against the stretch their own work
    could plausibly have moved — not against the whole month twice.
    """
    days = [x for x in store.released_days(d, slug) if x.startswith(month)]
    if not days:
        return {"amount": None, "share": None, "attributed": 0.0,
                "attributed_all": 0.0, "incremental": 0.0,
                "baseline_set": False, "released_days": 0, "revenue": 0.0}
    days.sort()
    revenue = store.revenue_for_days(d, days)
    baseline_monthly = float(d["settings"].get("baseline_monthly") or 0)
    # Pro-rate the baseline to the same days, or a short window looks like a
    # loss and a long one like a win.
    baseline = baseline_monthly * len(days) / store.days_in_month(month)
    incremental = round(revenue - baseline, 2)

    mine = everyone = 0.0
    for day in days:
        for r in d["daily"].get(day, []):
            v = float(r.get("sales", 0.0) or 0.0)
            everyone += v
            if (r.get("agency") or "") == slug:
                mine += v
    mine, everyone = round(mine, 2), round(everyone, 2)
    share = (mine / everyone) if everyone > 0 else None
    amount = None
    if baseline_monthly > 0 and incremental > 0 and share is not None:
        amount = round(incremental * share, 2)
    return {"amount": amount, "share": share, "attributed": mine,
            "attributed_all": everyone, "incremental": incremental,
            "baseline_set": baseline_monthly > 0,
            "released_days": len(days), "revenue": revenue}


def effective_credit(d: Dict[str, Any], month: str, slug: str) -> Optional[float]:
    """Manual override if you set one, otherwise the computed share."""
    manual = d["credits"].get(month, {}).get(slug)
    if manual is not None:
        return float(manual)
    return auto_credit(d, month, slug)["amount"]



def _slice_for(d: Dict[str, Any], slug: str, month: str) -> Dict[str, Any]:
    """
    One agency's month: totals, per-link rows, and the per-DAY series behind
    them. The daily detail is what lets their own page carry a date range and
    a per-link graph instead of a single frozen monthly figure. It is their
    own traffic — the same numbers, just not yet added up.
    """
    a = f"{month}-01"
    b = f"{month}-{store.days_in_month(month):02d}"
    tags = {t["adgroup"]: t for t in d["tags"]}
    rows_raw, covered = store.adgroups_in_range(d, a, b, agency=slug)
    rows = []
    for r in rows_raw:
        t = tags.get(r["adgroup"], {})
        rows.append({**parse.funnel(r), "asin": t.get("asin", ""),
                     "tag_id": t.get("tag_id", "")})
    rows.sort(key=lambda r: (-r["sales"], -r["clicks"], r["adgroup"]))
    tot = parse.funnel({**{k: sum(r[k] for r in rows) for k in
                           ("clicks", "dpv", "atc", "purchases", "sales",
                            "brb")}, "adgroup": "TOTAL"})
    days: Dict[str, List[Dict[str, Any]]] = {}
    for day in store.iter_days(a, b):
        mine = [r for r in d["daily"].get(day, [])
                if (r.get("agency") or "") == slug]
        if not mine:
            continue
        days[day] = [{"adgroup": r.get("adgroup", ""),
                      "clicks": r.get("clicks", 0), "dpv": r.get("dpv", 0),
                      "atc": r.get("atc", 0),
                      "purchases": r.get("purchases", 0),
                      "sales": round(float(r.get("sales", 0.0)), 2),
                      "brb": round(float(r.get("brb", 0.0)), 2)}
                     for r in mine]
    return {"rows": rows, "totals": tot, "days": days,
            "days_with_data": len(covered)}


def _push(ag: Dict[str, Any], payload: Dict[str, Any]) -> tuple:
    ALLOWED = {"agency", "month", "credited_incremental", "rows", "totals",
               "days", "days_with_data", "published_at"}
    leaked = set(payload) - ALLOWED
    if leaked:
        raise HTTPException(500, f"Refusing to publish unexpected fields: {leaked}")
    import json as _json
    import urllib.error
    import urllib.request
    req = urllib.request.Request(
        f"{AGENCY_BASE_URL}/api/receive",
        data=_json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "X-Publish-Secret": PUBLISH_SECRET,
                 "X-Agency-Token": ag["token"]},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return 200 <= resp.status < 300, resp.read(4096).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return False, f"{e.code}: {e.read(500).decode('utf-8', 'replace')}"
    except Exception as e:                      # noqa: BLE001 - surface anything
        return False, str(e)



def try_autopublish(slug: str) -> Optional[str]:
    """
    Push attribution straight through after an upload, if this agency is set
    to auto-publish.

    Never raises. An upload that stored fine must not report failure because a
    downstream push did — the data is safe either way, and the next publish
    will carry it. The outcome is returned so the uploader is told.
    """
    if not (AGENCY_BASE_URL and PUBLISH_SECRET):
        return None
    try:
        d = store.load()
        if not store.autopublish_on(d, slug):
            return None
        ag = d["agencies"].get(slug)
        if not ag:
            return None
        tags = {t["adgroup"]: t for t in d["tags"]}
        sent, bad = [], []
        for m in _months_with_rows(d, slug):
            a = f"{m}-01"
            b = f"{m}-{store.days_in_month(m):02d}"
            sl_ = _slice_for(d, slug, m)
            rel = store.is_released(d, m, slug)
            ok, body = _push(ag, {
                "agency": {"slug": slug, "name": ag["name"]},
                "month": m,
                "credited_incremental": effective_credit(d, m, slug) if rel else None,
                **sl_,
                "published_at": datetime.now(timezone.utc).isoformat(
                    timespec="seconds"),
            })
            (sent if ok else bad).append(m if ok else f"{m}:{body[:80]}")
        store.record_publish(slug, sent, not bad, "auto; " + ("; ".join(bad) or "ok"))
        if bad:
            return f"auto-publish FAILED for {', '.join(bad)}"
        return f"auto-published to {ag['name']}: {', '.join(sent)}" if sent else None
    except Exception as e:                      # noqa: BLE001
        log.warning("autopublish failed for %s: %s", slug, e)
        return f"auto-publish failed: {e}"


@app.post("/api/publish")
async def publish(admin: str = Form(...), agency: str = Form(...),
                  month: str = Form("")):
    """
    One click, no inputs. Pushes every month this agency has data for, so the
    attribution they see matches the internal dashboard exactly.

    Incremental is a different matter. It is derived from your revenue and is
    meaningless until the month is complete, so it is withheld unless that
    month has been explicitly released. Attribution is their own traffic and
    goes out freely; revenue-derived figures wait for you.
    """
    require_admin(admin)
    sl = agency.strip()
    d = store.load()
    ag = d["agencies"].get(sl)
    if not ag:
        raise HTTPException(400, f"Unknown agency {sl!r}.")
    if not (AGENCY_BASE_URL and PUBLISH_SECRET):
        raise HTTPException(503, "AGENCY_BASE_URL and PUBLISH_SECRET must both "
                                 "be set.")
    months = [_month(month)] if month.strip() else _months_with_rows(d, sl)
    if not months:
        raise HTTPException(400, f"Nothing to publish: no attribution rows are "
                                 f"stamped {sl!r} yet.")

    tags = {t["adgroup"]: t for t in d["tags"]}
    done, held, failed = [], [], []
    for m in months:
        sl_ = _slice_for(d, sl, m)
        rows, tot = sl_["rows"], sl_["totals"]
        released = store.is_released(d, m, sl)
        credited = effective_credit(d, m, sl) if released else None
        if not released:
            held.append(m)
        elif credited is None:
            held.append(f"{m} (released, not yet calculable)")
        ok, body = _push(ag, {
            "agency": {"slug": sl, "name": ag["name"]},
            "month": m,
            "credited_incremental": credited,
            **sl_,
            "published_at": datetime.now(timezone.utc).isoformat(
                timespec="seconds"),
        })
        (done if ok else failed).append(m if ok else f"{m} ({body[:120]})")

    store.record_publish(sl, done, not failed,
                         "; ".join(failed) if failed else "ok")
    if failed and not done:
        raise HTTPException(502, "The agency box refused: " + "; ".join(failed))
    bits = [f"{ag['name']} is up to date for {', '.join(done)}"] if done else []
    if held:
        bits.append(f"incremental still withheld for {', '.join(held)} — "
                    f"release it when the month closes")
    if failed:
        bits.append("FAILED: " + "; ".join(failed))
    return {"ok": not failed, "agency": sl, "published": done, "held": held,
            "failed": failed, "detail": ". ".join(bits) + "."}


@app.post("/api/reset")
async def reset(admin: str = Form(...), confirm: str = Form(""),
                secret: str = Form(""), keep_agencies: str = Form("1"),
                keep_settings: str = Form("1")):
    """
    Clear uploaded data. Three locks, because this cannot be undone:

      1. the admin token
      2. RESET_SECRET, which is deliberately NOT the admin token and is never
         put in a browser URL — so holding the admin link is not enough
      3. the literal word WIPE

    There is no button for this anywhere in the UI, by design.

    Agencies and their tokens are kept by default: deleting an agency mints a
    new token, which silently breaks the link already handed to them.
    """
    require_admin(admin)
    if not RESET_SECRET:
        raise HTTPException(503, "The wipe is disabled on this service: "
                                 "RESET_SECRET is not configured.")
    if not _eq(secret or "", RESET_SECRET):
        raise HTTPException(401, "The wipe needs the reset secret as well as "
                                 "the admin token.")
    if confirm.strip() != "WIPE":
        raise HTTPException(400, "Refusing to wipe. Send confirm=WIPE to proceed. "
                                 "This cannot be undone and there is no backup.")
    keep_ag = keep_agencies.strip() not in ("0", "false", "no")
    keep_set = keep_settings.strip() not in ("0", "false", "no")
    before = store.summary()
    cleared = store.reset(keep_agencies=keep_ag, keep_settings=keep_set)
    store.audit("reset", f"keep_agencies={keep_ag} keep_settings={keep_set}",
                before=before, after=store.summary())
    return {"ok": True, "cleared": cleared, "kept_agencies": keep_ag,
            "kept_settings": keep_set,
            "detail": "Wiped: " + ", ".join(f"{v} {k}" for k, v in cleared.items()
                                            if v) or "Nothing to wipe."}


@app.post("/api/unpublish")
async def unpublish(admin: str = Form(...), agency: str = Form(...),
                    month: str = Form("")):
    """Pull a report back off the agency box. Blank month clears every month."""
    require_admin(admin)
    sl = agency.strip()
    d = store.load()
    ag = d["agencies"].get(sl)
    if not ag:
        raise HTTPException(400, f"Unknown agency {sl!r}.")
    if not (AGENCY_BASE_URL and PUBLISH_SECRET):
        raise HTTPException(503, "AGENCY_BASE_URL and PUBLISH_SECRET must both "
                                 "be set.")
    m = _month(month) if month.strip() else ""
    import json as _json
    import urllib.error
    import urllib.request
    req = urllib.request.Request(
        f"{AGENCY_BASE_URL}/api/revoke",
        data=_json.dumps({"slug": sl, "month": m}).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "X-Publish-Secret": PUBLISH_SECRET},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read(4096).decode("utf-8", "replace")
            ok = 200 <= resp.status < 300
    except urllib.error.HTTPError as e:
        ok, body = False, f"{e.code}: {e.read(500).decode('utf-8', 'replace')}"
    except Exception as e:                      # noqa: BLE001
        ok, body = False, str(e)
    if not ok:
        raise HTTPException(502, f"The agency box refused: {body[:300]}")
    store.record_publish(sl, [], True, f"revoked {m or 'all months'}")
    return {"ok": True, "agency": sl, "month": m or "all",
            "detail": f"{ag['name']} can no longer see {m or 'any month'}."}


@app.post("/api/revoke")
async def revoke(request: Request):
    """Agency box only. Drops published periods on the publisher's instruction."""
    if not IS_AGENCY:
        raise HTTPException(404, "Not found")
    require_publisher(request.headers.get("X-Publish-Secret"))
    try:
        body = await request.json()
    except Exception:                           # noqa: BLE001
        body = {}
    month = str((body or {}).get("month") or "").strip()
    n = store.drop_periods(month or None)
    store.audit("revoke", month or "all", after={"dropped": n})
    return {"ok": True, "dropped": n}


@app.post("/api/receive")
async def receive(request: Request):
    """Agency box only. Accepts one published slice from the internal hub."""
    if not IS_AGENCY:
        raise HTTPException(404, "Not found")
    require_publisher(request.headers.get("X-Publish-Secret"))
    try:
        payload = await request.json()
    except Exception:                           # noqa: BLE001
        raise HTTPException(400, "Body must be JSON.")
    if not isinstance(payload, dict):
        raise HTTPException(400, "Body must be a JSON object.")
    ag = payload.get("agency") or {}
    month = payload.get("month") or ""
    if not _MONTH.match(str(month)):
        raise HTTPException(400, "month must be YYYY-MM.")
    slug = str(ag.get("slug") or "").strip()
    if not slug:
        raise HTTPException(400, "agency.slug is required.")
    held = (store.load().get("agency") or {}).get("slug")
    if held and held != slug:
        raise HTTPException(409, f"This box belongs to {held!r}; refusing a "
                                 f"publish for {slug!r}.")
    tok = request.headers.get("X-Agency-Token") or ""
    if tok:
        store.set_setting("agency_token", tok)
    store.set_agency_identity(slug, str(ag.get("name") or slug))
    store.put_period(month, {
        "month": month,
        "credited_incremental": payload.get("credited_incremental"),
        "rows": payload.get("rows") or [],
        "totals": payload.get("totals") or {},
        "days": payload.get("days") or {},
        "days_with_data": payload.get("days_with_data") or 0,
        "published_at": payload.get("published_at") or "",
    })
    store.audit("receive", f"{slug} {month}", after={"rows": len(payload.get("rows") or [])})
    return {"ok": True, "stored": month}


# ---------------------------------------------------------------- settings

@app.post("/api/settings")
async def settings(admin: str = Form(...), baseline_monthly: str = Form(None),
                   commission_pct: str = Form(None)):
    require_admin(admin)
    changed = {}
    if baseline_monthly is not None and str(baseline_monthly).strip() != "":
        b = _num(baseline_monthly, "baseline")
        if b < 0:
            raise HTTPException(400, "Baseline cannot be negative.")
        before = store.set_setting("baseline_monthly", b)
        changed["baseline_monthly"] = {"before": before, "after": b}
    if commission_pct is not None and str(commission_pct).strip() != "":
        c = _num(commission_pct, "commission")
        if c > 1:
            c = c / 100          # 25 meaning 25%
        if not 0 <= c <= 1:
            raise HTTPException(400, "Commission must be between 0 and 100%.")
        before = store.set_setting("commission_pct", c)
        changed["commission_pct"] = {"before": before, "after": c}
    if not changed:
        raise HTTPException(400, "Nothing to save — both fields were blank.")
    store.audit("settings", ", ".join(changed), after=changed)
    return {"ok": True, "changed": changed, "settings": store.load()["settings"]}


@app.post("/api/delete")
async def delete(admin: str = Form(...), day: str = Form(""),
                 sales_day: str = Form(""), snapshot: str = Form("")):
    require_admin(admin)
    if day:
        d = _iso(day, "day")
        if store.delete_day(d):
            store.audit("delete-daily", d)
            return {"ok": True, "removed": f"attribution for {d}"}
        raise HTTPException(404, f"No attribution stored for {d}.")
    if sales_day:
        d = _iso(sales_day, "sales_day")
        if store.delete_sales_day(d):
            store.audit("delete-sales", d)
            return {"ok": True, "removed": f"revenue for {d}"}
        raise HTTPException(404, f"No revenue stored for {d}.")
    if snapshot:
        if store.delete_snapshot(snapshot):
            store.audit("delete-snapshot", snapshot)
            return {"ok": True, "removed": f"snapshot {snapshot}"}
        raise HTTPException(404, f"No snapshot {snapshot!r}.")
    raise HTTPException(400, "Nothing specified to delete.")


# ---------------------------------------------------------------- data

@app.get("/api/data")
async def data(token: str = Query(...), start: str = Query(""), end: str = Query("")):
    require_view(token)
    if IS_AGENCY:
        return agency_data(token)
    d = store.load()
    s = d["settings"]
    baseline = float(s.get("baseline_monthly") or 0)
    commission = float(s.get("commission_pct") or 0)

    lo, hi = store.date_bounds(d)
    today = _today()
    if not lo:
        lo = hi = today
    a = _iso(start, "start") if start else lo
    b = _iso(end, "end") if end else hi
    if b < a:
        a, b = b, a
    if store.days_in_range(a, b) > MAX_RANGE_DAYS:
        raise HTTPException(400, f"Range is longer than {MAX_RANGE_DAYS} days.")
    ndays = store.days_in_range(a, b)

    rows_raw, covered = store.adgroups_in_range(d, a, b)
    tags = {t["adgroup"]: t for t in d["tags"]}
    rows = []
    for r in rows_raw:
        t = tags.get(r["adgroup"], {})
        rows.append({**parse.funnel(r), "asin": t.get("asin", ""),
                     "dest_url": t.get("dest_url", ""), "tag_id": t.get("tag_id", "")})
    rows.sort(key=lambda r: (-r["sales"], -r["clicks"], r["adgroup"]))
    tot = {k: sum(r[k] for r in rows) for k in
           ("clicks", "dpv", "atc", "purchases", "sales", "brb")}
    tot = parse.funnel({**tot, "adgroup": "TOTAL"})

    series = []
    for day in store.iter_days(a, b):
        dr = d["daily"].get(day)
        if dr is None:
            continue
        series.append({"date": day,
                       "clicks": sum(x.get("clicks", 0) for x in dr),
                       "purchases": sum(x.get("purchases", 0) for x in dr),
                       "sales": round(sum(x.get("sales", 0.0) for x in dr), 2)})

    sales_days = store.sales_in_range(d, a, b)
    total_sales, manual_months, daily_days, basis = store.revenue_for_range(d, a, b)
    # A manually entered month covers every day in it, so coverage is the union
    # of daily rows and days inside a manual month. Without this the hub would
    # warn about "missing" days that are in fact accounted for.
    covered_rev = set(daily_days)
    for m in manual_months:
        covered_rev.update(day for day in store.iter_days(a, b)
                           if store.month_of(day) == m)
    inc = parse.incremental(total_sales, baseline, ndays,
                            days_with_data=len(covered_rev))
    inc["attributed_sales"] = tot["sales"]
    # Never divide by a negative or zero denominator, and never apportion
    # against an uplift that does not exist.
    inc["attributed_share_of_incremental"] = (
        tot["sales"] / inc["incremental"]
        if inc["baseline_set"] and inc["incremental"] > 0 else None)
    # With no baseline the formula returns the whole of revenue as incremental,
    # which would invoice a share of GROSS. Emit null and let the UI explain.
    inc["commission_due"] = (round(max(0.0, inc["incremental"]) * commission, 2)
                             if inc["baseline_set"] else None)
    inc["commission_pct"] = commission
    inc["sales_days_with_data"] = len(covered_rev)
    inc["revenue_basis"] = basis
    inc["manual_months"] = manual_months

    missing_sales = [day for day in store.iter_days(a, b) if day not in covered_rev]
    missing_attr = [day for day in store.iter_days(a, b) if day not in d["daily"]]

    snaps = [{"key": k, **{kk: vv for kk, vv in v.items() if kk != "rows"},
              "n": len(v["rows"]),
              "sales": round(sum(x.get("sales", 0.0) for x in v["rows"]), 2),
              "clicks": sum(x.get("clicks", 0) for x in v["rows"])}
             for k, v in sorted(d["snapshots"].items(), reverse=True)]

    return JSONResponse({
        "ok": True,
        "settings": {"baseline_monthly": baseline, "commission_pct": commission},
        "range": {"start": a, "end": b, "days": ndays,
                  "bounds": {"min": lo, "max": hi},
                  "today": today,
                  "attribution_days_with_data": len(covered),
                  "missing_sales_days": missing_sales[:40],
                  "missing_attr_days": missing_attr[:40]},
        "rows": rows, "total": tot, "series": series,
        "incremental": inc, "sales_days": sales_days,
        "tags": d["tags"], "snapshots": snaps,
        "uploads": d["uploads"][:25], "audit": d["audit"][:25],
        "has_sales": bool(covered_rev), "has_attribution": bool(rows),
        "any_data": bool(d["sales"] or d["daily"] or d["months"]),
        "is_admin": is_admin(token),
        "role": ROLE,
        "months": [{"month": m, **v} for m, v in sorted(d["months"].items(),
                                                        reverse=True)],
        "agencies": [{"slug": k, "name": v["name"], "active": v.get("active", True),
                      "token": v.get("token", "") if is_admin(token) else "",
                      "created": v.get("created", "")}
                     for k, v in sorted(d["agencies"].items())],
        "agency_totals": store.agency_totals(d, a, b),
        "credits": d["credits"],
        "released": d.get("released", {}),
        "autopub": d.get("autopub", {}),
        # Per agency, per month: what the hub would credit, whether you have
        # overridden it, and whether it is allowed out yet.
        "credit_view": {
            sl: {m: {**auto_credit(d, m, sl),
                     "override": d["credits"].get(m, {}).get(sl),
                     "released": store.is_released(d, m, sl),
                     "effective": effective_credit(d, m, sl)}
                 for m in _months_with_rows(d, sl)}
            for sl in d["agencies"]
        } if is_admin(token) else {},
        "months_with_rows": {sl: _months_with_rows(d, sl) for sl in d["agencies"]},
        "published": d["published"],
        "agency_base_url": AGENCY_BASE_URL if is_admin(token) else "",
        "can_publish": bool(AGENCY_BASE_URL and PUBLISH_SECRET),
    })


def agency_data(token: str) -> JSONResponse:
    """
    The agency view. Reads only this box's published periods. There is no
    range maths here because there is no raw data here — only the monthly
    slices the internal hub chose to send.
    """
    d = store.load()
    me = d.get("agency") or {}
    periods = d.get("periods") or {}
    months = sorted(periods, reverse=True)
    return JSONResponse({
        "ok": True, "role": "agency", "is_admin": False,
        "agency": {"slug": me.get("slug", ""), "name": me.get("name", "")},
        "months": months,
        "periods": [periods[m] for m in months],
        "latest": periods[months[0]] if months else None,
        "any_data": bool(months),
    })


# ---------------------------------------------------------------- pages

@app.get("/hub", response_class=HTMLResponse)
async def hub(token: str = Query("")):
    require_view(token)
    return HTMLResponse(ui.page(token=token, admin=False, role=ROLE))


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(admin: str = Query("")):
    require_admin(admin)
    return HTMLResponse(ui.page(token=admin, admin=True, role=ROLE))


@app.get("/upload", response_class=HTMLResponse)
async def upload_page(token: str = Query("")):
    """
    A page with the upload form and nothing else, for whatever drives the
    browser on your behalf. No settings, no publish, no wipe, no revenue.
    """
    require_uploader(token)
    return HTMLResponse(ui.upload_page(token=token))


@app.get("/api/upload-context")
async def upload_context(token: str = Query(...)):
    """
    What the upload page needs and nothing more: which agencies exist, which
    days are already held, and what was last ingested. Deliberately carries no
    revenue, baseline, commission or per-agency figure, because the caller may
    be an automation and this is the smallest thing that lets it work.
    """
    require_uploader(token)
    d = store.load()
    today = _today()
    yday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    have = sorted(d["daily"])
    recent = [day for day in store.iter_days(
        (date.fromisoformat(today) - timedelta(days=29)).isoformat(), yday)]
    return JSONResponse({
        "ok": True,
        "agencies": [{"slug": k, "name": v["name"]}
                     for k, v in sorted(d["agencies"].items())
                     if v.get("active", True)],
        "today": today, "yesterday": yday,
        "attribution_days_held": have[-60:],
        "missing_last_30": [day for day in recent if day not in d["daily"]],
        "has_tags": bool(d["tags"]),
        "uploads": [{"when": u["when"], "kind": u["kind"], "file": u["file"],
                     "rows": u["rows"], "detail": u.get("detail", "")}
                    for u in d["uploads"][:10]],
        "scope": "upload-only" if is_uploader_only(token) else "admin",
    })


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
async def root():
    return HTMLResponse(ui.landing())
