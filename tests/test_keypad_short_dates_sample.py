"""Two Quora-landing conversion fixes of 2026-12-28 18:00, pinned:

1. The phone keypad date hole. On 12-24 the three page scripts learned the
   eight-digit keypad date (05181992 -> 1992-05-18). A visitor who writes
   5/18/1992 the way a US reader does, or 12/5/1992, leaves the zero off and
   the number pad delivers six or seven digits: 5181992, 1251992, 591992. The
   parser only knew eight, so the form answered "Please enter your date of
   birth as YYYY-MM-DD" — a format the numeric pad cannot type — and the
   chart never drew. All three scripts now read six and seven digits too:
   month first (two-digit month before one-digit, as the slashed date is
   read), day-first only when no month-first reading is a date, year in the
   last four digits, 1900-2050 only. Seven digits snap on input; six wait
   for the blur because six can still be the start of an eight-digit date.
   A string that opens like a year-first eight-digit date in progress
   (1992-05-1...) is left to the eight-digit parser.

2. A full sample reading before any date is typed. /bazi-calculator and
   /bazi-compatibility are where a Quora answer lands; 97 tool-page views on
   12-28 opened 0 charts. Under the nav a "Try a sample chart →" button
   (#guideSampleOpen) now draws the same 1992-05-18 London sample the home
   page opens with — sample: true, never counted on the funnel — into the
   full reading card; it names itself a sample, and the free-chat doors ask
   for the visitor's own date instead of going silent.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("/static/landing.js", "/static/guide_chart.js", "/static/consult.js")
TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")
OTHER_GUIDES = ("/2027-fire-goat-bazi", "/day-master", "/day-master/jia-wood")

SEVEN_MONTH_TWO = "${year}-${digits.slice(0, 2)}-0${digits.slice(2, 3)}"
SEVEN_MONTH_ONE = "${year}-0${digits.slice(0, 1)}-${digits.slice(1, 3)}"
SEVEN_DAY_TWO = "${year}-0${digits.slice(2, 3)}-${digits.slice(0, 2)}"
SEVEN_DAY_ONE = "${year}-${digits.slice(1, 3)}-0${digits.slice(0, 1)}"
SIX_ONE = "${year}-0${digits.slice(0, 1)}-0${digits.slice(1, 2)}"
SIX_TWO = "${year}-0${digits.slice(1, 2)}-0${digits.slice(0, 1)}"


# ---------------------------------------------------------------------------
# 1) six and seven digit keypad dates
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("asset", SCRIPTS)
def test_every_script_reads_six_and_seven_digit_keypad_dates(client, asset):
    js = client.get(asset).text
    assert "function isoFromShortDigits(digits)" in js
    for token in (SEVEN_MONTH_TWO, SEVEN_MONTH_ONE, SEVEN_DAY_TWO, SEVEN_DAY_ONE,
                  SIX_ONE, SIX_TWO):
        assert token in js, token
    # Month first, the way the slashed date is already read: two-digit month
    # (12/5 -> 1251992) before one-digit month (5/18 -> 5181992), then day-first.
    assert (js.index(SEVEN_MONTH_TWO) < js.index(SEVEN_MONTH_ONE)
            < js.index(SEVEN_DAY_TWO) < js.index(SEVEN_DAY_ONE))
    assert js.index(SIX_ONE) < js.index(SIX_TWO)
    # Year in the last four digits, a real birth year only.
    assert "const year = digits.slice(3, 7);" in js
    assert "const year = digits.slice(2, 6);" in js
    assert "parts.year >= 1900 && parts.year <= 2050" in js
    # Year-first eight-digit input still being typed is left to isoFromDigits.
    assert "const lead = Number(digits.slice(0, 4));" in js
    assert "if (digits.length === 6) return \"\";" in js
    assert "\"0123\".indexOf(digits.charAt(6)) >= 0" in js


@pytest.mark.parametrize("asset", SCRIPTS)
def test_short_dates_are_routed_from_the_date_text_parser(client, asset):
    js = client.get(asset).text
    assert ('const short = (digits.length === 6 || digits.length === 7) '
            '? isoFromShortDigits(digits) : "";') in js
    assert "if (short) {" in js
    # The 8-digit branch is untouched and still first.
    assert js.index("if (digits.length === 8) {\n      return isoFromDigits(digits);") \
        < js.index("const short = (digits.length === 6 || digits.length === 7)")


@pytest.mark.parametrize("asset", SCRIPTS)
def test_seven_digits_snap_on_input_but_six_wait_for_the_blur(client, asset):
    js = client.get(asset).text
    assert "if (digits.length !== 8 && digits.length !== 7) return;" in js
    assert ("const iso = digits.length === 8 ? isoFromDigits(digits) : isoFromShortDigits(digits);"
            in js)
    assert "if (!iso) return;" in js
    assert "if (iso !== raw && dateParts(iso)) field.value = iso;" in js
    # Six digits cannot snap on input: 111919 is the start of 11191965.
    block = js[js.index("function snapTypedDate(field)"):]
    block = block[:block.index("function dateParts")]
    assert "digits.length !== 6" not in block and "=== 6" not in block


# ---------------------------------------------------------------------------
# 2) "Try a sample chart" before any date is typed on the two tool pages
# ---------------------------------------------------------------------------

def test_both_tool_pages_offer_the_one_tap_sample_before_typing(client):
    for path in TOOL_PAGES:
        body = client.get(path).text
        assert body.count('id="guideSampleOpen"') == 1, path
        # The couple page's sample button says couple; a pair reading follows.
        if path == "/bazi-compatibility":
            assert "Try a sample couple →" in body, path
        else:
            assert "Try a sample chart →" in body, path
        # After the gold submit button and before the sample card it draws.
        i_btn = body.index('id="chartBtn"')
        i_try = body.index('id="guideSampleOpen"')
        i_card = body.index('class="smp-card guide-smp"')
        assert i_btn < i_try < i_card, path
        # It is a button, not a second submit: no submit for an empty date.
        row = body[body.index('class="guide-sample-row"'):i_card]
        assert 'type="button"' in row and "guide-try" in row, path


def test_other_guides_do_not_get_the_sample_button(client):
    for path in OTHER_GUIDES:
        body = client.get(path).text
        assert "guideSampleOpen" not in body, path


def test_the_guide_script_draws_the_sample_with_sample_true():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    assert "function openGuideSample()" in js
    assert "function fetchSample()" in js
    assert 'body: JSON.stringify({ sample: true, birth: SAMPLE_BIRTH })' in js
    block = js[js.index("const SAMPLE_BIRTH ="):js.index("let sampleData")]
    for token in ("year: 1992", "month: 5", "day: 18", 'birth_place: "London"'):
        assert token in block, token
    # Drawn into the same result box, without a birth date of the visitor's own.
    assert "render(data, null);" in js
    assert 'kicker.textContent = "Sample chart · 1992-05-18 London · not yours";' in js
    assert "This is a sample chart (18 May 1992, London) — not yours." in js
    assert '$("#guideSampleOpen")' in js
    assert 'sampleBtn.addEventListener("click", openGuideSample);' in js
    assert "jumpToResult();" in js


def test_a_free_chat_door_on_a_sample_asks_for_the_date_not_silence():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    block = js[js.index("const askBirthForChat = () => {"):js.index("const openCardFreeChat = () => {")]
    assert "dateSheet.open({" in block and 'mode: "chat"' in block
    assert "Pick your birth date to open your free 60-second chat." in block
    assert "window.location.href = freeChatHref(birth, partner);" in block
    open_block = js[js.index("const openCardFreeChat = () => {"):]
    open_block = open_block[:open_block.index("};", open_block.index("window.location.href"))]
    assert "if (!lastBirth) { askBirthForChat(); return; }" in open_block
    # A real chart still opens the room straight away.
    assert "freeChatHref(lastBirth, lastPartner)" in open_block
    assert "countFreeChat();" in open_block


def test_the_guide_sample_button_has_its_own_styles_and_no_forbidden_copy(client):
    css = client.get("/static/styles.css").text
    assert ".guide-sample-row {" in css
    assert ".guide-sample-row .guide-try {" in css
    for path in TOOL_PAGES:
        page = client.get(path).text
        assert "$4.99" in page and "7-day money-back guarantee" in page
        lowered = page.lower()
        for bad in ("final sale", "no refunds", "was $7.99", "launch special",
                    "1분 무료 체험", "1-minute free", "guaranteed accuracy"):
            assert bad not in lowered, (path, bad)


def test_the_sample_request_never_counts_a_chart_preview(client, app_module):
    reply = client.post("/api/chart-preview",
                        json={"sample": True, "birth": {
                            "calendar": "solar", "year": 1992, "month": 5, "day": 18,
                            "time_known": False, "gender": "unspecified",
                            "concern": "new_year", "birth_place": "London"}})
    assert reply.status_code == 200
    data = reply.json()
    assert data["reading"]["core_line"]
    assert data["teaser"] and data["teaser"]["headline"]
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT path, count FROM events WHERE name = 'chart_preview'").fetchall()
    assert rows == []


def test_the_visitors_own_chart_takes_the_kicker_back_from_the_sample():
    """The sample names itself in #chartKicker; a real submit must restore it."""
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    submit = js[js.index("render(data, birth, partner);"):]
    submit = submit[:submit.index("jumpToResult();")]
    assert 'const kicker = $("#chartKicker");' in submit
    assert 'if (kicker && !partner) kicker.textContent = "Your K-Saju · four pillars";' in submit
