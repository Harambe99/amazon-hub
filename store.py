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
import re
import shutil
import tempfile
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

STORE_PATH = Path(os.getenv("DATA_STORE_PATH", "/tmp/nb-amazon-hub.json"))

# "internal" runs the full hub. "agency" runs a read-only box that holds nothing
# but the snapshots the internal hub published to it. Same code, two services,
# two disks — an agency reading its own box cannot reach internal numbers
# because they were never written there.
ROLE = os.getenv("HUB_ROLE", "internal").strip().lower()
if ROLE not in ("internal", "agency"):
    raise RuntimeError(f"HUB_ROLE must be 'internal' or 'agency', got {ROLE!r}")
IS_AGENCY = ROLE == "agency"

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

_MONTH_KEY = re.compile(r"^\d{4}-\d{2}$")


class StoreUnreadable(RuntimeError):
    """The store exists but cannot be parsed. Never silently replaced."""


EMPTY: Dict[str, Any] = {
    "tags": [],        # config: ad group -> tag id -> ASIN
    "daily": {},       # ISO date -> [adgroup rows]        SUMMABLE
    "snapshots": {},   # key -> {start,end,label,rows}     NOT summable
    "sales": {},       # ISO date -> total revenue
    "months": {},      # "YYYY-MM" -> {revenue, source, note, updated}
    "agencies": {},    # slug -> {name, token, active, created}
    "credits": {},     # "YYYY-MM" -> {slug: amount}   MANUAL OVERRIDE only
    "released": {},    # slug -> [ISO day, ...]  which revenue days may go out
    "autopub": {},     # slug -> true            push attribution on upload
    "published": {},   # slug -> {when, months:[...], ok, detail}
    "settings": {},    # filled from env on first load
    "uploads": [],     # what was ingested, when
    "audit": [],       # every mutation that changes a number
}

# An agency-role box holds only what was published to it. It never contains the
# internal store's revenue, baseline, other agencies, or their tracking links.
EMPTY_AGENCY: Dict[str, Any] = {
    "agency": {},      # {slug, name}
    "periods": {},     # "YYYY-MM" -> published snapshot for this one agency
    "settings": {},
    "audit": [],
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



def _migrate_released(d: Dict[str, Any]) -> None:
    """
    `released` was {month: {slug: bool}} and is now {slug: [day, ...]}.

    Both are dicts, so the type check above waves the old one through and the
    new reader finds nothing — an agency's releases would vanish without a
    word. Convert a month-level true into every day of that month, which is
    what it meant.
    """
    rel = d.get("released") or {}
    if not rel or not all(_MONTH_KEY.match(k) for k in rel):
        return
    out: Dict[str, List[str]] = {}
    for month, slugs in rel.items():
        if not isinstance(slugs, dict):
            continue
        for slug, on in slugs.items():
            if on:
                out.setdefault(slug, []).extend(
                    f"{month}-{i:02d}"
                    for i in range(1, days_in_month(month) + 1))
    d["released"] = {k: sorted(set(v)) for k, v in out.items()}


def load() -> Dict[str, Any]:
    if not STORE_PATH.exists():
        d = json.loads(json.dumps(EMPTY_AGENCY if IS_AGENCY else EMPTY))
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
    schema = EMPTY_AGENCY if ROLE == "agency" else EMPTY
    for k, v in schema.items():
        if not isinstance(d.get(k), type(v)):
            d[k] = json.loads(json.dumps(v))
    if not IS_AGENCY:
        _migrate_released(d)
        # An agency box has no baseline and no commission rate. Seeding them
        # from the environment would write commercial terms onto a disk the
        # agency's own reports are served from.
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


def put_daily(day: str, rows: List[Dict[str, Any]],
              agency: Optional[str] = None) -> Tuple[int, bool]:
    """
    Replaces the day FOR ONE AGENCY. Amazon restates recent days so the newest
    file wins, but several agencies report the same day and a whole-day replace
    would delete whichever one uploaded first — silently, and only noticed when
    their published report came back empty.
    """
    with _LOCK:
        d = load()
        prior = d["daily"].get(day, [])
        if agency is None:
            existed = bool(prior)
            d["daily"][day] = rows
        else:
            kept = [r for r in prior if (r.get("agency") or "") != agency]
            existed = len(kept) != len(prior)
            d["daily"][day] = kept + rows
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


# ------------------------------------------------- monthly revenue (manual)

def month_of(day: str) -> str:
    return day[:7]


def set_month_revenue(month: str, revenue: Optional[float], note: str = "") -> None:
    """revenue=None clears the manual figure and falls back to daily sales."""
    with _LOCK:
        d = load()
        before = d["months"].get(month)
        if revenue is None:
            d["months"].pop(month, None)
        else:
            d["months"][month] = {"revenue": round(float(revenue), 2),
                                  "source": "manual", "note": note,
                                  "updated": _now()}
        save(d)
        audit("month_revenue", month, before, d["months"].get(month))


def revenue_for_range(d: Dict[str, Any], start: str, end: str
                      ) -> Tuple[float, List[str], List[str], str]:
    """
    Revenue for a range, preferring a manual monthly figure over daily rows.

    A manual month is pro-rated by how much of that month the range covers, so
    a part-month range never claims the whole month's revenue. Returns
    (total, months_used_manually, days_used_from_daily, basis).
    """
    a, b = _d(start), _d(end)
    if not a or not b or b < a:
        return 0.0, [], [], "none"
    total, manual, daily_days = 0.0, [], []
    seen_months = set()
    for day in iter_days(start, end):
        m = month_of(day)
        if m in d["months"]:
            if m not in seen_months:
                seen_months.add(m)
                manual.append(m)
            continue
        if day in d["sales"]:
            total += float(d["sales"][day])
            daily_days.append(day)
    for m in manual:
        rec = d["months"][m]
        in_month = sum(1 for day in iter_days(start, end) if month_of(day) == m)
        total += float(rec["revenue"]) * (in_month / days_in_month(m))
    basis = ("mixed" if manual and daily_days else
             "manual" if manual else "daily" if daily_days else "none")
    return round(total, 2), manual, daily_days, basis


def days_in_month(month: str) -> int:
    y, m = int(month[:4]), int(month[5:7])
    nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - date(y, m, 1)).days


