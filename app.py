"""
Nature's Blooms — Amazon Hub.

Two tabs:
  1. INCREMENTAL REVENUE   total Amazon revenue less a frozen baseline, any date range
  2. ATTRIBUTION           per-ad-group funnel from Amazon Attribution, any date range

This service has NO Amazon credentials and makes NO outbound calls. The exports are
downloaded by hand and uploaded here. Until SP-API is registered there is nothing to
connect to, and an upload-only service cannot damage a Seller Central account.

Access:
  ADMIN_TOKEN   upload and settings   /admin?admin=...
  AGENCY_TOKEN  read only             /hub?token=...     <- the agency's link
"""
from __future__ import annotations

import hmac
import os
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

import parse
import store
import ui

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
AGENCY_TOKEN = os.getenv("AGENCY_TOKEN", "")

app = FastAPI(title="Nature's Blooms — Amazon Hub")


def _require(token: Optional[str], expected: str, what: str) -> None:
    if not expected or not token or not hmac.compare_digest(token, expected):
        raise HTTPException(401, f"{what} token required")


def require_admin(t: Optional[str]) -> None:
    _require(t, ADMIN_TOKEN, "admin")


def require_view(t: Optional[str]) -> None:
    if ADMIN_TOKEN and t and hmac.compare_digest(t, ADMIN_TOKEN):
        return
    _require(t, AGENCY_TOKEN, "agency")


def _iso(s: str) -> str:
    s = (s or "").strip()
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        raise HTTPException(400, f"date {s!r} must be YYYY-MM-DD")


# ---------------------------------------------------------------- upload

@app.post("/api/upload")
async def upload(admin: str = Form(...), file: UploadFile = File(...),
                 day: str = Form(""), start: str = Form(""), end: str = Form(""),
                 label: str = Form("")):
    """
    One endpoint for every export; the CSV header decides what it is.

    Ad-group exports need a window, because the file does not carry one:
      day=YYYY-MM-DD            a single day. Summable into any date range.
      start=... end=...         a multi-day snapshot. Stored separately and NEVER
                                summed with dailies — an MTD file already contains
                                every day inside it.
    """
    require_admin(admin)
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    kind, rows = parse.sniff(raw)

    if kind == "TAGS":
        parsed = parse.parse_tags(rows)
        n = store.upsert_tags(parsed)
        store.log_upload(kind, file.filename, n, "tag mapping updated")
        return {"ok": True, "kind": kind, "rows": n,
                "detail": f"{n} ad-group tags upserted"}

    if kind == "ADGROUPS":
        parsed = parse.parse_adgroups(rows)
        if day:
            d = _iso(day)
            n = store.put_daily(d, parsed)
            store.log_upload(kind, file.filename, n, f"day {d}")
            return {"ok": True, "kind": kind, "rows": n, "scope": "daily", "day": d,
                    "detail": f"{n} ad groups stored for {d}"}
        if start and end:
            a, b = _iso(start), _iso(end)
            if b < a:
                raise HTTPException(400, "end date is before start date")
            key = f"{a}_{b}"
            n = store.put_snapshot(key, a, b, parsed, label)
            store.log_upload(kind, file.filename, n, f"snapshot {a} to {b}")
            return {"ok": True, "kind": kind, "rows": n, "scope": "snapshot",
                    "detail": f"{n} ad groups stored as a snapshot, {a} to {b}. "
                              f"Snapshots are shown for reconciliation and are never "
                              f"added to the daily totals."}
        raise HTTPException(400, "An ad-group export needs a window: either a single "
                                 "day, or a start and end date for a snapshot.")

    if kind == "SALES":
        parsed = parse.parse_sales(rows)
        if not parsed:
            raise HTTPException(400, "Sales export recognised but no date/amount "
                                     "columns could be read. Tell me the column names.")
        n = store.put_sales(parsed)
        span = f"{parsed[0]['date']} to {parsed[-1]['date']}"
        store.log_upload(kind, file.filename, n, span)
        return {"ok": True, "kind": kind, "rows": n,
                "detail": f"{n} days of sales stored ({span})"}

    raise HTTPException(400, f"Could not recognise {file.filename!r}. Expected an "
                             f"Attribution Tags export, an Attribution ad-group "
                             f"export, or a sales export with a date and an amount.")


# ---------------------------------------------------------------- settings

