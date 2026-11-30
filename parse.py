"""
Parsers for the Amazon exports that feed the hub.

Everything is detected from the CSV HEADER, never the filename. Amazon's filenames
carry a date but the shape of them has changed before, and the exports are
downloaded by hand, so a renamed file must still land in the right place.

Three kinds of file are understood:

  TAGS        Amazon Attribution -> Tags export.  CONFIG, not performance.
  ADGROUPS    Amazon Attribution -> Campaign/ad-group export.  PERFORMANCE.
  SALES       Any Amazon sales/transaction export with a date and an amount.

MONEY RULES, because these numbers settle an agency invoice:
  - a value this module cannot read with certainty raises, it never guesses
  - accounting negatives, (43.98), are negative
  - a string that is ambiguous between comma-decimal and thousands separators
    is rejected rather than silently halved or multiplied by a thousand
"""
from __future__ import annotations

import csv
import io
import math
import re
from collections import Counter
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple


class ParseError(ValueError):
    """Raised when a value cannot be read with certainty. Never guess money."""


# ---------------------------------------------------------------- helpers

def _clean(s: Optional[str]) -> str:
    return (s or "").replace("﻿", "").replace("\t", "").strip().strip('"')


_BLANK = {"", "-", ".", "--", "—", "n/a", "na", "null", "none"}
# Currency symbols and ISO codes Amazon actually emits across US/CA/MX/BR.
_CURRENCY = re.compile(r"[$£€¥₹R]|USD|CAD|MXN|BRL|GBP|EUR|AUD|JPY", re.I)
_SPACES = re.compile(r"[\s   ']")


def money(s: Any, *, field: str = "amount") -> float:
    """
    '$1,234.56' -> 1234.56      '(43.98)' -> -43.98      '-$43.98' -> -43.98
    '' / '--' / 'n/a'           -> 0.0

    Raises ParseError on anything genuinely ambiguous rather than guessing,
    because a wrong amount here becomes a wrong invoice.
    """
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip()
    if t.lower() in _BLANK:
        return 0.0

    # Accounting negatives: (43.98) and ($43.98) both mean minus.
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg, t = True, t[1:-1].strip()
    if t.startswith("-") or t.endswith("-"):
        neg, t = True, t.strip("-").strip()

    # Strip only *known* formatting noise. An earlier version dropped every
    # non-digit character, which turned "abc" and "NaN" into 0.0 and "1e999"
    # into 1999.0 — a text cell in a revenue column silently booked as zero.
    t = t.rstrip("%").strip()
    t = _CURRENCY.sub("", t)
    t = _SPACES.sub("", t)
    if t in ("", ".", ","):
        return 0.0
    if not re.fullmatch(r"[\d.,]+", t):
        raise ParseError(f"{field}: cannot read {s!r} as a number")

    has_dot, has_comma = "." in t, "," in t
    if has_dot and has_comma:
        # Whichever separator comes last is the decimal point.
        dec = "." if t.rfind(".") > t.rfind(",") else ","
        thou = "," if dec == "." else "."
        t = t.replace(thou, "").replace(dec, ".")
    elif has_comma:
        head, _, tail = t.rpartition(",")
        if len(tail) == 3 and head:
            # 1,234 — could be one-thousand-two-hundred-thirty-four, or a
            # comma-decimal 1.234. Refuse rather than be wrong by 1000x.
            raise ParseError(
                f"{field}: {s!r} is ambiguous — '1,234' may be a thousands "
                f"separator or a comma decimal. Fix the export or the locale.")
        t = t.replace(",", ".")
    if t.count(".") > 1:                   # 1.234.567 — dot thousands
        head, _, tail = t.rpartition(".")
        t = head.replace(".", "") + "." + tail
    try:
        v = float(t)
    except ValueError:
        raise ParseError(f"{field}: cannot read {s!r} as a number")
    if not math.isfinite(v):
        raise ParseError(f"{field}: {s!r} is not a finite amount")
    return -v if neg else v


def num(s: Any, *, field: str = "count") -> int:
    return int(round(money(s, field=field)))


