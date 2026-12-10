"""
The internal/agency split. These tests exist because the whole point of two
services is that an agency cannot reach internal numbers — if that stops being
true the product is worse than useless, it is a breach of trust with a client.

Each test reloads store and app under a chosen HUB_ROLE, because the role is
read once at import.
"""
import importlib
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def boot(role, store_path, **env):
    os.environ["HUB_ROLE"] = role
    os.environ["DATA_STORE_PATH"] = str(store_path)
    os.environ.setdefault("ADMIN_TOKEN", "adm-" + "0" * 24)
    os.environ.setdefault("AGENCY_TOKEN", "view-" + "0" * 24)
    for k, v in env.items():
        os.environ[k] = v
    import store
    importlib.reload(store)
    import parse
    importlib.reload(parse)
    import ui
    importlib.reload(ui)
    import app
    importlib.reload(app)
    return store, app


@pytest.fixture(autouse=True)
def _clean_env():
    keep = {k: os.environ.get(k) for k in
            ("HUB_ROLE", "DATA_STORE_PATH", "DEFAULT_BASELINE_MONTHLY",
             "DEFAULT_COMMISSION_PCT", "RESET_SECRET", "UPLOAD_TOKEN")}
    yield
    for k, v in keep.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def test_agency_box_never_seeds_baseline_or_commission(tmp_path):
    """
    Seeding DEFAULT_BASELINE on an agency box would write the brand's
    commercial terms onto the disk the agency's own report is served from.
    """
    store, _ = boot("agency", tmp_path / "ag.json",
                    DEFAULT_BASELINE_MONTHLY="4300",
                    DEFAULT_COMMISSION_PCT="0.25")
    d = store.load()
    assert "baseline_monthly" not in d["settings"]
    assert "commission_pct" not in d["settings"]
    assert sorted(d) == ["agency", "audit", "periods", "settings"]


def test_internal_box_does_seed_them(tmp_path):
    store, _ = boot("internal", tmp_path / "int.json",
                    DEFAULT_BASELINE_MONTHLY="4300",
                    DEFAULT_COMMISSION_PCT="0.25")
    d = store.load()
    assert d["settings"]["baseline_monthly"] == 4300
    assert d["settings"]["commission_pct"] == 0.25


def test_mutating_routes_are_absent_on_an_agency_box(tmp_path):
    """Not merely forbidden — 404, so a leaked internal admin token is inert."""
    from fastapi.testclient import TestClient
    _, app = boot("agency", tmp_path / "ag.json")
    c = TestClient(app.app)
    adm = os.environ["ADMIN_TOKEN"]
    for path, data in [("/api/month", {"admin": adm, "month": "2026-11",
                                       "revenue": "1"}),
                       ("/api/agency", {"admin": adm, "name": "X"}),
                       ("/api/credit", {"admin": adm, "month": "2026-11",
                                        "agency": "x", "amount": "1"}),
                       ("/api/publish", {"admin": adm, "agency": "x",
                                         "month": "2026-11"}),
                       ("/api/settings", {"admin": adm, "baseline_monthly": "1"}),
                       ("/api/delete", {"admin": adm, "day": "2026-11-01"})]:
        assert c.post(path, data=data).status_code == 404, path
    assert c.get("/admin", params={"admin": adm}).status_code == 404


def test_day_upload_replaces_only_that_agency(tmp_path):
    """
    Two agencies report the same day. A whole-day replace used to delete
    whichever uploaded first, and the loss only showed when their published
    report came back empty.
    """
    store, _ = boot("internal", tmp_path / "int.json")
    a = [{"adgroup": "scaleX1", "key": "scaleX1", "clicks": 10, "sales": 100.0}]
    b = [{"adgroup": "betaLink", "key": "betaLink", "clicks": 5, "sales": 50.0}]
    store.tag_rows(a, "scalex")
    store.tag_rows(b, "agency-b")
    store.put_daily("2026-11-15", a, agency="scalex")
    store.put_daily("2026-11-15", b, agency="agency-b")
    held = store.load()["daily"]["2026-11-15"]
    assert {r["adgroup"] for r in held} == {"scaleX1", "betaLink"}

    a2 = [{"adgroup": "scaleX1", "key": "scaleX1", "clicks": 99, "sales": 999.0}]
    store.tag_rows(a2, "scalex")
    _, existed = store.put_daily("2026-11-15", a2, agency="scalex")
    assert existed is True
    held = store.load()["daily"]["2026-11-15"]
    assert {r["adgroup"] for r in held} == {"scaleX1", "betaLink"}
    assert [r for r in held if r["adgroup"] == "scaleX1"][0]["clicks"] == 99
    assert [r for r in held if r["adgroup"] == "betaLink"][0]["clicks"] == 5


