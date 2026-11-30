"""Parser tests. Fixtures mirror the SHAPE of the Amazon exports; every
identifier and amount here is invented."""
import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import parse

TAGS_CSV = '''﻿"Ad group","Channel","Publisher","Attribution tags","Click-through URL"
"adgroup1","Social","Facebook","https://www.amazon.com/Example-Product-Name/dp/B0TESTASIN?maas=maas_adg_AAAA1111BBBB2222CCCC3333DDDD4444_afap_abs&ref_=aa_maas&tag=maas","https://www.amazon.com/Example-Product-Name/dp/B0TESTASIN"
"adgroup3","Social","Facebook","https://www.amazon.com/Example-Product-Name/dp/B0TESTASIN?maas=maas_adg_EEEE5555FFFF6666AAAA7777BBBB8888_afap_abs&ref_=aa_maas&tag=maas","https://www.amazon.com/Example-Product-Name/dp/B0TESTASIN"
'''

ADG_CSV = '''﻿"Ad group","Channel","Publisher","Click-throughs","Total DPV","Total ATC","Total purchases","Total product sales","Brand Referral Bonus"
"adgroup3","Social","Facebook","0","0","0","0","$0.00","$0.00"
"adgroup1","Social","Facebook","120","84","19","6","$299.88","$17.99"
'''

SALES_CSV = '''"Date","Ordered product sales"
"2026-11-28","$412.55"
"2026-11-29","$0.00"
"2026-11-30","$1,208.10"
'''


def test_sniff_distinguishes_the_three_shapes():
    assert parse.sniff(TAGS_CSV)[0] == "TAGS"
    assert parse.sniff(ADG_CSV)[0] == "ADGROUPS"
    assert parse.sniff(SALES_CSV)[0] == "SALES"
    assert parse.sniff("a,b\n1,2\n")[0] == "UNKNOWN"


def test_tags_pull_the_adg_hash_and_the_asin():
    rows = parse.parse_tags(parse.sniff(TAGS_CSV)[1])
    assert len(rows) == 2
    one = next(r for r in rows if r["adgroup"] == "adgroup1")
    assert one["tag_id"] == "AAAA1111BBBB2222CCCC3333DDDD4444"
    assert one["asin"] == "B0TESTASIN"
    assert one["publisher"] == "Facebook"


def test_adgroups_parse_money_and_counts():
    rows = parse.parse_adgroups(parse.sniff(ADG_CSV)[1])
    one = next(r for r in rows if r["adgroup"] == "adgroup1")
    assert one["clicks"] == 120 and one["purchases"] == 6
    assert one["sales"] == 299.88 and one["brb"] == 17.99
    zero = next(r for r in rows if r["adgroup"] == "adgroup3")
    assert zero["sales"] == 0.0


def test_funnel_rates_are_none_not_zero_when_undefined():
    """A blank reads honestly; 0% would claim we measured something."""
    f = parse.funnel({"adgroup": "x", "clicks": 0, "dpv": 0, "atc": 0,
                      "purchases": 0, "sales": 0.0, "brb": 0.0})
    assert f["cvr"] is None and f["aov"] is None and f["rev_per_click"] is None


def test_funnel_rates_compute():
    f = parse.funnel({"adgroup": "x", "clicks": 120, "dpv": 84, "atc": 19,
                      "purchases": 6, "sales": 299.88, "brb": 0.0})
    assert round(f["cvr"], 4) == 0.05
    assert round(f["aov"], 2) == 49.98
    assert round(f["click_to_dpv"], 2) == 0.70


def test_sales_sum_by_day():
    rows = parse.parse_sales(parse.sniff(SALES_CSV)[1])
    assert len(rows) == 3
    assert rows[0] == {"date": "2026-11-28", "sales": 412.55}
    assert rows[2]["sales"] == 1208.10


def test_incremental_is_pro_rated_and_can_go_negative():
    """A shortfall must surface as negative, never be floored to zero."""
    r = parse.incremental(total_sales=1000.0, baseline=3000.0, days=10)
    assert r["baseline_pro_rata"] == 1000.0
    assert r["incremental"] == 0.0
    r2 = parse.incremental(total_sales=500.0, baseline=3000.0, days=10)
    assert r2["incremental"] == -500.0


def test_money_tolerates_amazon_formatting():
    assert parse.money("$1,234.56") == 1234.56
    assert parse.money("--") == 0.0
    assert parse.money("") == 0.0
    assert parse.money(None) == 0.0
    assert parse.money("-$43.98") == -43.98


def test_settings_accepts_comma_decimals_and_percent_forms():
    """A comma-decimal locale posts '0,25'; a hand-written request may post '25'."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import app
    assert app._num("0.25", "x") == 0.25
    assert app._num("0,25", "x") == 0.25
    assert app._num(" 4300 ", "x") == 4300.0
    import pytest as _pt
    with _pt.raises(Exception):
        app._num("abc", "x")


def test_text_in_a_money_column_raises_instead_of_booking_zero():
    """
    An earlier money() stripped every non-digit character, so a revenue cell
    reading 'Not available' became 0.0 and '1e999' became 1999.0 — silent
    understatement in the exact column an invoice is built from. Each of these
    must raise so the upload fails loudly instead of quietly losing money.
    """
    import parse
    for bad in ["abc", "NaN", "Infinity", "1e999", "Not available",
                "12-34-56", "9" * 400]:
        with pytest.raises(parse.ParseError):
            parse.money(bad, field="sales")


def test_real_currency_formats_still_parse():
    """The strictness above must not reject the formats Amazon actually emits."""
    import parse
    cases = {
        "$1,234.56": 1234.56,   # US
        "1.234,56": 1234.56,    # MX / BR decimal comma
        "R$ 1.234,56": 1234.56, # BR with symbol
        "USD 55.10": 55.10,     # ISO code prefix
        "(43.98)": -43.98,      # accounting negative
        "-$43.98": -43.98,
        "$0.00": 0.0,
        "--": 0.0,              # Amazon's blank marker
        "n/a": 0.0,
    }
    for raw, want in cases.items():
        assert parse.money(raw, field="sales") == want, raw
