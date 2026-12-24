"""A birth date typed on a phone keypad (2026-12-24 22:30 conversion fix).

The date field asks the phone for its number pad (``inputmode="numeric"``), and
that pad has no hyphen. A visitor in the US types 05181992, one in Europe
18051992 — eight digits, no separators. Until this change the parser read every
eight-digit string as year-first (0518-19-92), which is not a date, so the form
answered "Enter your date of birth as YYYY-MM-DD" and the chart never drew.

Now all three page scripts (``landing.js``, ``guide_chart.js`` and the room's
``consult.js``) read eight digits as year-first when that is a real birth year
(19900515), then month-first (05181992), then day-first (18051992). The field
also writes the date out the moment the eighth digit lands (``snapTypedDate``),
so the visitor watches 05181992 become 1992-05-18 before tapping the button.

These tests pin the parser in every script, the live snap on the inputs, and
that the day-by-day order stays the one the pages already use for
``05/18/1992`` dates.
"""

from __future__ import annotations

import pytest

SCRIPTS = ("/static/landing.js", "/static/guide_chart.js", "/static/consult.js")

YEAR_FIRST = "${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}"
MONTH_FIRST = "${digits.slice(4, 8)}-${digits.slice(0, 2)}-${digits.slice(2, 4)}"
DAY_FIRST = "${digits.slice(4, 8)}-${digits.slice(2, 4)}-${digits.slice(0, 2)}"


@pytest.mark.parametrize("asset", SCRIPTS)
def test_every_script_reads_eight_digits_year_month_and_day_first(client, asset):
    js = client.get(asset).text
    assert "function isoFromDigits(digits)" in js
    assert YEAR_FIRST in js
    assert MONTH_FIRST in js
    assert DAY_FIRST in js
    # Year-first is tried first, then month-first, then day-first, and only a
    # real birth year (1900-2050) counts — otherwise the string falls back to
    # the year-first reading so the form's own year message still explains it.
    assert js.index(YEAR_FIRST) < js.index(MONTH_FIRST) < js.index(DAY_FIRST)
    assert "parts.year >= 1900 && parts.year <= 2050" in js
    assert "if (digits.length === 8) {\n      return isoFromDigits(digits);" in js
    # The eight-digit roll-over writes the date out as YYYY-MM-DD.
    assert "function snapTypedDate(field)" in js
    assert "if (iso !== raw && dateParts(iso)) field.value = iso;" in js


def test_the_home_first_screen_and_chart_form_snap_eight_digits(client):
    js = client.get("/static/landing.js").text
    # The hero date field, its partner field and the lower chart form's own
    # fields all pass through snapTypedDate on input.
    assert js.count("snapTypedDate(") >= 5   # 1 definition + 4 call sites
    hook = js[js.index('field.addEventListener("input"'):]
    assert hook.index("snapTypedDate(field);") < hook.index("const iso = isoFromDateText(field.value);")
    # The two guide scripts and the room's intake field do the same.
    guide = client.get("/static/guide_chart.js").text
    assert "snapTypedDate(text);" in guide
    room = client.get("/static/consult.js").text
    assert "snapTypedDate(text);" in room


@pytest.mark.parametrize("path", ["/", "/bazi-calculator", "/bazi-compatibility"])
def test_the_pages_still_ask_for_the_number_pad_and_keep_the_existing_copy(client, path):
    page = client.get(path).text
    assert 'inputmode="numeric"' in page
    assert "YYYY-MM-DD" in page
    for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                   "1-minute", "free minute", "guaranteed accuracy", "guaranteed future"):
        assert banned not in page.lower(), (path, banned)
    assert "7-day money-back guarantee" in page


def test_the_mobile_keypad_change_adds_no_claim_or_a_new_price(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        page = client.get(path).text
        assert "$4.99" in page
        assert "7-day money-back guarantee" in page
    # The room's script reads the same orders too (the paid intake asks the date again).
    room = client.get("/static/consult.js").text
    assert "const named = /^(\\d{1,2})[-./ ](\\d{1,2})[-./ ](\\d{4})$/.exec(text);" in room
    assert "if (month > 12 && day <= 12)" in room