def test_adgroups_in_range_filters_by_agency_at_the_data_layer(tmp_path):
    store, _ = boot("internal", tmp_path / "int.json")
    rows = [{"adgroup": "scaleX1", "key": "scaleX1", "clicks": 10, "sales": 100.0,
             "agency": "scalex"},
            {"adgroup": "betaLink", "key": "betaLink", "clicks": 5, "sales": 50.0,
             "agency": "agency-b"}]
    store.put_daily("2026-11-15", rows)
    d = store.load()
    mine, _ = store.adgroups_in_range(d, "2026-11-01", "2026-11-30", agency="scalex")
    assert [r["adgroup"] for r in mine] == ["scaleX1"]
    theirs, _ = store.adgroups_in_range(d, "2026-11-01", "2026-11-30",
                                        agency="agency-b")
    assert [r["adgroup"] for r in theirs] == ["betaLink"]
    both, _ = store.adgroups_in_range(d, "2026-11-01", "2026-11-30")
    assert len(both) == 2


def test_manual_month_is_pro_rated_not_claimed_whole(tmp_path):
    """A 10-day slice of a manual month must not report the whole month."""
    store, _ = boot("internal", tmp_path / "int.json")
    store.set_month_revenue("2026-11", 3000.0)
    d = store.load()
    full, months, days, basis = store.revenue_for_range(d, "2026-11-01", "2026-11-30")
    assert full == 3000.0 and months == ["2026-11"] and basis == "manual"
    part, _, _, _ = store.revenue_for_range(d, "2026-11-01", "2026-11-10")
    assert part == 1000.0


def test_manual_month_overrides_daily_rows_rather_than_adding(tmp_path):
    store, _ = boot("internal", tmp_path / "int.json")
    store.put_sales([{"date": "2026-11-01", "sales": 500.0},
                     {"date": "2026-11-02", "sales": 500.0}])
    d = store.load()
    before, _, _, basis = store.revenue_for_range(d, "2026-11-01", "2026-11-02")
    assert before == 1000.0 and basis == "daily"
    store.set_month_revenue("2026-11", 3000.0)
    d = store.load()
    after, _, _, basis = store.revenue_for_range(d, "2026-11-01", "2026-11-02")
    assert basis == "manual"
    assert after == pytest.approx(3000.0 * 2 / 30)      # not 1000 + anything


