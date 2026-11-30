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

## Access

| Env var | Grants |
|---|---|
| `ADMIN_TOKEN` | upload and settings — `/admin?admin=…` |
| `AGENCY_TOKEN` | read only — `/hub?token=…` |

The read-only token cannot upload or change settings. Verified by test.

## Configuration

| Env var | Purpose |
|---|---|
| `ADMIN_TOKEN` | required |
| `AGENCY_TOKEN` | required |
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