def sniff(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """Return (kind, rows). kind is TAGS | ADGROUPS | SALES | UNKNOWN."""
    text = text.lstrip("﻿")
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except csv.Error as e:
        raise ParseError(f"not readable as CSV: {e}")
    if not rows:
        return "UNKNOWN", []
    head = {_clean(h).lower() for h in rows[0].keys() if h}

    if "attribution tags" in head and "ad group" in head:
        return "TAGS", rows
    if "ad group" in head and ("total purchases" in head or "click-throughs" in head):
        return "ADGROUPS", rows
    if _date_key(rows[0]) and _amount_key(rows[0]):
        return "SALES", rows
    return "UNKNOWN", rows


# ---------------------------------------------------------------- tags

TAG_ID = re.compile(r"maas_adg_([0-9A-Fa-f]+)_")
ASIN = re.compile(r"/dp/([A-Z0-9]{10})")


def parse_tags(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    out = []
    for r in rows:
        g = {_clean(k).lower(): _clean(v) for k, v in r.items() if k}
        adgroup = g.get("ad group", "")
        if not adgroup:
            continue
        tag_url, dest = g.get("attribution tags", ""), g.get("click-through url", "")
        m, a = TAG_ID.search(tag_url), (ASIN.search(dest) or ASIN.search(tag_url))
        out.append({
            "adgroup": adgroup,
            "campaign": g.get("campaign", ""),
            "channel": g.get("channel", ""),
            "publisher": g.get("publisher", ""),
            "tag_id": m.group(1) if m else "",
            "asin": a.group(1) if a else "",
            "dest_url": dest,
            "tag_url": tag_url,
        })
    return out


# ---------------------------------------------------------------- ad groups

def parse_adgroups(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """
    One row per ad group. Campaign is carried because two campaigns can hold
    ad groups of the same name; collapsing on name alone silently merges them.
    """
    out = []
    for r in rows:
        g = {_clean(k).lower(): _clean(v) for k, v in r.items() if k}
        adgroup = g.get("ad group", "")
        if not adgroup:
            continue
        campaign = g.get("campaign", "")
        out.append({
            "adgroup": adgroup,
            "campaign": campaign,
            "key": f"{campaign}␟{adgroup}" if campaign else adgroup,
            "channel": g.get("channel", ""),
            "publisher": g.get("publisher", ""),
            "clicks": num(g.get("click-throughs"), field="click-throughs"),
            "dpv": num(g.get("total dpv"), field="total DPV"),
            "atc": num(g.get("total atc"), field="total ATC"),
            "purchases": num(g.get("total purchases"), field="total purchases"),
            "sales": money(g.get("total product sales"), field="total product sales"),
            "brb": money(g.get("brand referral bonus"), field="brand referral bonus"),
        })
    return out


# ---------------------------------------------------------------- sales

DATE_KEYS = ("date", "date/time", "purchase-date", "order date", "posted date",
             "purchase date", "day", "report date")
AMT_KEYS = ("ordered product sales", "product sales", "total sales", "sales",
            "amount", "total", "item-price")

# Day-first and month-first are tried as whole SETS, and the set is chosen per
# file in _infer_order, never per row. Mixing them row by row is how a file ends
# up half-read as March and half as May.
_MONTH_FIRST = ("%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y")
_DAY_FIRST = ("%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y")
_UNAMBIGUOUS = ("%Y-%m-%d", "%Y/%m/%d", "%b %d, %Y", "%d %b %Y", "%B %d, %Y",
                "%Y-%m-%dT%H:%M:%S", "%d-%b-%Y", "%b %d %Y")


def _date_key(row: Dict[str, str]) -> Optional[str]:
    keys = {_clean(k).lower(): k for k in row.keys() if k}
    return next((keys[k] for k in DATE_KEYS if k in keys), None)


def _amount_key(row: Dict[str, str]) -> Optional[str]:
    keys = {_clean(k).lower(): k for k in row.keys() if k}
    return next((keys[k] for k in AMT_KEYS if k in keys), None)


def _strip_date(v: str) -> str:
    t = _clean(v)
    if not t:
        return ""
    t = re.split(r"[T]", t)[0]
    t = re.sub(r"\s+\d{1,2}:\d{2}(:\d{2})?\s*([AaPp][Mm])?\s*[A-Z]{0,4}$", "", t)
    return re.sub(r"\s+[A-Z]{2,4}$", "", t).strip()


def _try(t: str, fmts) -> Optional[date]:
    for f in fmts:
        try:
            return datetime.strptime(t, f).date()
        except ValueError:
            continue
    return None


def _infer_order(samples: List[str]) -> Tuple[str, ...]:
    """
    Decide day-first vs month-first ONCE per file. If any value has a first
    component above 12 it must be day-first; if any has a second component
    above 12 it must be month-first. Conflict means the file is unreadable.
    """
    day_first = month_first = False
    for t in samples:
        m = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})$", t)
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        if a > 12:
            day_first = True
        if b > 12:
            month_first = True
    if day_first and month_first:
        raise ParseError(
            "date column mixes day-first and month-first values — cannot read "
            "it safely. Re-export with ISO (YYYY-MM-DD) dates.")
    if day_first:
        return _DAY_FIRST
    return _MONTH_FIRST          # Amazon US default


def parse_sales(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """
    Daily total revenue. Raises rather than silently dropping a row: a dropped
    day understates revenue, which understates incremental, which underpays.
    """
    if not rows:
        return []
    dkey, akey = _date_key(rows[0]), _amount_key(rows[0])
    if not dkey or not akey:
        raise ParseError(
            "sales export needs a recognisable date column and amount column. "
            f"Saw: {', '.join(sorted(_clean(k) for k in rows[0] if k))}")

    samples = [_strip_date(r.get(dkey, "")) for r in rows]
    order = _infer_order([s for s in samples if s])

    daily: Dict[date, float] = {}
    bad: List[str] = []
    for r in rows:
        t = _strip_date(r.get(dkey, ""))
        if not t:
            continue
        d = _try(t, _UNAMBIGUOUS) or _try(t, order)
        if d is None:
            bad.append(t)
            continue
        daily[d] = daily.get(d, 0.0) + money(r.get(akey), field=_clean(akey))
    if bad:
        uniq = sorted(set(bad))[:5]
        raise ParseError(
            f"{len(bad)} row(s) have an unreadable date, e.g. {uniq}. "
            f"Nothing was saved — a dropped day would understate revenue.")
    return [{"date": d.isoformat(), "sales": round(v, 2)} for d, v in sorted(daily.items())]


def sales_date_span(rows: List[Dict[str, Any]]) -> Tuple[str, str]:
    ds = sorted(r["date"] for r in rows)
    return (ds[0], ds[-1]) if ds else ("", "")


# ---------------------------------------------------------------- derived

def funnel(rec: Dict[str, Any]) -> Dict[str, Any]:
    """Rates are None, not zero, when the denominator is zero — a blank is honest."""
    c, d, a, p = rec["clicks"], rec["dpv"], rec["atc"], rec["purchases"]
    rate = lambda n, dn: (n / dn) if dn else None
    return {
        **rec,
        "click_to_dpv": rate(d, c),
        "dpv_to_atc": rate(a, d),
        "atc_to_purchase": rate(p, a),
        "cvr": rate(p, c),
        "aov": rate(rec["sales"], p),
        "rev_per_click": rate(rec["sales"], c),
    }


def incremental(total_sales: float, baseline: float, days: int,
                days_with_data: int = None,
                baseline_period_days: int = 30) -> Dict[str, Any]:
    """
    Incremental = revenue in the window, less the baseline scaled to the same
    number of days.

    Two things are reported rather than hidden:
      - baseline_set. At baseline 0 the formula returns the whole of revenue as
        'incremental', which would invoice a share of GROSS. The caller must
        refuse to show a commission when this is False.
      - understated_by. The baseline pro-rates across every calendar day in the
        range while revenue only covers days actually uploaded, so a missing day
        understates incremental by one day of baseline.
    """
    per_day = (baseline / baseline_period_days) if baseline_period_days else 0.0
    pro_rata = per_day * days
    inc = total_sales - pro_rata
    missing = 0 if days_with_data is None else max(0, days - days_with_data)
    return {
        "total_sales": round(total_sales, 2),
        "baseline_monthly": round(baseline, 2),
        "baseline_period_days": baseline_period_days,
        "baseline_per_day": round(per_day, 2),
        "baseline_pro_rata": round(pro_rata, 2),
        "baseline_set": baseline > 0,
        "incremental": round(inc, 2),
        "uplift_pct": (inc / pro_rata) if pro_rata else None,
        "days": days,
        "days_with_data": days_with_data,
        "missing_days": missing,
        "understated_by": round(missing * per_day, 2),
    }