def test_publish_payload_carries_nothing_but_the_allow_list(tmp_path, monkeypatch):
    """
    The agency box is only as private as the payload. Assert on the exact set
    of keys, so adding a field to the internal store cannot quietly ship it.
    """
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      AGENCY_BASE_URL="http://agency.invalid",
                      PUBLISH_SECRET="pub-" + "0" * 24,
                      DEFAULT_BASELINE_MONTHLY="4300")
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    slug = c.post("/api/agency", data={"admin": adm, "name": "ScaleX"}).json()["slug"]
    rows = [{"adgroup": "scaleX1", "key": "scaleX1", "clicks": 10, "dpv": 4,
             "atc": 2, "purchases": 1, "sales": 100.0, "brb": 5.0,
             "agency": slug},
            {"adgroup": "betaLink", "key": "betaLink", "clicks": 7, "dpv": 3,
             "atc": 1, "purchases": 1, "sales": 70.0, "brb": 0.0,
             "agency": "someone-else"}]
    store.put_daily("2026-11-15", rows)
    store.set_month_revenue("2026-11", 21235.19)
    c.post("/api/credit", data={"admin": adm, "month": "2026-11",
                                "agency": slug, "amount": "1500"})

    sent = {}

    class FakeResp:
        status = 200

        def read(self, n=0):
            return b'{"ok":true}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=0):
        sent["url"] = req.full_url
        sent["body"] = json.loads(req.data.decode())
        return FakeResp()

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = c.post("/api/publish", data={"admin": adm, "agency": slug,
                                     "month": "2026-11"})
    assert r.status_code == 200, r.text

    body = sent["body"]
    assert set(body) == {"agency", "month", "credited_incremental", "rows",
                         "totals", "days", "days_with_data", "published_at"}
    # The per-day detail must be scoped exactly like the aggregated rows.
    for day, rows_ in body["days"].items():
        assert all(r["adgroup"] == "scaleX1" for r in rows_), day
    blob = json.dumps(body)
    assert "21235" not in blob          # revenue stays home
    assert "4300" not in blob           # so does the baseline
    assert "betaLink" not in blob       # and so does the other agency
    assert "someone-else" not in blob
    assert [x["adgroup"] for x in body["rows"]] == ["scaleX1"]
    # Incremental is derived from revenue and is withheld until the month is
    # explicitly released, even with an override already set.
    assert body["credited_incremental"] is None

    c.post("/api/release", data={"admin": adm, "month": "2026-11",
                                 "agency": slug, "on": "1"})
    c.post("/api/publish", data={"admin": adm, "agency": slug,
                                 "month": "2026-11"})
    assert sent["body"]["credited_incremental"] == 1500.0
    # Releasing must not start leaking revenue or the baseline either.
    blob2 = json.dumps(sent["body"])
    assert "21235" not in blob2 and "4300" not in blob2


def test_agency_token_is_not_accepted_by_the_internal_box(tmp_path):
    from fastapi.testclient import TestClient
    _, app = boot("internal", tmp_path / "int.json")
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    tok = c.post("/api/agency", data={"admin": adm, "name": "ScaleX"}).json()["token"]
    assert c.get("/hub", params={"token": tok}).status_code == 401
    assert c.get("/api/data", params={"token": tok}).status_code == 401


def test_receive_refuses_a_slice_for_a_different_agency(tmp_path):
    """One box, one agency. A misdirected publish must not overwrite it."""
    from fastapi.testclient import TestClient
    store, app = boot("agency", tmp_path / "ag.json",
                      PUBLISH_SECRET="pub-" + "0" * 24)
    c = TestClient(app.app)
    h = {"X-Publish-Secret": os.environ["PUBLISH_SECRET"]}
    ok = c.post("/api/receive", headers=h, json={
        "agency": {"slug": "scalex", "name": "ScaleX"}, "month": "2026-11",
        "rows": [], "totals": {}, "credited_incremental": 10})
    assert ok.status_code == 200
    bad = c.post("/api/receive", headers=h, json={
        "agency": {"slug": "agency-b", "name": "B"}, "month": "2026-11",
        "rows": [], "totals": {}})
    assert bad.status_code == 409
    assert store.load()["agency"]["slug"] == "scalex"


def test_receive_requires_the_publish_secret(tmp_path):
    from fastapi.testclient import TestClient
    _, app = boot("agency", tmp_path / "ag.json",
                  PUBLISH_SECRET="pub-" + "0" * 24)
    c = TestClient(app.app)
    body = {"agency": {"slug": "scalex"}, "month": "2026-11"}
    assert c.post("/api/receive", json=body).status_code == 401
    assert c.post("/api/receive", headers={"X-Publish-Secret": "wrong"},
                  json=body).status_code == 401


def test_reset_refuses_without_the_literal_confirm_word(tmp_path):
    """An irreversible wipe must not be one stray request away."""
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      RESET_SECRET="rs-" + "0" * 24)
    adm = os.environ["ADMIN_TOKEN"]
    sec = os.environ["RESET_SECRET"]
    c = TestClient(app.app)
    store.set_month_revenue("2026-11", 21235.19)
    for bad in ("", "yes", "wipe", "WIP", "WIPEE", "true", "1"):
        r = c.post("/api/reset", data={"admin": adm, "secret": sec,
                                       "confirm": bad})
        assert r.status_code == 400, bad
    assert store.load()["months"]          # still there
    # Surrounding whitespace is tolerated: a copy-pasted space is not a reason
    # to refuse a wipe the operator clearly meant.
    assert c.post("/api/reset",
                  data={"admin": adm, "secret": sec,
                        "confirm": "  WIPE  "}).status_code == 200


