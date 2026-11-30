"""
Amazon Hub — upload-driven reporting for Amazon Seller Central.

Two views, both date-ranged:
  1. INCREMENTAL REVENUE   revenue in range less a configured baseline
  2. ATTRIBUTION           per-ad-group funnel from Amazon Attribution

The service holds NO Amazon credentials and makes NO outbound calls. Exports are
uploaded by hand. An upload-only service cannot damage a Seller Central account.

Access:
  ADMIN_TOKEN   upload and settings   /admin?admin=...
  AGENCY_TOKEN  read only             /hub?token=...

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
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
MAX_RANGE_DAYS = 1100
MIN_DATE, MAX_DATE = date(2015, 1, 1), date(2100, 1, 1)

app = FastAPI(title="Amazon Hub")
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


def require_admin(t: Optional[str]) -> None:
    _require(t, ADMIN_TOKEN, "admin")


def is_admin(t: Optional[str]) -> bool:
    return bool(ADMIN_TOKEN and t and _eq(t, ADMIN_TOKEN))


def require_view(t: Optional[str]) -> None:
    if is_admin(t):
        return
    _require(t, AGENCY_TOKEN, "agency")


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
                 label: str = Form("")):
    require_admin(admin)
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
            if day:
                d = _iso(day, "day")
                if d > _today():
                    raise HTTPException(400, f"{d} is in the future.")
                n, existed = store.put_daily(d, parsed)
                store.log_upload(kind, file.filename, n, f"day {d}")
                store.audit("upload-daily", f"{file.filename} -> {d}",
                            after={"rows": n, "replaced": existed})
                return {"ok": True, "kind": kind, "rows": n, "scope": "daily",
                        "day": d, "replaced": existed,
                        "detail": (f"{n} ad groups stored for {d}."
                                   + (" This replaced the day already held."
                                      if existed else ""))}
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
    total_sales = round(sum(x["sales"] for x in sales_days), 2)
    inc = parse.incremental(total_sales, baseline, ndays,
                            days_with_data=len(sales_days))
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
    inc["sales_days_with_data"] = len(sales_days)

    missing_sales = [day for day in store.iter_days(a, b) if day not in d["sales"]]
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
        "has_sales": bool(sales_days), "has_attribution": bool(rows),
        "any_data": bool(d["sales"] or d["daily"]),
        "is_admin": is_admin(token),
    })


# ---------------------------------------------------------------- pages

@app.get("/hub", response_class=HTMLResponse)
async def hub(token: str = Query("")):
    require_view(token)
    return HTMLResponse(ui.page(token=token, admin=False))


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(admin: str = Query("")):
    require_admin(admin)
    return HTMLResponse(ui.page(token=admin, admin=True))


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
async def root():
    return HTMLResponse(ui.landing())
