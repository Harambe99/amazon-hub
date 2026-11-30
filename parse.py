"""
Parsers for the Amazon exports that feed the hub.

Everything is detected from the CSV HEADER, never the filename. Amazon's filenames
carry a date but the shape of them has changed before, and AJ downloads by hand, so
a renamed file must still land in the right place.

Three kinds of file are understood:

  TAGS        Amazon Attribution -> Tags export.  CONFIG, not performance.
              Ad group -> attribution tag -> destination URL. Byte-identical between
              26 and 30 Nov, so it is upserted, never appended.

  ADGROUPS    Amazon Attribution -> Campaign/ad-group export.  PERFORMANCE.
              One row per ad group per reporting window.

  SALES       Any Amazon sales/transaction export carrying a date and an amount.
              Used for TOTAL revenue, which is what incremental is measured against.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------- helpers

def _clean(s: Optional[str]) -> str:
    return (s or "").replace("﻿", "").replace("\t", "").strip().strip('"')


def money(s: Any) -> float:
    """'$1,234.56' -> 1234.56. Blank, '-' and '--' are zero, never an error."""
    if s is None:
        return 0.0
    t = re.sub(r"[^0-9.\-]", "", str(s))
    if t in ("", "-", ".", "--"):
        return 0.0
    try:
        return float(t)
    except ValueError:
        return 0.0


def num(s: Any) -> int:
    return int(round(money(s)))


def sniff(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """Return (kind, rows). kind is TAGS | ADGROUPS | SALES | UNKNOWN."""
    text = text.lstrip("﻿")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        return "UNKNOWN", []
    head = {_clean(h).lower() for h in rows[0].keys()}

    if "attribution tags" in head and "ad group" in head:
        return "TAGS", rows
    if "ad group" in head and ("total purchases" in head or "click-throughs" in head):
        return "ADGROUPS", rows
    # Sales exports vary a lot between report types; require a date and an amount.
    has_date = any(k in head for k in
                   ("date", "date/time", "purchase-date", "order date", "posted date"))
    has_amt = any(k in head for k in
                  ("amount", "total", "product sales", "ordered product sales",
                   "item-price", "sales"))
    if has_date and has_amt:
        return "SALES", rows
    return "UNKNOWN", rows


# ---------------------------------------------------------------- tags

TAG_ID = re.compile(r"maas_adg_([0-9A-Fa-f]+)_")
ASIN = re.compile(r"/dp/([A-Z0-9]{10})")


def parse_tags(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """Ad group -> tag id -> destination ASIN. Config; upserted on the ad group."""
    out = []
    for r in rows:
        g = {_clean(k).lower(): _clean(v) for k, v in r.items()}
        adgroup = g.get("ad group", "")
        if not adgroup:
            continue
        tag_url = g.get("attribution tags", "")
        dest = g.get("click-through url", "")
        m = TAG_ID.search(tag_url)
        a = ASIN.search(dest) or ASIN.search(tag_url)
        out.append({
            "adgroup": adgroup,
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
    """One row per ad group. Funnel counts plus attributed sales and the referral bonus."""
    out = []
    for r in rows:
        g = {_clean(k).lower(): _clean(v) for k, v in r.items()}
        adgroup = g.get("ad group", "")
        if not adgroup:
            continue
        out.append({
            "adgroup": adgroup,
            "channel": g.get("channel", ""),
            "publisher": g.get("publisher", ""),
            "clicks": num(g.get("click-throughs")),
            "dpv": num(g.get("total dpv")),
            "atc": num(g.get("total atc")),
            "purchases": num(g.get("total purchases")),
            "sales": money(g.get("total product sales")),
            "brb": money(g.get("brand referral bonus")),
        })
    return out


# ---------------------------------------------------------------- sales

DATE_KEYS = ("date", "date/time", "purchase-date", "order date", "posted date")
AMT_KEYS = ("ordered product sales", "product sales", "amount", "total",
            "item-price", "sales")
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%b %d, %Y", "%Y/%m/%d",
                "%m/%d/%y", "%Y-%m-%dT%H:%M:%S")


def _parse_date(v: str) -> Optional[date]:
    t = _clean(v)
    if not t:
        return None
    t = re.split(r"[T ]", t)[0] if re.match(r"^\d{4}-\d{2}-\d{2}", t) else t
    t = re.sub(r"\s+[A-Z]{2,4}$", "", t)          # strip a trailing timezone
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(t.strip(), f).date()
        except ValueError:
            continue
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def parse_sales(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """Daily total revenue. Shape-tolerant: finds whichever date and amount columns exist."""
    if not rows:
        return []
    keys = {_clean(k).lower(): _clean(k) for k in rows[0].keys()}
    dkey = next((keys[k] for k in DATE_KEYS if k in keys), None)
    akey = next((keys[k] for k in AMT_KEYS if k in keys), None)
    if not dkey or not akey:
        return []
    daily: Dict[date, float] = {}
    for r in rows:
        d = _parse_date(r.get(dkey, ""))
        if not d:
            continue
        daily[d] = daily.get(d, 0.0) + money(r.get(akey))
    return [{"date": d.isoformat(), "sales": round(v, 2)} for d, v in sorted(daily.items())]


# ---------------------------------------------------------------- derived

def funnel(rec: Dict[str, Any]) -> Dict[str, Any]:
    """Rates are None, not zero, when the denominator is zero — a blank reads honestly."""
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
                baseline_period_days: int = 30) -> Dict[str, Any]:
    """
    Incremental = actual revenue in the window, less the baseline scaled to the
    same number of days. A negative result is reported as negative, never floored
    at zero — pretending a shortfall is zero is how an agency gets paid for nothing.
    """
    pro_rata = baseline * (days / baseline_period_days) if baseline_period_days else 0.0
    inc = total_sales - pro_rata
    return {
        "total_sales": round(total_sales, 2),
        "baseline_monthly": round(baseline, 2),
        "baseline_pro_rata": round(pro_rata, 2),
        "incremental": round(inc, 2),
        "uplift_pct": (inc / pro_rata) if pro_rata else None,
        "days": days,
    }
