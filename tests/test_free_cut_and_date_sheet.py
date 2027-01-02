"""The 12-29 free cut and the one-tap birth-date sheet.

The owner's call: free shows ONLY (1) the core temperament in one line (the Day
Master and the strongest / missing element) and (2) the one decisive 2027 month
with a one-line why. Everything else — the 12-month Go/Watch/Hold calendar, love
/ reunion / marriage timing, the wealth & career turn and the 2027 부적 lock
screen — sits behind the $4.99 door, drawn as four locked preview rows under a
blur with the $4.99 checkout on the same first screen. And a start button
pressed with no birth date no longer answers with an error line: it opens a
one-tap year / month / day sheet and continues the same door.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest
import saju

ROOT = Path(__file__).resolve().parents[1]

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
OWNER = {"calendar": "solar", "year": 1973, "month": 3, "day": 15, "leap": False,
         "time_known": True, "hour": 7, "minute": 30, "gender": "male",
         "tz_offset": 9, "concern": "general"}

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")
FORBIDDEN = ("final sale", "no refunds", "was $7.99", "launch special",
             "1분 무료 체험", "1-minute free", "guaranteed accuracy", "guaranteed future")
COMPETITORS = ("용용사주", "themyeong", "k-mudang", "kmudang")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------------------
# 1) The free payload: one core line + one month, nothing else
# ---------------------------------------------------------------------------

def test_the_free_reply_is_the_core_line_and_one_month_only(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    reveal = data["reading"]
    chart = data["chart"]
    master = chart["day_master"]
    assert reveal["core_line"] == saju_verdict(master)
    assert reveal["badge"].startswith(master["hanja"])
    assert reveal["strongest"]["name"] == chart["dominant_element"]
    assert reveal["strongest"]["percent"] == round(chart["element_percent"][chart["dominant_element"]])
    if chart["missing_elements"]:
        assert reveal["missing"]["name"] == chart["missing_elements"][0]
        assert "Missing" in reveal["element_line"]
    # The 12-month plan, the hits, the screenshot line and the moves do not travel.
    for gone in ("hits", "one_liner", "moves", "sections", "paywall", "year"):
        assert gone not in reveal, gone
    assert data.get("teaser") is None
    assert data.get("lock_hooks") == []
    blob = str(reveal)
    assert not ISO_DATE.search(blob)
    for word in FEAR_WORDS:
        assert word not in blob.lower(), word


def saju_verdict(master):
    import reading_card
    return reading_card.VERDICT[master["stem"]]


def test_the_one_month_is_the_engine_window_with_a_one_line_why(client):
    for payload in (MINA, OWNER):
        data = client.post("/api/chart-preview", json={"birth": payload}).json()
        month = data["reading"]["month"]
        chart = data["chart"]
        notes = saju.pattern_notes(chart, 2027)
        window = notes["opening"] or notes["pacing"]
        assert month["label"] and month["line"]
        assert "2027" in month["label"]
        assert saju.sewoon(2027, chart)["ten_god"]["english"] in month["line"]
        if window:
            assert month["animal"] == window["animal"]
            assert month["hanja"] in month["label"]
        assert not ISO_DATE.search(month["label"] + " " + month["line"])


def test_the_free_reply_is_the_same_twice(client):
    first = client.post("/api/chart-preview", json={"birth": MINA}).json()["reading"]
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()["reading"]
    assert first == second


def test_a_pair_gets_no_solo_month_and_its_own_pair_reveal(client):
    partner = dict(MINA, year=1992, month=11, day=3, gender="male")
    data = client.post("/api/chart-preview", json={"birth": MINA, "partner": partner}).json()
    assert data["teaser"] is None
    assert data["reading"]["month"] is None
    # The pair gets its own reveal (core line + ONE 2027 month); the solo seals
    # and the old pair seal do not travel (12-29 evening free cut for two).
    pair = data["pair_reading"]
    assert pair["core_line"] == data["compatibility"]["day_line"]
    assert pair["month"] and "2027" in pair["month"]["label"]
    assert not ISO_DATE.search(pair["month"]["label"] + " " + pair["month"]["line"])
    assert data["lock_hooks"] == []
    assert data["compatibility"]
    assert "one_line" not in data["compatibility"]


def test_the_sample_keeps_the_shop_window_card(client):
    """The sample gets the same free reveal; what it keeps is the seals and the
    four-section plan (its shop window), never the visitor's own chart."""
    sample = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    assert sample["reading"]["core_line"] and sample["reading"]["month"]
    assert "hits" not in sample["reading"]
    assert sample["teaser"] and sample["teaser"]["sections"]
    assert [h["key"] for h in sample["lock_hooks"]] == ["watch", "breakthrough", "charm"]