def test_reset_clears_data_but_keeps_agencies_and_their_tokens(tmp_path):
    """
    Deleting an agency mints a new token next time, silently breaking the link
    already in their hands. A data wipe must not do that by accident.
    """
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      RESET_SECRET="rs-" + "0" * 24)
    adm = os.environ["ADMIN_TOKEN"]
    sec = os.environ["RESET_SECRET"]
    c = TestClient(app.app)
    tok = c.post("/api/agency", data={"admin": adm, "name": "ScaleX"}).json()["token"]
    store.upsert_tags([{"adgroup": "g1", "tag_id": "T", "asin": "B0X",
                        "dest_url": "", "channel": "", "publisher": ""}])
    store.put_daily("2026-11-30", [{"adgroup": "g1", "key": "g1", "clicks": 1,
                                    "sales": 1.0, "agency": "scalex"}])
    store.set_month_revenue("2026-11", 21235.19)
    store.set_credit("2026-11", "scalex", 500.0)

    r = c.post("/api/reset", data={"admin": adm, "secret": sec,
                                   "confirm": "WIPE"})
    assert r.status_code == 200, r.text
    d = store.load()
    assert d["tags"] == [] and d["daily"] == {} and d["months"] == {}
    assert d["credits"] == {} and d["uploads"] == []
    assert list(d["agencies"]) == ["scalex"]
    assert d["agencies"]["scalex"]["token"] == tok      # link still works
    assert d["settings"]["baseline_monthly"] is not None


def test_reset_can_be_told_to_drop_agencies_too(tmp_path):
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      RESET_SECRET="rs-" + "0" * 24)
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    c.post("/api/agency", data={"admin": adm, "name": "ScaleX"})
    c.post("/api/reset", data={"admin": adm, "secret": os.environ["RESET_SECRET"],
                               "confirm": "WIPE", "keep_agencies": "0"})
    assert store.load()["agencies"] == {}


def test_agency_box_revoke_needs_the_publish_secret(tmp_path):
    from fastapi.testclient import TestClient
    store, app = boot("agency", tmp_path / "ag.json",
                      PUBLISH_SECRET="pub-" + "0" * 24)
    c = TestClient(app.app)
    h = {"X-Publish-Secret": os.environ["PUBLISH_SECRET"]}
    c.post("/api/receive", headers=h, json={
        "agency": {"slug": "scalex", "name": "ScaleX"}, "month": "2026-11",
        "rows": [], "totals": {}})
    assert c.post("/api/revoke", json={"month": "2026-11"}).status_code == 401
    assert store.load()["periods"]                     # untouched
    r = c.post("/api/revoke", headers=h, json={"month": "2026-11"})
    assert r.status_code == 200 and r.json()["dropped"] == 1
    assert store.load()["periods"] == {}


def test_reset_is_absent_on_an_agency_box(tmp_path):
    from fastapi.testclient import TestClient
    _, app = boot("agency", tmp_path / "ag.json")
    c = TestClient(app.app)
    assert c.post("/api/reset", data={"admin": os.environ["ADMIN_TOKEN"],
                                      "confirm": "WIPE"}).status_code == 404


