# Amazon Hub

An upload-driven dashboard for Amazon Seller Central reporting. Two tabs, both
driven by a date-range picker:

1. **Incremental revenue** — total revenue in the range, less a configured
   baseline pro-rated to the days in range
2. **Attribution performance** — per-ad-group funnel from Amazon Attribution,
   with a per-day breakdown

## Design

The service holds **no Amazon credentials and makes no outbound calls**. Exports
are downloaded by hand and uploaded here. It is an interim tool: once SP-API is
registered the same views are fed from the API instead.

`store.py` has no HTTP client at all, and a test asserts that. It is the only
module that writes, and it writes to local disk.

## Two services, not one

The hub runs as **two separate Render services from this one repo**, chosen by
`HUB_ROLE`.

| Role | What it is |
|---|---|
| `internal` | The full hub. Manual monthly revenue, attribution uploads stamped per agency, hand-set incremental credit per agency per month, and a publish action. |
| `agency` | A read-only box holding **nothing but the slices published to it** — one agency's own ad groups and the credit you set. |

The agency box has no revenue, no baseline, no commission rate and no other
agency's links. Those are not withheld by a permission check; they were never
written to its disk. It is also given **no `ADMIN_TOKEN`**, and every mutating
route returns 404 on that role, so a leaked internal admin token is inert
against it.

This matters commercially: you work with several agencies at once, and one
being able to see another's numbers — or your revenue — costs trust that is
hard to win back. A role flag inside a single service would put every agency
one bug away from each other.

### How a month reaches an agency

1. Upload the attribution export on the internal hub, picking which agency it
   belongs to. Every row is stamped at upload.
2. Type the month's revenue on **Manage** (or upload a sales export).
3. Set that agency's incremental credit for the month, by hand.
4. Press **Publish**. The internal hub POSTs that agency's slice to
   `AGENCY_BASE_URL/api/receive`, authorised by `PUBLISH_SECRET`.

The payload is checked against an allow-list before it leaves the process, and
a test asserts the exact set of keys — so adding a field to the internal store
cannot quietly start shipping it.

### Uploads are merged per agency, not per day

Several agencies report the same calendar day. A whole-day replace would delete
whichever uploaded first, silently, and you would only notice when their
published report came back empty. Re-uploading replaces **that agency's** rows
for the day and leaves the others alone.

## Access

| Env var | Role | Grants |
|---|---|---|
| `ADMIN_TOKEN` | internal | upload, settings, publish — `/admin?admin=…` |
| `AGENCY_TOKEN` | internal | your own team's read-only view — `/hub?token=…` |
| per-agency token | agency | that agency's own report — `/hub?token=…` |
| `PUBLISH_SECRET` | both | authorises internal → agency publishes |

Per-agency tokens are generated when you add an agency on **Manage** and are
readable there afterwards. They are never written to the audit log.

## Monthly revenue

Revenue can be typed per month instead of uploaded. A manual month **overrides**
any daily rows for that month rather than adding to them, and a part-month date
range is **pro-rated** from it — so a ten-day range inside a $3,000 month reports
$1,000, not $3,000.

## Configuration

| Env var | Purpose |
|---|---|
| `HUB_ROLE` | `internal` or `agency`. Defaults to `internal`. |
| `ADMIN_TOKEN` | required on internal; must NOT be set on agency |
| `AGENCY_TOKEN` | internal read-only view |
| `PUBLISH_SECRET` | shared by both services; authorises a publish |
| `AGENCY_BASE_URL` | internal only — where to publish to |
| `DATA_STORE_PATH` | where the JSON store lives; use a mounted disk in production |
| `DEFAULT_BASELINE_MONTHLY` | first-run baseline, editable in the UI afterwards |
| `DEFAULT_COMMISSION_PCT` | first-run commission rate, e.g. `0.2` |

No commercial figures are hardcoded. Everything comes from the environment or
is set in the UI, and uploaded data is written to the store path — never to the
repository.

## The three exports

File type is detected from the **CSV header, never the filename**, because
Amazon's filename carries the download date rather than the reporting period.

| Kind | Export | Treated as |
|---|---|---|
| `TAGS` | Attribution → Tags | Config. Ad group → tag id → destination ASIN. Upserted, so re-uploading is a no-op. |
| `ADGROUPS` | Attribution → Campaign/ad groups | Performance, per window. |
| `SALES` | any sales export with a date and an amount | Total revenue. |

### Day vs snapshot

The ad-group export carries **no per-row date** — it is a total for whatever
window was selected at download time, so the window is recorded on upload.

- **Single day** is stored in `daily[]` and is **summable**; a date range adds
  these up.
- **Snapshot** (any multi-day window) is stored separately and is **never summed
  with the dailies**, because a month-to-date file already contains every day
  inside it. Adding both would double-count the period. Snapshots appear on the
  Attribution tab for reconciliation only.

## Local run

```
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt
export ADMIN_TOKEN=... AGENCY_TOKEN=... DATA_STORE_PATH=/tmp/hub.json
./.venv/bin/uvicorn app:app --port 8799
```

## Tests

```
./.venv/bin/python -m pytest tests/ -q
```

Nine tests: header sniffing, tag-id and ASIN extraction, currency parsing, funnel
rates returning `None` rather than a false zero when a denominator is zero,
incremental going negative rather than being floored, and an AST check that
`store.py` imports nothing that can reach the network. All fixtures are invented.