# ---------------------------------------------------------------------------
# 2) The page: reveal first, $4.99 door on the first screen, then four locked rows
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/bazi-calculator", "/bazi-compatibility"])
def test_the_reveal_has_no_free_contents_left(client, path):
    body = client.get(path).text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    for gone in ("crHits", "crLine", "crTools", "crYear", "crMoves", "crSealHook"):
        assert f'id="{gone}"' not in card, (path, gone)
    assert 'id="chartTeaser"' not in body
    assert "Locked 2027 Action Plan" not in body
    # The free reveal's own pieces are there, in the order the visitor reads them.
    order = ['id="crArchetype"', 'id="crBadge"', 'id="crVerdict"', 'id="crElLine"',
             'id="crElbar"', 'id="crMonth"', 'id="guideTopCta"', 'id="crLocked"',
             'id="crBridge"']
    pos = [card.index(token) for token in order]
    assert pos == sorted(pos), path


@pytest.mark.parametrize("path", ["/", "/bazi-calculator", "/bazi-compatibility"])
def test_the_four_locked_preview_rows_and_the_twelve_month_strip(client, path):
    body = client.get(path).text
    locked = body[body.index('id="crLocked"'):body.index('id="crBridge"')]
    for key in ("months", "love", "wealth", "talisman"):
        assert f'data-lock="{key}"' in locked, (path, key)
    text = flat(locked)
    for title in ("2027 month by month — Go / Watch / Hold",
                  "Love · reunion · marriage timing",
                  "Wealth & career transition",
                  "Your 2027 talisman (bujeok) — lock screen"):
        assert title in text, (path, title)
    # The 12-month strip is the calendar's own twelve animals, public; every
    # Go / Watch / Hold word is under a blur, and no date is in the strip.
    strip = locked[locked.index('class="cr-monthstrip"'):]
    chips = re.findall(r'data-animal="([A-Za-z]+)"', strip[:strip.index("</div>")])
    assert chips == ["Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat",
                     "Monkey", "Rooster", "Dog", "Pig", "Rat", "Ox"], path
    assert not ISO_DATE.search(flat(locked)), path
    # The rows carry no chart data — no element, no day master name, no animal
    # of the visitor's own month.
    assert "Horse (午) month" not in flat(locked)
    styles = client.get("/static/styles.css").text
    rule = styles[styles.index(".cr-lock-blur {"):styles.index(".cr-lock-blur {") + 500]
    assert "filter: blur(4.2px)" in rule
    assert "user-select: none" in rule and "-webkit-user-select: none" in rule
    assert "pointer-events: none" in rule
    tag = styles[styles.index(".cr-mtag {"):styles.index(".cr-mtag {") + 300]
    assert "filter: blur(2.4px)" in tag