def test_upload_token_can_upload_and_nothing_else(tmp_path):
    """
    This token is handed to an automation. If it could also publish or wipe,
    a confused bot could show a client wrong numbers or empty the store.
    """
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      UPLOAD_TOKEN="up-" + "0" * 24,
                      AGENCY_BASE_URL="http://agency.invalid",
                      PUBLISH_SECRET="pub-" + "0" * 24)
    adm = os.environ["ADMIN_TOKEN"]
    up = os.environ["UPLOAD_TOKEN"]
    c = TestClient(app.app)
    c.post("/api/agency", data={"admin": adm, "name": "ScaleX"})

    csv = ('"Ad group","Channel","Publisher","Click-throughs","Total DPV",'
           '"Total ATC","Total purchases","Total product sales",'
           '"Brand Referral Bonus"\n'
           'scaleX1,Social,Facebook,10,4,2,1,"$100.00","$5.00"\n')

    # It can upload.
    r = c.post("/api/upload", data={"admin": up, "day": "2026-11-15",
                                    "agency": "scalex"},
               files={"file": ("a.csv", csv, "text/csv")})
    assert r.status_code == 200, r.text
    assert store.load()["daily"]["2026-11-15"]

    # It can read only the upload context, and that context carries no money.
    ctx = c.get("/api/upload-context", params={"token": up})
    assert ctx.status_code == 200
    body = ctx.json()
    assert body["scope"] == "upload-only"
    blob = json.dumps(body)
    for leak in ("baseline", "commission", "revenue", "credit"):
        assert leak not in blob.lower(), leak

    # It can do nothing else.
    for path, data in [("/api/settings", {"admin": up, "baseline_monthly": "99"}),
                       ("/api/month", {"admin": up, "month": "2026-11",
                                       "revenue": "1"}),
                       ("/api/agency", {"admin": up, "name": "Sneaky"}),
                       ("/api/credit", {"admin": up, "month": "2026-11",
                                        "agency": "scalex", "amount": "1"}),
                       ("/api/publish", {"admin": up, "agency": "scalex",
                                         "month": "2026-11"}),
                       ("/api/unpublish", {"admin": up, "agency": "scalex"}),
                       ("/api/reset", {"admin": up, "confirm": "WIPE"}),
                       ("/api/delete", {"admin": up, "day": "2026-11-15"})]:
        assert c.post(path, data=data).status_code == 401, path

    # And it cannot read the full dashboard.
    assert c.get("/api/data", params={"token": up}).status_code == 401
    assert c.get("/admin", params={"admin": up}).status_code == 401
    # The wipe it was refused really did not happen.
    assert store.load()["daily"]["2026-11-15"]
    assert store.load()["settings"]["baseline_monthly"] != 99


def test_upload_page_needs_a_valid_token(tmp_path):
    from fastapi.testclient import TestClient
    _, app = boot("internal", tmp_path / "int.json", UPLOAD_TOKEN="up-" + "0" * 24)
    c = TestClient(app.app)
    assert c.get("/upload").status_code == 401
    assert c.get("/upload", params={"token": "nope"}).status_code == 401
    assert c.get("/upload",
                 params={"token": os.environ["UPLOAD_TOKEN"]}).status_code == 200
    # Admin may use it too.
    assert c.get("/upload",
                 params={"token": os.environ["ADMIN_TOKEN"]}).status_code == 200


def test_upload_page_is_absent_on_an_agency_box(tmp_path):
    from fastapi.testclient import TestClient
    _, app = boot("agency", tmp_path / "ag.json", UPLOAD_TOKEN="up-" + "0" * 24)
    c = TestClient(app.app)
    assert c.get("/upload",
                 params={"token": os.environ["UPLOAD_TOKEN"]}).status_code == 404


def test_wipe_needs_the_reset_secret_not_just_the_admin_token(tmp_path):
    """
    The admin link gets pasted into browsers, chats and bookmarks. Holding it
    must not be enough to empty the store.
    """
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      RESET_SECRET="rs-" + "0" * 24)
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    store.set_month_revenue("2026-11", 21235.19)

    assert c.post("/api/reset", data={"admin": adm,
                                      "confirm": "WIPE"}).status_code == 401
    assert c.post("/api/reset", data={"admin": adm, "secret": "wrong",
                                      "confirm": "WIPE"}).status_code == 401
    assert c.post("/api/reset", data={"admin": adm, "secret": adm,
                                      "confirm": "WIPE"}).status_code == 401
    assert store.load()["months"]                 # nothing was removed

    ok = c.post("/api/reset", data={"admin": adm,
                                    "secret": os.environ["RESET_SECRET"],
                                    "confirm": "WIPE"})
    assert ok.status_code == 200
    assert store.load()["months"] == {}


def test_wipe_is_disabled_when_no_reset_secret_is_configured(tmp_path):
    """Fail closed: an unset secret disables the wipe rather than opening it."""
    from fastapi.testclient import TestClient
    os.environ.pop("RESET_SECRET", None)
    store, app = boot("internal", tmp_path / "int.json")
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    store.set_month_revenue("2026-11", 1.0)
    r = c.post("/api/reset", data={"admin": adm, "secret": "anything",
                                   "confirm": "WIPE"})
    assert r.status_code == 503
    assert store.load()["months"]


