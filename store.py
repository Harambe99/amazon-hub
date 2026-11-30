"""
Disk persistence. Deliberately has NO http client — this module only ever touches
the local filesystem, and a test asserts that.

Two rules that exist because breaking either loses money:

1. A STORE WE CANNOT READ IS NEVER TREATED AS EMPTY. Returning {} on a corrupt
   file means the next upload writes a fresh store over it and every day of
   history, the frozen baseline and the commission rate are gone with no notice.
   Instead the bad file is quarantined with a timestamp and StoreUnreadable is
   raised, so the service fails loudly and the data is still on disk.

2. DAILY AND SNAPSHOT BUCKETS NEVER MIX. Amazon's ad-group export has no
   per-row date; it totals whatever window was selected. A month-to-date file
   already contains every day inside it, so adding it to the dailies would
   double-count the month. Snapshots are stored apart and never summed.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

STORE_PATH = Path(os.getenv("DATA_STORE_PATH", "/tmp/nb-amazon-hub.json"))

# First-run defaults come from the environment so no commercial figure is ever
# committed to the repository.
DEFAULT_BASELINE = float(os.getenv("DEFAULT_BASELINE_MONTHLY", "0"))
DEFAULT_COMMISSION = float(os.getenv("DEFAULT_COMMISSION_PCT", "0"))

MAX_UPLOAD_LOG = 200
MAX_AUDIT_LOG = 500

# One process, one worker, but uploads interleave with reads. Every read-modify-
# write goes through this lock so a concurrent upload cannot lose the other's
# changes.
_LOCK = threading.RLock()


class StoreUnreadable(RuntimeError):
    """The store exists but cannot be parsed. Never silently replaced."""


EMPTY: Dict[str, Any] = {
    "tags": [],        # config: ad group -> tag id -> ASIN
    "daily": {},       # ISO date -> [adgroup rows]        SUMMABLE
    "snapshots": {},   # key -> {start,end,label,rows}     NOT summable
    "sales": {},       # ISO date -> total revenue
    "settings": {},    # filled from env on first load
    "uploads": [],     # what was ingested, when
    "audit": [],       # every mutation that changes a number
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _quarantine(reason: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = STORE_PATH.with_name(f"{STORE_PATH.name}.corrupt-{stamp}")
    try:
        shutil.copy2(STORE_PATH, dest)
    except OSError:
        pass
    return dest


def load() -> Dict[str, Any]:
    if not STORE_PATH.exists():
        d = json.loads(json.dumps(EMPTY))
    else:
        try:
            raw = STORE_PATH.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError) as e:
            dest = _quarantine(str(e))
            raise StoreUnreadable(
                f"The data store at {STORE_PATH} could not be read ({e}). A copy "
                f"was kept at {dest}. Nothing has been overwritten. Restore a "
                f"good copy or move the file aside to start fresh.")
        if not raw.strip():
            d = json.loads(json.dumps(EMPTY))
        else:
            try:
                d = json.loads(raw)
            except json.JSONDecodeError as e:
                dest = _quarantine(str(e))
                raise StoreUnreadable(
                    f"The data store at {STORE_PATH} is not valid JSON ({e}). A "
                    f"copy was kept at {dest}. Nothing has been overwritten.")
            if not isinstance(d, dict):
                dest = _quarantine("top level is not an object")
                raise StoreUnreadable(
                    f"The data store at {STORE_PATH} is valid JSON but not an "
                    f"object. A copy was kept at {dest}.")
    for k, v in EMPTY.items():
        if not isinstance(d.get(k), type(v)):
            d[k] = json.loads(json.dumps(v))
    d["settings"].setdefault("baseline_monthly", DEFAULT_BASELINE)
    d["settings"].setdefault("commission_pct", DEFAULT_COMMISSION)
    return d


def save(d: Dict[str, Any]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(STORE_PATH.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=2, sort_keys=True)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, STORE_PATH)
        STORE_PATH.chmod(0o600)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    _sweep_orphan_temps()


def _sweep_orphan_temps() -> None:
    """A kill between mkstemp and replace leaves a full-size temp behind."""
    cutoff = datetime.now(timezone.utc).timestamp() - 3600
    try:
        for p in STORE_PATH.parent.glob("*.tmp"):
            if p.stat().st_mtime < cutoff:
                p.unlink(missing_ok=True)
    except OSError:
        pass


def audit(action: str, detail: str, before: Any = None, after: Any = None) -> None:
    with _LOCK:
        d = load()
        d["audit"].insert(0, {"when": _now(), "action": action, "detail": detail,
                              "before": before, "after": after})
        d["audit"] = d["audit"][:MAX_AUDIT_LOG]
        save(d)


# ---------------------------------------------------------------- writes

def upsert_tags(rows: List[Dict[str, Any]]) -> int:
    with _LOCK:
        d = load()
        by = {t["adgroup"]: t for t in d["tags"]}
        for r in rows:
            by[r["adgroup"]] = r
        d["tags"] = sorted(by.values(), key=lambda t: t["adgroup"])
        save(d)
        return len(rows)


def put_daily(day: str, rows: List[Dict[str, Any]]) -> Tuple[int, bool]:
    """Replaces the day. Amazon restates recent days, so the newest file wins."""
    with _LOCK:
        d = load()
        existed = day in d["daily"]
        d["daily"][day] = rows
        save(d)
        return len(rows), existed


def put_snapshot(key: str, start: str, end: str, rows: List[Dict[str, Any]],
                 label: str = "") -> int:
    with _LOCK:
        d = load()
        d["snapshots"][key] = {"start": start, "end": end, "label": label or key,
                               "uploaded": _now(), "rows": rows}
        save(d)
        return len(rows)


def put_sales(rows: List[Dict[str, Any]]) -> Tuple[int, int]:
    """Returns (written, overwritten) so the caller can report what changed."""
    with _LOCK:
        d = load()
        over = sum(1 for r in rows if r["date"] in d["sales"])
        for r in rows:
            d["sales"][r["date"]] = r["sales"]
        save(d)
        return len(rows), over


def log_upload(kind: str, filename: str, n: int, detail: str = "") -> None:
    with _LOCK:
        d = load()
        d["uploads"].insert(0, {"when": _now(), "kind": kind, "file": filename,
                                "rows": n, "detail": detail})
        d["uploads"] = d["uploads"][:MAX_UPLOAD_LOG]
        save(d)


def set_setting(key: str, value: Any) -> Any:
    with _LOCK:
        d = load()
        before = d["settings"].get(key)
        d["settings"][key] = value
        save(d)
        return before


def delete_day(day: str) -> bool:
    with _LOCK:
        d = load()
        if day in d["daily"]:
            del d["daily"][day]
            save(d)
            return True
        return False


def delete_sales_day(day: str) -> bool:
    with _LOCK:
        d = load()
        if day in d["sales"]:
            del d["sales"][day]
            save(d)
            return True
        return False


def delete_snapshot(key: str) -> bool:
    with _LOCK:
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
    keys = sorted(k for k in (list(d["sales"]) + list(d["daily"])) if _d(k))
    return (keys[0], keys[-1]) if keys else (None, None)


def days_in_range(start: str, end: str) -> int:
    a, b = _d(start), _d(end)
    if not a or not b or b < a:
        return 0
    return (b - a).days + 1


def iter_days(start: str, end: str, limit: int = 1100) -> Iterator[str]:
    """Bounded. An unbounded caller-supplied range would spin the worker."""
    a, b = _d(start), _d(end)
    if not a or not b:
        return
    cur, n = a, 0
    while cur <= b and n < limit:
        yield cur.isoformat()
        cur += timedelta(days=1)
        n += 1


def sales_in_range(d: Dict[str, Any], start: str, end: str) -> List[Dict[str, Any]]:
    return [{"date": day, "sales": d["sales"][day]}
            for day in iter_days(start, end) if day in d["sales"]]


def adgroups_in_range(d: Dict[str, Any], start: str, end: str
                      ) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Sums the DAILY buckets only. Snapshots are never included."""
    agg: Dict[str, Dict[str, Any]] = {}
    covered: List[str] = []
    for day in iter_days(start, end):
        rows = d["daily"].get(day)
        if not rows:
            continue
        covered.append(day)
        for r in rows:
            k = r.get("key") or r["adgroup"]
            a = agg.setdefault(k, {
                "adgroup": r["adgroup"], "campaign": r.get("campaign", ""),
                "key": k, "channel": r.get("channel", ""),
                "publisher": r.get("publisher", ""),
                "clicks": 0, "dpv": 0, "atc": 0, "purchases": 0,
                "sales": 0.0, "brb": 0.0})
            for f in ("clicks", "dpv", "atc", "purchases"):
                a[f] += r.get(f, 0)
            for f in ("sales", "brb"):
                a[f] = round(a[f] + r.get(f, 0.0), 2)
    return list(agg.values()), covered
