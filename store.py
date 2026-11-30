"""
Disk persistence. Deliberately has NO http client — this module only ever touches
the local filesystem, and a test asserts that.

Writes are atomic: temp file alongside, fsync, rename. A crash mid-write leaves the
previous good file intact rather than a truncated one.

DATA MODEL — the important bit
------------------------------
Amazon's ad-group export has no per-row date. It is a total for whatever window was
selected at download time. So the window has to be recorded by the uploader, and
two kinds of upload must never be mixed:

  daily[YYYY-MM-DD]      one day. SUMMABLE — a date range adds these up.
  snapshots[key]         a multi-day window (e.g. MTD). NEVER summed with dailies,
                         because an MTD file already contains every daily in it.
                         Kept for reconciliation only.

Adding an MTD total to its own constituent days would double-count the whole month.
That separation is the single reason this file is shaped the way it is.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

STORE_PATH = Path(os.getenv("DATA_STORE_PATH", "/tmp/nb-amazon-hub.json"))

# Commercial terms are configuration, not code. They are read from the environment
# so no real figure ever enters the repository. Both are editable in the admin UI
# once the service is running; these are only the first-run defaults.
DEFAULT_BASELINE = float(os.getenv("DEFAULT_BASELINE_MONTHLY", "0"))
DEFAULT_COMMISSION = float(os.getenv("DEFAULT_COMMISSION_PCT", "0"))

EMPTY: Dict[str, Any] = {
    "tags": [],        # config: ad group -> tag id -> ASIN
    "daily": {},       # ISO date -> [adgroup rows]        SUMMABLE
    "snapshots": {},   # key -> {start,end,label,rows}     NOT summable
    "sales": {},       # ISO date -> total revenue
    "settings": {},   # populated from env on first load — see DEFAULTS below
    "uploads": [],
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load() -> Dict[str, Any]:
    if not STORE_PATH.exists():
        return json.loads(json.dumps(EMPTY))
    try:
        d = json.loads(STORE_PATH.read_text())
    except json.JSONDecodeError:
        return json.loads(json.dumps(EMPTY))
    for k, v in EMPTY.items():
        d.setdefault(k, json.loads(json.dumps(v)))
    d["settings"].setdefault("baseline_monthly", DEFAULT_BASELINE)
    d["settings"].setdefault("commission_pct", DEFAULT_COMMISSION)
    return d


def save(d: Dict[str, Any]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(STORE_PATH.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as fh:
            json.dump(d, fh, indent=2, sort_keys=True)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, STORE_PATH)
        STORE_PATH.chmod(0o600)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# ---------------------------------------------------------------- writes

def upsert_tags(rows: List[Dict[str, Any]]) -> int:
    """Config. Replace by ad group so re-uploading the same file is a no-op."""
    d = load()
    by = {t["adgroup"]: t for t in d["tags"]}
    for r in rows:
        by[r["adgroup"]] = r
    d["tags"] = sorted(by.values(), key=lambda t: t["adgroup"])
    save(d)
    return len(rows)


def put_daily(day: str, rows: List[Dict[str, Any]]) -> int:
    """One day of ad-group performance. Re-uploading a day overwrites it, because
       Amazon restates recent days and the newest download is the right one."""
    d = load()
    d["daily"][day] = rows
    save(d)
    return len(rows)


def put_snapshot(key: str, start: str, end: str, rows: List[Dict[str, Any]],
                 label: str = "") -> int:
    d = load()
    d["snapshots"][key] = {"start": start, "end": end, "label": label or key,
                           "uploaded": _now(), "rows": rows}
    save(d)
    return len(rows)


def put_sales(rows: List[Dict[str, Any]]) -> int:
    d = load()
    for r in rows:
        d["sales"][r["date"]] = r["sales"]
    save(d)
    return len(rows)


def log_upload(kind: str, filename: str, n: int, detail: str = "") -> None:
    d = load()
    d["uploads"].insert(0, {"when": _now(), "kind": kind, "file": filename,
                            "rows": n, "detail": detail})
    d["uploads"] = d["uploads"][:60]
    save(d)


def set_setting(key: str, value: Any) -> None:
    d = load()
    d["settings"][key] = value
    save(d)


def delete_day(day: str) -> bool:
    d = load()
    if day in d["daily"]:
        del d["daily"][day]
        save(d)
        return True
    return False


def delete_snapshot(key: str) -> bool:
    d = load()
    if key in d["snapshots"]:
        del d["snapshots"][key]
        save(d)
        return True
    return False


# ---------------------------------------------------------------- reads

def _d(s: str) -> Optional[date]:
    try:
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        return None


def date_bounds(d: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """Earliest and latest date held anywhere, across sales and daily attribution."""
    keys = list(d["sales"].keys()) + list(d["daily"].keys())
    keys = sorted(k for k in keys if _d(k))
    return (keys[0], keys[-1]) if keys else (None, None)


def days_in_range(start: str, end: str) -> int:
    a, b = _d(start), _d(end)
    if not a or not b or b < a:
        return 0
    return (b - a).days + 1


def iter_days(start: str, end: str):
    a, b = _d(start), _d(end)
    if not a or not b:
        return
    cur = a
    while cur <= b:
        yield cur.isoformat()
        cur += timedelta(days=1)


def sales_in_range(d: Dict[str, Any], start: str, end: str) -> List[Dict[str, Any]]:
    out = []
    for day in iter_days(start, end):
        if day in d["sales"]:
            out.append({"date": day, "sales": d["sales"][day]})
    return out


def adgroups_in_range(d: Dict[str, Any], start: str, end: str
                      ) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Sum the DAILY buckets that fall inside the range, grouped by ad group.
    Snapshots are never included — see the note at the top of this file.
    Returns (rows, days_covered).
    """
    agg: Dict[str, Dict[str, Any]] = {}
    covered: List[str] = []
    for day in iter_days(start, end):
        rows = d["daily"].get(day)
        if not rows:
            continue
        covered.append(day)
        for r in rows:
            a = agg.setdefault(r["adgroup"], {
                "adgroup": r["adgroup"], "channel": r.get("channel", ""),
                "publisher": r.get("publisher", ""),
                "clicks": 0, "dpv": 0, "atc": 0, "purchases": 0,
                "sales": 0.0, "brb": 0.0})
            for k in ("clicks", "dpv", "atc", "purchases"):
                a[k] += r.get(k, 0)
            for k in ("sales", "brb"):
                a[k] = round(a[k] + r.get(k, 0.0), 2)
    return list(agg.values()), covered