def test_no_wipe_control_exists_anywhere_in_the_ui(tmp_path):
    """If it is not in the page, a browser agent cannot stumble into it."""
    import ui as _ui
    for html in (_ui.page("t", True, role="internal"),
                 _ui.page("t", False, role="agency"),
                 _ui.upload_page("t")):
        low = html.lower()
        assert "/api/reset" not in low
        assert "confirm=wipe" not in low.replace('"', "").replace(" ", "")


def test_upload_page_states_that_it_takes_sales_exports(tmp_path):
    """
    An automation reported 'your upload page only takes the Attribution files'.
    It was wrong about the server but right about the page: the only visible
    controls were Agency and Day. The page must say what it accepts.
    """
    import ui as _ui
    html = _ui.upload_page("t")
    low = html.lower()
    assert "sales" in low and "seller central" in low
    assert "attribution" in low
    # And it must tell the reader when Agency/Day do not apply.
    assert "not used" in low


def test_sales_export_uploads_with_no_agency_and_no_day(tmp_path):
    """The agency requirement applies to ad-group files only."""
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      UPLOAD_TOKEN="up-" + "0" * 24)
    c = TestClient(app.app)
    up = os.environ["UPLOAD_TOKEN"]
    csv = "Date,Ordered product sales\n2026-12-01,412.50\n2026-12-02,388.10\n"
    r = c.post("/api/upload", data={"admin": up},
               files={"file": ("sales.csv", csv, "text/csv")})
    assert r.status_code == 200, r.text
    assert store.load()["sales"] == {"2026-12-01": 412.5, "2026-12-02": 388.1}

    # An ad-group file still demands one.
    ag = ('"Ad group","Channel","Publisher","Click-throughs","Total DPV",'
          '"Total ATC","Total purchases","Total product sales",'
          '"Brand Referral Bonus"\nscaleX1,Social,FB,1,1,0,0,"$0.00","$0.00"\n')
    bad = c.post("/api/upload", data={"admin": up, "day": "2026-12-01"},
                 files={"file": ("ag.csv", ag, "text/csv")})
    assert bad.status_code == 400
    assert "agency" in bad.json()["detail"].lower()


def test_credit_is_computed_over_only_the_released_days(tmp_path):
    """
    Two agencies, one pool of incremental. Each is credited its share of the
    days released to it — not of the whole month — so an agency that started
    mid-month is not measured against weeks it had nothing to do with.
    """
    store, app = boot("internal", tmp_path / "int.json",
                      DEFAULT_BASELINE_MONTHLY="3000")
    store.put_agency("ScaleX", "t" * 30, "scalex")
    store.put_agency("Agency B", "u" * 30, "agency-b")
    # Ten days of revenue, $400 each.
    for i in range(1, 11):
        store.put_sales([{"date": f"2026-11-{i:02d}", "sales": 400.0}])
    # Both drove sales on those days, ScaleX 3:1.
    for i in range(1, 11):
        store.put_daily(f"2026-11-{i:02d}", [
            {"adgroup": "sx", "key": "sx", "sales": 300.0, "agency": "scalex"},
            {"adgroup": "bb", "key": "bb", "sales": 100.0, "agency": "agency-b"}])

    days = [f"2026-11-{i:02d}" for i in range(1, 11)]
    store.set_released_days("scalex", days, True)
    store.set_released_days("agency-b", days, True)

    d = store.load()
    sx = app.auto_credit(d, "2026-11", "scalex")
    bb = app.auto_credit(d, "2026-11", "agency-b")
    assert sx["revenue"] == pytest.approx(4000.0)
    # Baseline is pro-rated to the ten released days, not charged in full.
    assert sx["incremental"] == pytest.approx(4000.0 - 3000.0 * 10 / 30)
    assert sx["share"] == pytest.approx(0.75)
    assert sx["amount"] + bb["amount"] == pytest.approx(sx["incremental"])


