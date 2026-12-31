"""2026-12-31 12:30 round: the small defects left over from earlier rounds.

1. Six keypad digits waited for the blur (111919 can still be the start of
   11191992) but on blur isoFromShortDigits read them as "1 1 1919" and
   snapped the field to 1919-01-01 — a chart for a 107-year-old from a
   half-typed date. A six-digit string is now read as month-day-year only
   when its year is one a living person can have been born in (1930 or
   later) and its first four digits do not already read as a month and a day
   (as 11/19 does in 111919). Anything else stays as typed and the date sheet
   asks for the whole date. Seven- and eight-digit parsing is untouched.

2. iOS Safari zooms the page in when a field under 16px takes focus. The
   birth-date, partner and room chat fields are now 16px so a tap on a phone
   never pushes the form out of view.

3. The English report, its email and its .md download still called Part 3 by
   the Hangul word 부적 while the page, the landing copy and the checkout
   said talisman. They now say talisman (bujeok), the same name the rest of
   the site uses.
"""

from __future__ import annotations

import pytest

SCRIPTS = ("/static/landing.js", "/static/guide_chart.js", "/static/consult.js")


# ---------------------------------------------------------------------------
# 1) six keypad digits do not snap to a century-old year
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("asset", SCRIPTS)
def test_six_digits_wait_instead_of_snapping_to_a_century_old_year(client, asset):
    js = client.get(asset).text
    assert "function opensLikeEightDigitDate(digits)" in js
    assert 'const mmdd = `2000-${String(a).padStart(2, "0")}-${String(b).padStart(2, "0")}`;' in js
    assert 'const ddmm = `2000-${String(b).padStart(2, "0")}-${String(a).padStart(2, "0")}`;' in js
    assert "return !!(dateParts(mmdd) || dateParts(ddmm));" in js
    guard = ('      const shortYear = Number(digits.slice(2, 6));\n'
             '      if (shortYear < 1930 || opensLikeEightDigitDate(digits)) return "";')
    assert guard in js
    # The guard sits inside isoFromShortDigits, after the year-first check and
    # before the candidates are built.
    i_fn = js.index("function isoFromShortDigits(digits)")
    i_guard = js.index(guard)
    i_cand = js.index("let candidates;", i_fn)
    assert i_fn < i_guard < i_cand
    assert 'if (digits.length === 6) {\n      const shortYear' in js    # Seven- and eight-digit parsing is untouched.
    assert "const year = digits.slice(3, 7);" in js
    assert "function isoFromDigits(digits)" in js


@pytest.mark.parametrize("asset", SCRIPTS)
def test_the_six_digit_guard_reads_the_same_in_every_script(client, asset):
    js = client.get(asset).text
    other = client.get(SCRIPTS[0]).text
    def block(src):
        start = src.index("function opensLikeEightDigitDate(digits)")
        end = src.index("function isoFromShortDigits(digits)", start)
        return src[start:end]
    assert block(js) == block(other)


# ---------------------------------------------------------------------------
# 2) phone fields are 16px so iOS does not zoom
# ---------------------------------------------------------------------------

def test_phone_fields_are_sixteen_px_so_ios_does_not_zoom(client):
    css = client.get("/static/styles.css").text
    assert "padding: 11px 12px; font-size: 16px;" in css                 # every text field
    assert '.date-input input[type="text"] { font-size: 16px; }' in css  # birth / partner date
    assert '.hook-partner input[type="text"] { padding: 11px 13px; font-size: 16px; }' in css
    assert ".type-row input { padding: 10px 14px; font-size: 16px; }" in css  # room chat
    # None of the phone-size rules leaves a field under 16px.
    assert '.date-input input[type="text"] { font-size: 15px; }' not in css
    assert 'padding: 11px 13px; font-size: 15px;' not in css
    assert "font-size: 14px; }\n  .send-btn" not in css


# ---------------------------------------------------------------------------
# 3) Part 3 of the paid set is called talisman (bujeok) in the English mail
# ---------------------------------------------------------------------------

def test_the_report_part_three_is_named_talisman_bujeok_in_english(birth_payload):
    import prompts
    import saju
    import talisman
    import notify

    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    report = prompts.fallback_report(chart, "")
    made = talisman.build_talisman(chart, site="example.test")
    _subject, text, html = notify.report_email(chart, report, "https://example.test/report/rep_1",
                                               "K-Saju", talisman=made)
    assert "YOUR PERSONAL 2027 KOREAN TALISMAN (BUJEOK)" in text
    assert "Your Personal 2027 Korean Talisman (bujeok)" in html
    assert "부적" not in text and "부적" not in html
    part3 = [part for part in prompts.REPORT_PARTS if part["key"] == "talisman"][0]
    assert part3["title"] == "Your Personal 2027 Korean Talisman (bujeok)"


def test_the_landing_share_text_says_talisman_bujeok(client):
    body = client.get("/").text
    assert "a custom talisman (bujeok) — $4.99 one-time" in body
    assert "custom talisman (bujeok) · no signup" in body
    assert "custom talisman (bujeok), $4.99 one-time" in body
    assert "custom 부적" not in body
    assert "Your 2027 Korean talisman (bujeok)" in body