def _num(v: str, field: str) -> float:
    """
    Accept what a browser might actually send. A comma-decimal locale renders
    0.25 in a number input as "0,25" and some browsers post it that way, so a
    bare float() would blow up on a value the user never typed.
    """
    t = str(v).strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        raise HTTPException(400, f"{field} must be a number, got {v!r}")


@app.post("/api/settings")
async def settings(admin: str = Form(...), baseline_monthly: str = Form(None),
                   commission_pct: str = Form(None)):
    require_admin(admin)
    if baseline_monthly is not None:
        b = _num(baseline_monthly, "baseline_monthly")
        if b < 0:
            raise HTTPException(400, "baseline cannot be negative")
        store.set_setting("baseline_monthly", b)
    if commission_pct is not None:
        c = _num(commission_pct, "commission_pct")
        # Tolerate a percent typed as 25 rather than 0.25 — the UI sends the
        # fraction, but a hand-crafted request should not silently set 2500%.
        if c > 1:
            c = c / 100
        if not 0 <= c <= 1:
            raise HTTPException(400, "commission must be between 0 and 100%")
        store.set_setting("commission_pct", c)
    return {"ok": True, "settings": store.load()["settings"]}


@app.post("/api/delete")
async def delete(admin: str = Form(...), day: str = Form(""), snapshot: str = Form("")):
    require_admin(admin)
    if day and store.delete_day(_iso(day)):
        return {"ok": True, "removed": f"daily {day}"}
    if snapshot and store.delete_snapshot(snapshot):
        return {"ok": True, "removed": f"snapshot {snapshot}"}
    raise HTTPException(404, "nothing matched")


# ---------------------------------------------------------------- data

@app.get("/api/data")
async def data(token: str = Query(...), start: str = Query(""), end: str = Query("")):
    require_view(token)
    d = store.load()
    s = d["settings"]

    lo, hi = store.date_bounds(d)
    if not lo:
        today = date.today().isoformat()
        lo = hi = today
    a = _iso(start) if start else lo
    b = _iso(end) if end else hi
    if b < a:
        a, b = b, a
    ndays = store.days_in_range(a, b)

    # ---- attribution, summed from the daily buckets only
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

    # ---- per-day attribution series, for the daily table
    series = []
    for day in store.iter_days(a, b):
        dr = d["daily"].get(day)
        if not dr:
            continue
        series.append({
            "date": day,
            "clicks": sum(x.get("clicks", 0) for x in dr),
            "purchases": sum(x.get("purchases", 0) for x in dr),
            "sales": round(sum(x.get("sales", 0.0) for x in dr), 2),
        })

    # ---- incremental
    sales_days = store.sales_in_range(d, a, b)
    total_sales = round(sum(x["sales"] for x in sales_days), 2)
    inc = parse.incremental(total_sales, s["baseline_monthly"], ndays)
    inc["attributed_sales"] = tot["sales"]
    inc["attributed_share_of_incremental"] = (
        tot["sales"] / inc["incremental"] if inc["incremental"] else None)
    inc["commission_due"] = round(max(0.0, inc["incremental"]) * s["commission_pct"], 2)
    inc["commission_pct"] = s["commission_pct"]
    inc["sales_days_with_data"] = len(sales_days)

    snaps = [{"key": k, **{kk: vv for kk, vv in v.items() if kk != "rows"},
              "n": len(v["rows"]),
              "sales": round(sum(x.get("sales", 0.0) for x in v["rows"]), 2),
              "clicks": sum(x.get("clicks", 0) for x in v["rows"])}
             for k, v in sorted(d["snapshots"].items(), reverse=True)]

    return JSONResponse({
        "ok": True,
        "settings": s,
        "range": {"start": a, "end": b, "days": ndays,
                  "bounds": {"min": lo, "max": hi},
                  "attribution_days_with_data": len(covered)},
        "rows": rows,
        "total": tot,
        "series": series,
        "incremental": inc,
        "sales_days": sales_days,
        "tags": d["tags"],
        "snapshots": snaps,
        "uploads": d["uploads"][:12],
        "has_sales": bool(sales_days),
        "has_attribution": bool(rows),
        "any_data": bool(d["sales"] or d["daily"]),
    })


# ---------------------------------------------------------------- pages

@app.get("/hub", response_class=HTMLResponse)
async def hub(token: str = Query("")):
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