def test_releasing_fewer_days_credits_less(tmp_path):
    """The whole point of day-level release: it must actually change the sum."""
    store, app = boot("internal", tmp_path / "int.json",
                      DEFAULT_BASELINE_MONTHLY="0")
    store.put_agency("ScaleX", "t" * 30, "scalex")
    for i in range(1, 11):
        store.put_sales([{"date": f"2026-11-{i:02d}", "sales": 400.0}])
        store.put_daily(f"2026-11-{i:02d}", [
            {"adgroup": "sx", "key": "sx", "sales": 400.0, "agency": "scalex"}])
    store.set_setting("baseline_monthly", 300.0)

    store.set_released_days("scalex", [f"2026-11-{i:02d}" for i in range(1, 11)], True)
    full = app.auto_credit(store.load(), "2026-11", "scalex")["amount"]
    store.set_released_days("scalex", [f"2026-11-{i:02d}" for i in range(6, 11)], False)
    half = app.auto_credit(store.load(), "2026-11", "scalex")["amount"]
    assert half < full
    assert half == pytest.approx(5 * 400.0 - 300.0 * 5 / 30)


def test_nothing_is_credited_until_a_day_is_released(tmp_path):
    store, app = boot("internal", tmp_path / "int.json",
                      DEFAULT_BASELINE_MONTHLY="100")
    store.put_agency("ScaleX", "t" * 30, "scalex")
    store.put_sales([{"date": "2026-11-01", "sales": 5000.0}])
    store.put_daily("2026-11-01", [{"adgroup": "sx", "key": "sx",
                                    "sales": 5000.0, "agency": "scalex"}])
    assert app.auto_credit(store.load(), "2026-11", "scalex")["amount"] is None
    store.set_released_days("scalex", ["2026-11-01"], True)
    assert app.auto_credit(store.load(), "2026-11", "scalex")["amount"] is not None


def test_computed_credit_is_none_when_it_cannot_honestly_be_known(tmp_path):
    """No baseline, or no uplift, must produce null rather than a number."""
    store, app = boot("internal", tmp_path / "int.json",
                      DEFAULT_BASELINE_MONTHLY="0")
    store.put_agency("ScaleX", "t" * 30, "scalex")
    store.put_daily("2026-11-15", [{"adgroup": "sx", "key": "sx", "clicks": 1,
                                    "sales": 500.0, "agency": "scalex"}])
    # No baseline set at all.
    assert app.auto_credit(store.load(), "2026-11", "scalex")["amount"] is None
    # Baseline set, but revenue below it -> no uplift to share out.
    store.set_setting("baseline_monthly", 9000.0)
    store.set_month_revenue("2026-11", 1000.0)
    assert app.auto_credit(store.load(), "2026-11", "scalex")["amount"] is None


def test_publish_with_no_month_pushes_every_month_that_has_rows(tmp_path, monkeypatch):
    """One click should sync everything, so attribution matches 1:1."""
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      AGENCY_BASE_URL="http://agency.invalid",
                      PUBLISH_SECRET="pub-" + "0" * 24)
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    c.post("/api/agency", data={"admin": adm, "name": "ScaleX"})
    for day in ("2026-11-15", "2026-12-01", "2026-12-07"):
        store.put_daily(day, [{"adgroup": "sx", "key": "sx", "clicks": 1,
                               "sales": 10.0, "agency": "scalex"}])
    seen = []

    class R:
        status = 200

        def read(self, n=0):
            return b"{}"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=0: (
                            seen.append(json.loads(req.data.decode())["month"]), R())[1])
    r = c.post("/api/publish", data={"admin": adm, "agency": "scalex"})
    assert r.status_code == 200, r.text
    assert seen == ["2026-11", "2026-12"]
    assert r.json()["published"] == ["2026-11", "2026-12"]
    assert r.json()["held"] == ["2026-11", "2026-12"]