@pytest.mark.parametrize("path", ["/", "/bazi-calculator", "/bazi-compatibility"])
def test_the_door_and_its_terms_are_next_to_the_month(client, path, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get(path).text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    anchor = card[card.index('id="guideTopCta"') - 200:card.index("</a>", card.index('id="guideTopCta"'))]
    assert "Unlock the rest of 2027 · $4.99 →" in anchor
    assert 'data-track="checkout"' in anchor and 'target="_blank"' in anchor
    assert "https://pay.ksajuvoice.com/l/k-saju-voice?wanted=true" in anchor
    terms = flat(card)
    # 2027-01-02 UX funnel P3: one compressed line of checkout facts under the
    # one $4.99 door; the checkout steps live in the folded "How checkout
    # works" block right under it, and no unexplained /start stays on the web.
    assert "$4.99 once · 7-day money-back · no signup, no subscription · card, PayPal, Apple/Google Pay" in terms
    assert "/start" not in terms
    assert "How checkout works (2 steps · ~10s)" in terms
    assert "no birth date" in terms
    # No subscription, no signup, and the $30–$60 market anchor is on the page.
    low = flat(body).lower()
    assert "$30–$60 report walls" in low
    for bad in FORBIDDEN:
        assert bad not in low, (path, bad)
    for name in COMPETITORS:
        assert name not in low, (path, name)
    assert "not medical" in low or "not licensed medical" in low


def test_the_free_page_does_not_send_the_old_free_answer_fields(client):
    """The visitor's own reply carries only the reveal — the free scripts fill
    the reveal from data.reading and never draw the old hits / moves / teaser."""
    for script in ("landing.js", "guide_chart.js"):
        js = (ROOT / "static" / script).read_text(encoding="utf-8")
        assert 'set("#crVerdict", reading.core_line || reading.verdict || "");' in js, script
        assert 'set("#crElLine", reading.element_line || "");' in js, script
        assert "set(\"#crMonthLabel\", month.label);" in js, script
        assert 'reading.moves' not in js.split("function drawReading")[1].split("function ")[0], script
        # the old teaser block is hidden for every chart
        assert "teaserBox.hidden = true" in js, script


# ---------------------------------------------------------------------------
# 3) The one-tap birth-date sheet (demo_no_date drop-off)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("script", ["landing.js", "guide_chart.js"])
def test_the_date_sheet_is_built_by_both_scripts(client, script):
    js = client.get(f"/static/{script}").text
    assert "const dateSheet = (() => {" in js
    for token in ('root.id = "ksDateSheet"', 'id="ksSheetYear"', 'id="ksSheetMonth"',
                  'id="ksSheetDay"', 'id="ksSheetGo"', 'id="ksSheetClose"',
                  "daysInMonth", "syncDays", "syncGo", "confirmSheet",
                  'mode === "chat"', "Start my free 60-second chat \\u2192",
                  "See my free 2027 chart \\u2192", "yearEl.focus({ preventScroll: true })"):
        assert token in js, (script, token)
    # The chosen date is the ISO the forms already read, zero-padded.
    assert 'return y + "-" + pad2(m) + "-" + pad2(d);' in js
    assert "if (y < 1900 || y > 2050) return \"\";" in js
    # No /demo link is ever written into the sheet markup.
    sheet = js[js.index("const dateSheet = (() => {"):js.index("function wireDatePair")
               if script == "guide_chart.js" else js.index("function setupDateField")]
    assert "/demo" not in sheet


def test_every_no_date_door_opens_the_sheet_instead_of_an_error(client):
    landing = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
    ask_at = landing[landing.index("function askForDateAt(text, field, msg)"):]
    ask_at = ask_at[:ask_at.index("\n  function ", 10)]
    assert "dateSheet.open({" in ask_at and 'mode: "chart"' in ask_at
    assert "form.requestSubmit()" in ask_at
    assert 'msg.className = "form-msg";' in ask_at
    ask = landing[landing.index("function askForDate(text)"):]
    ask = ask[:ask.index("\n  function ", 10)]
    assert "dateSheet.open({" in ask and 'mode: "chat"' in ask
    assert "openFreeFromPage({ preventDefault() {} });" in ask
    # the chart form's empty submit opens the same sheet
    submit = landing[landing.index("  function submit(event) {"):]
    submit = submit[:submit.index("\n  function ", 10)]
    assert "dateSheet.open({" in submit and 'mode: "chart"' in submit
    # every free-chat door on the home page still answers with the date sheet
    body = client.get("/").text
    for door in ('id="heroFreeChat"', 'id="mbFree"', 'id="sampleFreeChat"', 'id="chartChatCta"'):
        assert door in body, door
    carry = landing[landing.index("function setupDemoBirthCarry()"):]
    carry = carry[:carry.index("\n  function ", 10)]
    assert 'askForDate("Pick your birth date to open your free 60-second chat.");' in carry

    guide = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    sheet_chat = guide[guide.index("const askBirthForChat = () => {"):guide.index("const openCardFreeChat = () => {")]
    assert "dateSheet.open({" in sheet_chat and 'mode: "chat"' in sheet_chat
    assert "window.location.href = freeChatHref(birth, partner);" in sheet_chat
    submit_g = guide[guide.index("  async function submit(event) {"):]
    submit_g = submit_g[:submit_g.index("  /* ---------- a sample reading")]
    assert "dateSheet.open({" in submit_g and 'mode: "chart"' in submit_g
    assert "form.requestSubmit()" in submit_g
    top = guide[guide.index('const topFree = $("#topFreeChat");'):]
    top = top[:top.index("\n    }", top.index("addEventListener"))]
    assert "askBirthForChat();" in top


def test_the_sheet_styles_and_sheet_markup_ship(client):
    styles = client.get("/static/styles.css").text
    for rule in (".ks-sheet {", ".ks-sheet[hidden] { display: none; }", ".ks-sheet-card {",
                 ".ks-sheet-fields {", ".ks-sheet-field select {", ".ks-sheet-go {",
                 ".ks-sheet-go:disabled {"):
        assert rule in styles, rule
    # The sheet is created by script only — no sheet markup in the HTML, and no
    # date-less /demo link.
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        assert 'id="ksDateSheet"' not in body
        assert 'href="/demo' not in body


def test_a_date_less_demo_hit_still_lands_on_the_hero_form(client):
    response = client.get("/demo?mode=chat", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/?from=demo#hook"
    js = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
    hook = js[js.index("function setupHook()"):]
    assert "if (fromDemo && !carriedBirth())" in hook or "if (!carriedBirth()) {\n        window.setTimeout" in hook
    assert "askForDate(\"Pick your birth date to open your free 60-second chat.\")" in hook