# ---------------------------------------------------------------- agencies

def _slug(name: str) -> str:
    s = "".join(c.lower() if c.isalnum() else "-" for c in name).strip("-")
    while "--" in s:
        s = s.replace("--", "-")
    return s[:40] or "agency"


def put_agency(name: str, token: str, slug: str = "", active: bool = True) -> str:
    with _LOCK:
        d = load()
        sl = slug or _slug(name)
        before = d["agencies"].get(sl)
        d["agencies"][sl] = {"slug": sl, "name": name.strip(), "token": token,
                             "active": bool(active),
                             "created": (before or {}).get("created") or _now()}
        save(d)
        audit("agency_put", sl, _redact(before), _redact(d["agencies"][sl]))
        return sl


def _redact(a: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Agency tokens never reach the audit log."""
    if not a:
        return a
    return {k: ("<set>" if k == "token" and v else v) for k, v in a.items()}


def delete_agency(slug: str) -> bool:
    with _LOCK:
        d = load()
        if slug not in d["agencies"]:
            return False
        del d["agencies"][slug]
        for m in d["credits"]:
            d["credits"][m].pop(slug, None)
        d["published"].pop(slug, None)
        save(d)
        audit("agency_delete", slug)
        return True


def agency_by_token(d: Dict[str, Any], token: str) -> Optional[Dict[str, Any]]:
    """Constant-time-ish compare over every agency so a hit is not timeable."""
    import hmac
    found = None
    for a in d["agencies"].values():
        if a.get("active") and a.get("token") and hmac.compare_digest(
                str(a["token"]).encode(), token.encode()):
            found = a
    return found


def set_credit(month: str, slug: str, amount: Optional[float]) -> None:
    with _LOCK:
        d = load()
        bucket = d["credits"].setdefault(month, {})
        before = bucket.get(slug)
        if amount is None:
            bucket.pop(slug, None)
        else:
            bucket[slug] = round(float(amount), 2)
        if not bucket:
            d["credits"].pop(month, None)
        save(d)
        audit("credit", f"{month}/{slug}", before, amount)


def set_released_days(slug: str, days: List[str], on: bool) -> int:
    """
    Choose exactly which revenue days may reach this agency.

    Day-level, not month-level, because incremental is shared. When a second
    agency starts mid-month you need to hand each of them the days their own
    work could plausibly have moved, not the whole month twice.
    """
    with _LOCK:
        d = load()
        have = set(d["released"].get(slug, []))
        before = len(have)
        if on:
            have |= {x for x in days if _d(x)}
        else:
            have -= set(days)
        if have:
            d["released"][slug] = sorted(have)
        else:
            d["released"].pop(slug, None)
        save(d)
        audit("release", f"{slug} {'+' if on else '-'}{len(days)}",
              before, len(have))
        return len(have)


def released_days(d: Dict[str, Any], slug: str) -> List[str]:
    return list(d.get("released", {}).get(slug, []))


def is_released(d: Dict[str, Any], month: str, slug: str) -> bool:
    """True when any day of that month has been released."""
    return any(x.startswith(month) for x in released_days(d, slug))


def set_autopublish(slug: str, on: bool) -> None:
    """Whether an attribution upload pushes straight through to this agency."""
    with _LOCK:
        d = load()
        if on:
            d["autopub"][slug] = True
        else:
            d["autopub"].pop(slug, None)
        save(d)
        audit("autopublish", slug, None, on)


def autopublish_on(d: Dict[str, Any], slug: str) -> bool:
    return bool(d.get("autopub", {}).get(slug))


def revenue_for_days(d: Dict[str, Any], days: List[str]) -> float:
    """
    Revenue across an arbitrary set of days, honouring manual months.

    A manual month has no per-day detail, so each released day inside it
    carries an equal share. Releasing ten days of a $3,000 month hands over
    $1,000, never the whole figure.
    """
    total = 0.0
    by_month: Dict[str, int] = {}
    for day in days:
        if not _d(day):
            continue
        m = month_of(day)
        if m in d["months"]:
            by_month[m] = by_month.get(m, 0) + 1
        elif day in d["sales"]:
            total += float(d["sales"][day])
    for m, n in by_month.items():
        total += float(d["months"][m]["revenue"]) * (n / days_in_month(m))
    return round(total, 2)


def tag_rows(rows: List[Dict[str, Any]], slug: str) -> List[Dict[str, Any]]:
    """Stamp every row from one upload with the agency it belongs to."""
    for r in rows:
        r["agency"] = slug
    return rows


def reassign_adgroup(key: str, slug: str) -> int:
    """Move one ad group to a different agency across every day already stored."""
    with _LOCK:
        d = load()
        n = 0
        for rows in d["daily"].values():
            for r in rows:
                if (r.get("key") or r.get("adgroup")) == key:
                    r["agency"] = slug
                    n += 1
        for snap in d["snapshots"].values():
            for r in snap.get("rows", []):
                if (r.get("key") or r.get("adgroup")) == key:
                    r["agency"] = slug
                    n += 1
        save(d)
        audit("reassign", f"{key} -> {slug}", None, n)
        return n


def record_publish(slug: str, months: List[str], ok: bool, detail: str) -> None:
    with _LOCK:
        d = load()
        d["published"][slug] = {"when": _now(), "months": months,
                                "ok": bool(ok), "detail": detail}
        save(d)


# ------------------------------------------------- agency-role box only

def put_period(month: str, payload: Dict[str, Any]) -> None:
    with _LOCK:
        d = load()
        d["periods"][month] = payload
        save(d)


def set_agency_identity(slug: str, name: str) -> None:
    with _LOCK:
        d = load()
        d["agency"] = {"slug": slug, "name": name}
        save(d)


# ---------------------------------------------------------------- wipe

def summary() -> Dict[str, int]:
    """Counts of what is held, for the audit trail either side of a wipe."""
    d = load()
    if IS_AGENCY:
        return {"periods": len(d.get("periods", {}))}
    return {"tags": len(d["tags"]), "attribution_days": len(d["daily"]),
            "snapshots": len(d["snapshots"]), "revenue_days": len(d["sales"]),
            "revenue_months": len(d["months"]), "agencies": len(d["agencies"]),
            "credit_months": len(d["credits"])}


def reset(keep_agencies: bool = True, keep_settings: bool = True) -> Dict[str, int]:
    """
    Clear uploaded data. Returns what was removed.

    Agencies survive by default. Deleting one mints a new token next time it is
    added, which silently breaks the link already in the agency's hands.
    """
    with _LOCK:
        d = load()
        cleared = {
            "tag mappings": len(d["tags"]),
            "attribution days": len(d["daily"]),
            "snapshots": len(d["snapshots"]),
            "revenue days": len(d["sales"]),
            "revenue months": len(d["months"]),
            "credit months": len(d["credits"]),
        }
        d["tags"] = []
        d["daily"] = {}
        d["snapshots"] = {}
        d["sales"] = {}
        d["months"] = {}
        d["credits"] = {}
        d["uploads"] = []
        d["published"] = {}
        if not keep_agencies:
            cleared["agencies"] = len(d["agencies"])
            d["agencies"] = {}
        if not keep_settings:
            cleared["settings"] = len(d["settings"])
            d["settings"] = {}
        save(d)
        return {k: v for k, v in cleared.items() if v}


def drop_periods(month: Optional[str] = None) -> int:
    """Agency box: remove one published month, or all of them."""
    with _LOCK:
        d = load()
        periods = d.get("periods", {})
        if month:
            n = 1 if periods.pop(month, None) is not None else 0
        else:
            n = len(periods)
            d["periods"] = {}
        save(d)
        return n


# ---------------------------------------------------------------- reads

def _d(s: str) -> Optional[date]:
    try:
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        return None


def date_bounds(d: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    keys = sorted(k for k in (list(d["sales"]) + list(d["daily"])) if _d(k))
    months = sorted(d.get("months", {}))
    if months:
        lo = months[0] + "-01"
        hi = f"{months[-1]}-{days_in_month(months[-1]):02d}"
        keys = sorted(keys + [lo, hi])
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


def adgroups_in_range(d: Dict[str, Any], start: str, end: str,
                      agency: Optional[str] = None
                      ) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Sums the DAILY buckets only. Snapshots are never included.

    agency=<slug> filters to one agency's rows. That filter is applied here, at
    the data layer, so a scoped caller can never be handed another agency's
    numbers by a mistake further up.
    """
    agg: Dict[str, Dict[str, Any]] = {}
    covered: List[str] = []
    for day in iter_days(start, end):
        rows = d["daily"].get(day)
        if not rows:
            continue
        hit = False
        for r in rows:
            own = r.get("agency") or ""
            if agency is not None and own != agency:
                continue
            hit = True
            k = r.get("key") or r["adgroup"]
            a = agg.setdefault(k, {
                "adgroup": r["adgroup"], "campaign": r.get("campaign", ""),
                "key": k, "channel": r.get("channel", ""),
                "publisher": r.get("publisher", ""), "agency": own,
                "clicks": 0, "dpv": 0, "atc": 0, "purchases": 0,
                "sales": 0.0, "brb": 0.0})
            for f in ("clicks", "dpv", "atc", "purchases"):
                a[f] += r.get(f, 0)
            for f in ("sales", "brb"):
                a[f] = round(a[f] + r.get(f, 0.0), 2)
        if hit:
            covered.append(day)
    return list(agg.values()), covered


def agency_totals(d: Dict[str, Any], start: str, end: str) -> Dict[str, Dict[str, Any]]:
    """Per-agency attributed totals for the range, for the allocation table."""
    out: Dict[str, Dict[str, Any]] = {}
    rows, _ = adgroups_in_range(d, start, end)
    for r in rows:
        slug = r.get("agency") or ""
        a = out.setdefault(slug, {"slug": slug, "adgroups": 0, "clicks": 0,
                                  "purchases": 0, "sales": 0.0})
        a["adgroups"] += 1
        a["clicks"] += r.get("clicks", 0)
        a["purchases"] += r.get("purchases", 0)
        a["sales"] = round(a["sales"] + r.get("sales", 0.0), 2)
    return out