def test_attribution_autopublishes_on_upload_but_revenue_does_not(tmp_path, monkeypatch):
    """
    Attribution is the agency's own traffic and should reach them without a
    button. Revenue is yours and must not leave until a day is released.
    """
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      AGENCY_BASE_URL="http://agency.invalid",
                      PUBLISH_SECRET="pub-" + "0" * 24,
                      DEFAULT_BASELINE_MONTHLY="100")
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    c.post("/api/agency", data={"admin": adm, "name": "ScaleX"})
    store.put_sales([{"date": "2026-11-15", "sales": 9000.0}])

    sent = []

    class R:
        status = 200

        def read(self, n=0):
            return b"{}"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=0: (
                            sent.append(json.loads(req.data.decode())), R())[1])

    csv = ('"Ad group","Channel","Publisher","Click-throughs","Total DPV",'
           '"Total ATC","Total purchases","Total product sales",'
           '"Brand Referral Bonus"\n'
           'scaleX1,Social,FB,10,4,2,1,"$9,000.00","$0.00"\n')

    # Off by default: an upload pushes nothing.
    c.post("/api/upload", data={"admin": adm, "day": "2026-11-15",
                                "agency": "scalex"},
           files={"file": ("a.csv", csv, "text/csv")})
    assert sent == []

    c.post("/api/autopublish", data={"admin": adm, "agency": "scalex", "on": "1"})
    r = c.post("/api/upload", data={"admin": adm, "day": "2026-11-15",
                                    "agency": "scalex"},
               files={"file": ("a.csv", csv, "text/csv")})
    assert r.status_code == 200
    assert len(sent) == 1, "attribution should have gone automatically"
    assert sent[0]["totals"]["sales"] == 9000.0
    # ...but revenue has not been released, so no credit went with it.
    assert sent[0]["credited_incremental"] is None

    c.post("/api/release", data={"admin": adm, "agency": "scalex",
                                 "days": "2026-11-15", "on": "1"})
    c.post("/api/upload", data={"admin": adm, "day": "2026-11-15",
                                "agency": "scalex"},
           files={"file": ("a.csv", csv, "text/csv")})
    assert sent[-1]["credited_incremental"] is not None


def test_a_failed_autopublish_never_fails_the_upload(tmp_path, monkeypatch):
    """The data is stored either way; losing the push must not lose the day."""
    from fastapi.testclient import TestClient
    store, app = boot("internal", tmp_path / "int.json",
                      AGENCY_BASE_URL="http://agency.invalid",
                      PUBLISH_SECRET="pub-" + "0" * 24)
    adm = os.environ["ADMIN_TOKEN"]
    c = TestClient(app.app)
    c.post("/api/agency", data={"admin": adm, "name": "ScaleX"})
    c.post("/api/autopublish", data={"admin": adm, "agency": "scalex", "on": "1"})

    def boom(req, timeout=0):
        raise OSError("the agency box is down")

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    csv = ('"Ad group","Channel","Publisher","Click-throughs","Total DPV",'
           '"Total ATC","Total purchases","Total product sales",'
           '"Brand Referral Bonus"\n'
           'scaleX1,Social,FB,10,4,2,1,"$10.00","$0.00"\n')
    r = c.post("/api/upload", data={"admin": adm, "day": "2026-11-15",
                                    "agency": "scalex"},
               files={"file": ("a.csv", csv, "text/csv")})
    assert r.status_code == 200, "upload must survive a failed push"
    assert store.load()["daily"]["2026-11-15"], "the day must still be stored"
    assert "FAILED" in (r.json().get("autopublish") or ""), "and must say so"


def test_old_month_level_releases_are_migrated_not_dropped(tmp_path):
    """
    `released` changed shape from {month:{slug:bool}} to {slug:[days]}. Both
    are dicts, so the schema check waves the old one through and the new
    reader finds nothing — an agency's releases would vanish silently.
    """
    import json as _json
    path = tmp_path / "old.json"
    _json.dump({"released": {"2026-11": {"scalex": True, "agency-b": False}}},
               open(path, "w"))
    store, _ = boot("internal", path)
    rel = store.load()["released"]
    assert rel["scalex"][0] == "2026-11-01"
    assert rel["scalex"][-1] == "2026-11-30"
    assert len(rel["scalex"]) == 30
    assert "agency-b" not in rel          # it was false; it stays unreleased
    assert store.is_released(store.load(), "2026-11", "scalex") is True


def test_the_new_release_shape_passes_through_untouched(tmp_path):
    import json as _json
    path = tmp_path / "new.json"
    _json.dump({"released": {"scalex": ["2026-12-01", "2026-12-02"]}},
               open(path, "w"))
    store, _ = boot("internal", path)
    assert store.load()["released"] == {"scalex": ["2026-12-01", "2026-12-02"]}
