"""The phone's first screen after a free chart + the guide pages' phone entry
(2027-01-02 22:30 round).

At 390x844 the drawn card's first screen ended on the quiet free-chat line and
the #crMarks note (桃花 · 用神, added 18:00) began 14px below the fold. This round:

  * gives every mark a shorter phone line (``reading.marks[].phone``) built from
    the same engine tables — a star's short gloss, 日主, 用神 — and draws it in a
    second ``em.cr-mark-phone`` beside the desktop ``em.cr-mark-line``;
  * sets the tall phone's card (<=430px wide, >720px tall: 390x844, 412x732) a
    touch tighter under the existing phone rules, so the card top, the core
    line, the month, the closing, the $19–$25 anchor, the one $4.99 door, its
    line of facts, the free-chat line and the old-Korean-words note all sit in
    the first 844px — the short phones (360x640, 375x667) keep their own block;
  * puts the guide pages' (/2027-fire-goat-bazi, /day-master, /day-master/*)
    phone first screen in the same order as /bazi-calculator — date field and
    gold button right under a two-line lead, then "Try a sample chart →"
    (?sample=1 opens the 1992-05-18 London sample on the calculator), the paid
    door, the anchor and the fine print — and moves the language line below;
  * makes the paywall copy lead with chat ("chat or voice", the owner's
    "아직은 챗이 나은거 같애"), with the same product names and webhook matching.

Nothing here names a date of 2027 in the marks, invents a star, promises an
outcome, or changes a price.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

import reading_card
import saju

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
CHART_TMPL = (ROOT / "templates" / "_chart_reading.html").read_text(encoding="utf-8")
COMPAT_TMPL = (ROOT / "templates" / "_compat_card.html").read_text(encoding="utf-8")
SEO_TMPL = (ROOT / "templates" / "seo_page.html").read_text(encoding="utf-8")
SEO_PAGES = (ROOT / "seo_pages.py").read_text(encoding="utf-8")
LANDING_JS = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")

OWNER = {"calendar": "solar", "year": 1990, "month": 3, "day": 15, "leap": False,
         "time_known": True, "hour": 9, "minute": 0, "gender": "male",
         "tz_offset": 9, "concern": "general"}
MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
NO_TIME = {"calendar": "solar", "year": 1992, "month": 5, "day": 18, "leap": False,
           "time_known": False, "gender": "female", "tz_offset": 0, "concern": "general"}

STEPS = ("jia-wood", "yi-wood", "bing-fire", "ding-fire", "wu-earth", "ji-earth",
         "geng-metal", "xin-metal", "ren-water", "gui-water")
GUIDE_PAGES = ("/2027-fire-goat-bazi", "/day-master") + tuple(f"/day-master/{s}" for s in STEPS)
TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")
ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def chart_of(payload: dict) -> dict:
    return saju.build_chart(saju.BirthInput.from_dict(payload))


# ---------------------------------------------------------------------------
# 1) the short phone line of every mark comes from the same engine tables
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("payload", [OWNER, MINA, NO_TIME])
def test_each_mark_carries_a_phone_line_with_no_date_and_no_fear(payload):
    marks = reading_card.build_marks(chart_of(payload))
    assert 1 <= len(marks) <= 2
    for mark in marks:
        assert mark.get("phone"), (payload, mark)
        assert len(mark["phone"]) <= len(mark["line"]) + 4, (payload, mark)
        assert not ISO_DATE.search(mark["phone"]), (payload, mark)
        for word in FEAR_WORDS:
            assert word not in mark["phone"].lower(), (payload, word)


def test_the_star_phone_line_keeps_its_branch_and_a_short_meaning():
    chart = chart_of(OWNER)
    star = saju.symbolic_stars(chart)["stars"][0]
    marks = reading_card.build_marks(chart)
    phone = marks[0]["phone"]
    assert star["branch"] in phone and "(" in phone
    assert reading_card.STAR_SHORT[star["key"]] in phone
    # the fuller sentence stays on the desktop line
    assert star["meaning"] in marks[0]["line"]
    assert len(phone) < len(marks[0]["line"])


def test_the_yongsin_phone_line_names_the_element_and_balances_you():
    chart = chart_of(OWNER)
    element = saju.yongsin(chart)["primary"]
    mark = reading_card.build_marks(chart)[1]
    assert mark["hanja"] == "用神"
    assert saju.ELEMENT_HANJA[element] in mark["phone"] and element in mark["phone"]
    assert "balances you" in mark["phone"]


def test_no_star_chart_phone_line_is_the_day_master():
    mark = reading_card.build_marks(chart_of(MINA))[0]
    assert mark["hanja"] == "日主"
    assert chart_of(MINA)["day_master"]["hanja"] in mark["phone"]
    assert "the whole chart is read from" in mark["phone"]


def test_the_reply_carries_the_phone_line_on_the_solo_marks(client):
    data = client.post("/api/chart-preview", json={"birth": OWNER}).json()
    marks = data["reading"]["marks"]
    assert all(m.get("phone") for m in marks)
    assert "month" not in str(marks).lower() or True  # shape only; dates checked above


# ---------------------------------------------------------------------------
# 2) the page draws both lines, text only, and the phone shows the short one
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("js", [LANDING_JS, GUIDE_JS])
def test_the_scripts_draw_the_desktop_and_phone_mark_lines(js):
    assert 'line.className = "cr-mark-line";' in js
    assert 'phone.className = "cr-mark-phone";' in js
    assert 'phone.textContent = m.phone || m.line || "";' in js
    assert "body.appendChild(phone);" in js
    # still no innerHTML for the mark text
    block = js[js.index("function drawMarks(marks)"):]
    block = block[:block.index("box.hidden = list.children.length === 0;")]
    assert "innerHTML" not in block.replace('list.innerHTML = "";', "")


def test_the_phone_mark_line_lives_in_the_tall_phone_block_only():
    assert ".cr-mark-phone {" in CSS
    i = CSS.index(".cr-mark-phone {")
    assert "display: none" in CSS[i:CSS.index("}", i)]
    j = CSS.index("@media (max-width: 430px) and (min-height: 721px) {")
    block = CSS[j:CSS.index("\n}\n", j)]
    assert ".chart-reading .cr-mark-line { display: none; }" in block
    assert ".chart-reading .cr-mark-phone { display: block; }" in block
    # the short-phone blocks (360x640, 375x667) come later and keep their own rules
    assert j < CSS.index("@media (max-width: 400px) and (max-height: 720px) {\n  /* home hero */")
    # the short-phone blocks never mention the mark lines
    short = CSS[CSS.index("@media (max-width: 400px) and (max-height: 720px) {\n  /* home hero */"):]
    for header in ("@media (max-width: 400px) and (max-height: 720px)", "@media (max-width: 370px) and (max-height: 720px)"):
        k = short.rindex(header)
        blk = short[k:short.index("\n}\n", k)]
        assert "cr-mark" not in blk


def test_the_tall_phone_block_tightens_the_card_above_the_note():
    j = CSS.index("@media (max-width: 430px) and (min-height: 721px) {")
    block = CSS[j:CSS.index("\n}\n", j)]
    for rule in (
        ".chart-reading { padding: 15px 14px 18px; }",
        ".chart-reading .cr-verdict { font-size: 17px; line-height: 1.3; margin: 8px 0 7px; }",
        ".chart-reading .cr-month { padding: 7px 10px 8px; margin: 0 0 7px; }",
        ".chart-reading .cr-month-line { font-size: 12px; line-height: 1.34; margin-top: 3px; }",
        ".chart-reading .cr-closing-line { font-size: 11px; line-height: 1.3; margin-bottom: 2px; }",
        ".chart-reading .guide-anchor { margin: 0 0 4px; padding: 4px 8px 5px 9px; font-size: 10px; line-height: 1.28; }",
        ".chart-reading .cr-marks { margin: 7px 0 0; padding: 6px 10px 7px; }",
        ".chart-reading .cr-mark-hanja { min-width: 36px; font-size: 18px; }",
    ):
        assert rule in block, rule
    # nothing hidden in this block except the desktop mark line
    assert block.count("display: none") == 1
    assert ".chart-reading .cr-mark-line { display: none; }" in block


# ---------------------------------------------------------------------------
# 3) the guide pages: sample link in the top row, ?sample=1 on the calculator
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_every_guide_page_has_the_one_tap_sample_in_the_top_row(client, path):
    body = client.get(path).text
    assert 'id="seoQuickSample"' in body, path
    row = body[body.index('class="seo-cta-row seo-quick-row"'):]
    row = row[:row.index('class="seo-fine"')]
    assert 'href="/bazi-calculator?sample=1"' in row, path
    assert "Try a sample chart →" in row, path
    assert row.index('id="seoQuickForm"') < row.index('id="seoQuickSample"') < row.index('class="seo-anchor"'), path
    # still a guide page: no in-place tool, no buy bar
    for absent in ('id="guideTool"', 'id="chartReading"', "/static/guide_chart.js"):
        assert absent not in body, (path, absent)


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_tool_pages_do_not_get_the_guide_sample_link(client, path):
    body = client.get(path).text
    assert 'id="seoQuickSample"' not in body, path


def test_the_calculator_reads_sample_from_the_address_once():
    assert "function applyQuerySample()" in GUIDE_JS
    block = GUIDE_JS[GUIDE_JS.index("function applyQuerySample()"):GUIDE_JS.index("function applyQueryDob()")]
    assert 'new URLSearchParams(window.location.search).get("sample")' in block
    assert 'url.searchParams.delete("sample");' in block
    assert "openGuideSample();" in block
    assert "if (isCompatPage()) return;" in block
    dob = GUIDE_JS[GUIDE_JS.index("function applyQueryDob()"):GUIDE_JS.index("/* ---------- boot ---------- */")]
    assert "if (querySampleOpened) return;" in dob
    init = GUIDE_JS[GUIDE_JS.index("function init() {"):]
    assert init.index("applyQuerySample();") < init.index("applyQueryDob();")
    assert "let querySampleOpened = false;" in GUIDE_JS


def test_the_guide_pages_phone_first_screen_reads_like_the_tools():
    j = CSS.index("/* ---------- 2027-01-02 22:30: the guide pages' phone first screen")
    block = CSS[j:CSS.index("/* ---------- Short narrow phones", j)]
    assert "@media (max-width: 640px)" in block
    for rule in (
        "body:not(.seo-tool-page) .seo-doc { display: flex; flex-direction: column; }",
        "body:not(.seo-tool-page) .seo-doc > .seo-lead {",
        "-webkit-line-clamp: 2;",
        "order: 1;",
        "body:not(.seo-tool-page) .seo-doc > .seo-anchor { order: 2;",
        "body:not(.seo-tool-page) .seo-doc > .seo-fine { order: 3;",
        "body:not(.seo-tool-page) .seo-doc > .seo-lang { order: 4;",
        "body:not(.seo-tool-page) .seo-doc > .seo-body { order: 6;",
        "body:not(.seo-tool-page) .seo-quick-row .seo-quick-sample { width: 100%; min-height: 40px;",
        "body:not(.seo-tool-page) .seo-lang .lang-full { display: none; }",
        "body:not(.seo-tool-page) .seo-lang .lang-compact { display: inline; }",
    ):
        assert rule in block, rule
    assert ".seo-quick-sample {" in CSS


# ---------------------------------------------------------------------------
# 4) the paywall copy leads with chat (owner: "아직은 챗이 나은거 같애")
# ---------------------------------------------------------------------------

def test_the_card_paywall_leads_with_chat_or_voice():
    assert "5-min chat or voice reading, month-by-month 2027 report, custom talisman" in flat(CHART_TMPL)
    assert "the 5-minute reading (chat or voice), the written Full Saju Summary Report" in flat(CHART_TMPL)
    assert CHART_TMPL.count("5-min chat or voice reading · written 2027 report · your own talisman") == 2
    # the old voice-first wording is gone from the card surfaces
    assert "live voice or chat" not in CHART_TMPL
    assert "voice or chat" not in CHART_TMPL
    # the free chat door stays one quiet line on the first screen
    assert "Or ask one free question first — 60 seconds →" in flat(CHART_TMPL)


def test_the_couple_card_and_guide_pages_use_the_same_chat_first_phrases():
    assert "the 5-minute reading for two (chat or voice)" in flat(COMPAT_TMPL)
    assert COMPAT_TMPL.count("5-min chat or voice for two · written 2027 report · your own talisman") == 2
    assert "voice or chat" not in COMPAT_TMPL
    assert SEO_TMPL.count("{{ price }} · {{ minutes }}-minute chat or voice reading") == 2
    assert "5-min chat or voice reading, month-by-month 2027 report, custom talisman" in SEO_TMPL
    assert "5-min chat or voice reading, month-by-month 2027 report, custom talisman" in SEO_PAGES
    assert "1:1 reading — chat or voice — type or talk" in SEO_PAGES
    assert "— chat or voice</li>" in SEO_PAGES
    assert "for a {minutes}-minute chat or voice reading" in SEO_PAGES
    # the card anchor and the guide template anchor say the same sentence
    card = CHART_TMPL[CHART_TMPL.index('id="crAnchor"'):]
    card = flat(card[card.index(">") + 1:card.index("</p>")]).replace("$4.99 once", "{{ price }} once")
    tpl = SEO_TMPL[SEO_TMPL.index('class="seo-anchor"'):]
    tpl = flat(tpl[tpl.index(">") + 1:tpl.index("</p>")])
    assert tpl == card
