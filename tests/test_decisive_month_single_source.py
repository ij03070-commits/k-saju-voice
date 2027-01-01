"""One 2027 decisive month everywhere, and no unexplained Hangul on English surfaces.

The owner's report (2026-12-31, live 0404807, 1990-05-15 10:30 Seoul):
the free card named "Autumn 2027 · the Monkey (戊申) month" as the one decisive
month, the 60-second chat answered "Rabbit month (癸卯), starting 6 March 2027"
to "What is the biggest turning point for me in 2027?", and the paywall went
back to the Monkey month. Three surfaces, two months.

The repair: ``saju.decisive_month`` is the single source of truth. The free
card (``teaser2027.free_month``), the room's paywall teaser
(``teaser2027.teaser_hook``), the chat's closing clause (``open_variable``),
the general topic block (``topic_focus``) and the month-window block every
prompt carries (``sewoon_month_context``) all read that one function.

Second half: an English answer, card, paywall or report speaks its terms in
English — "Direct Officer", "Officer star", "Output star", "talisman" — and
never drops Hangul like 관성, 식상, 정관 or 부적 unexplained. Korean answers
keep their Korean terms.
"""

from __future__ import annotations

import re

import pytest

import prompts
import saju
import teaser2027

# The chart the live check ran on (never a real family birthday).
LIVE = {"calendar": "solar", "year": 1990, "month": 5, "day": 15, "leap": False,
        "time_known": True, "hour": 10, "minute": 30, "gender": "unspecified",
        "tz_offset": 9, "concern": "new_year", "birth_place": "Seoul"}
MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
NO_HOUR = {"calendar": "solar", "year": 1973, "month": 2, "day": 14, "time_known": False,
           "gender": "male", "tz_offset": 9, "concern": "career"}
ELDER = {"calendar": "solar", "year": 1988, "month": 3, "day": 12, "time_known": True,
         "hour": 8, "minute": 0, "gender": "female", "tz_offset": 9, "concern": "general"}

PAYLOADS = [LIVE, MINA, NO_HOUR, ELDER]
HANGUL = re.compile(r"[\uac00-\ud7a3]")
# The jargon that leaked into English answers and cards.
JARGON = ("관성", "식상", "정관", "편관", "재성", "인성", "비견", "겁재", "상관",
          "식신", "편재", "정재", "편인", "정인")
QUESTION = "What is the biggest turning point for me in 2027?"


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def strings_in(value):
    """Every string inside a JSON-like value, for a Hangul sweep."""
    if isinstance(value, dict):
        for item in value.values():
            yield from strings_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings_in(item)
    elif isinstance(value, str):
        yield value


def hangul_in(value):
    return [text for text in strings_in(value) if HANGUL.search(text)]


# ---------------------------------------------------------------------------
# ① One decisive month: the free card, the chat and the paywall agree
# ---------------------------------------------------------------------------

def test_the_live_chart_has_one_decisive_month_and_it_is_the_card_month():
    """1990-05-15 10:30 Seoul — the exact chart the three surfaces disagreed on."""
    chart = chart_of(LIVE)
    month = saju.decisive_month(chart, 2027)
    assert month is not None
    assert month["hanja"] == "戊申" and month["animal"] == "Monkey"
    assert month["starts"] == "2027-08-08"

    card = teaser2027.free_month(chart, 2027)
    assert card["hanja"] == month["hanja"] == "戊申"
    assert card["animal"] == "Monkey"
    assert "Monkey" in card["label"] and "戊申" in card["label"]
    assert "Autumn 2027" in card["label"]

    # The chat's closing clause and the topic block read the same month.
    assert saju.open_variable(chart, QUESTION, year=2027)["month"]["hanja"] == month["hanja"]
    focus = saju.topic_focus(chart, QUESTION)
    assert month["hanja"] in focus and "2027-08-08" in focus
    assert saju.pattern_notes(chart, 2027)["pacing"]["hanja"] not in focus

    # The room's paywall teaser: key month hint and line are the same month.
    teaser = teaser2027.teaser_hook(chart, 2027)
    key = next(item for item in teaser["paywall"] if item["key"] == "turning")
    assert month["animal"].lower() in key["hint"].lower()
    assert month["hanja"] in key["line"] and month["animal"] in key["line"]
    assert key["line"] == teaser["detail"]

    # The prompt block every reading carries names it too.
    block = saju.sewoon_month_context(chart, 2027)
    assert "THE ONE DECISIVE 2027 MONTH" in block
    decisive_line = block.split("THE ONE DECISIVE 2027 MONTH", 1)[1].split("Months meeting", 1)[0]
    assert month["hanja"] in decisive_line and "2027-08-08" in decisive_line


@pytest.mark.parametrize("payload", PAYLOADS)
def test_every_surface_names_the_same_month_for_any_chart(payload):
    chart = chart_of(payload)
    month = saju.decisive_month(chart, 2027)
    assert month is not None
    card = teaser2027.free_month(chart, 2027)
    assert card["hanja"] == month["hanja"] and card["animal"] == month["animal"]
    assert month["hanja"] in card["label"]
    teaser = teaser2027.teaser_hook(chart, 2027)
    key = next(item for item in teaser["paywall"] if item["key"] == "turning")
    assert month["hanja"] in key["line"]
    assert month["animal"].lower() in key["hint"].lower()
    assert saju.open_variable(chart, QUESTION, year=2027)["month"]["hanja"] == month["hanja"]
    assert month["hanja"] in saju.topic_focus(chart, QUESTION)
    assert month["hanja"] in saju.sewoon_month_context(chart, 2027)


def test_the_decisive_month_is_the_opening_then_pacing_then_supply():
    """The pick order is the one the free card always used: opening first."""
    for payload in PAYLOADS:
        chart = chart_of(payload)
        notes = saju.pattern_notes(chart, 2027)
        month = saju.decisive_month(chart, 2027)
        expected = notes.get("opening") or notes.get("pacing")
        if expected:
            assert month["hanja"] == expected["hanja"], payload
        else:
            # No opening or pacing month: the month that supplies the thin element.
            thin = saju._decisive_thin(chart)
            assert thin in (saju.STEM_ELEMENT[month["stem"]], saju.BRANCH_ELEMENT[month["branch"]])


def test_the_free_chat_closing_beat_names_only_the_one_decisive_month():
    chart = chart_of(LIVE)
    month = saju.decisive_month(chart, 2027)
    notes = saju.pattern_notes(chart, 2027)
    text = prompts.build_demo_chat_instructions(chart, question=QUESTION)
    beat = text[text.index("# LAST BEAT"):]
    assert month["hanja"] in beat
    assert prompts.human_date(month["starts"]) in beat
    assert "ONE decisive 2027 month" in beat
    other = notes["pacing"] if month is notes["opening"] else notes["opening"]
    if other and other["hanja"] != month["hanja"]:
        assert other["hanja"] not in beat
        assert prompts.human_date(other["starts"]) not in beat
    # The paid reading's prompt carries the same months block.
    paid = prompts.build_master_instructions(chart, question=QUESTION)
    assert "THE ONE DECISIVE 2027 MONTH" in paid
    assert month["hanja"] in paid.split("THE ONE DECISIVE 2027 MONTH", 1)[1].split("Months meeting", 1)[0]


def test_the_chart_preview_api_and_the_free_room_teaser_agree(client, app_module, monkeypatch):
    data = client.post("/api/chart-preview", json={"birth": LIVE}).json()
    month = saju.decisive_month(data["chart"], 2027)
    assert data["reading"]["month"]["hanja"] == month["hanja"]
    assert data["reading"]["month"]["animal"] == month["animal"]

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    token = response.headers["location"].split("token=")[1].split("&")[0]
    started = client.post("/api/consult/start",
                          json={"token": token, "name": "", "email": "", "birth": LIVE})
    assert started.status_code == 200, started.text
    teaser = started.json()["teaser"]
    key = next(item for item in teaser["paywall"] if item["key"] == "turning")
    assert month["hanja"] in key["line"]
    assert month["animal"].lower() in key["hint"].lower()
    # The room's paywall and the public free card name the same month.
    assert data["reading"]["month"]["hanja"] in key["line"]
    assert data["reading"]["month"]["animal"].lower() in key["hint"].lower()


# ---------------------------------------------------------------------------
# ② English surfaces carry no unexplained Hangul
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("payload", PAYLOADS)
def test_the_free_card_and_paywall_teaser_have_no_hangul(payload):
    chart = chart_of(payload)
    assert hangul_in(teaser2027.free_month(chart, 2027)) == []
    assert hangul_in(teaser2027.teaser_hook(chart, 2027)) == []


def test_the_free_card_api_reply_has_no_hangul(client):
    data = client.post("/api/chart-preview", json={"birth": LIVE}).json()
    month = data["reading"]["month"]
    assert not HANGUL.search(month["label"] + " " + month["line"]), month
    # "Direct Officer" is still the term — only the Korean bracket is gone.
    assert "Direct Officer" in month["line"]
    assert "Direct Officer (" not in month["line"]


def test_english_answers_are_told_not_to_write_hangul():
    chart = chart_of(LIVE)
    paid = prompts.build_master_instructions(chart, question=QUESTION)
    assert "An English answer carries no Hangul at all" in paid
    for term in ("Direct Officer", "Seven Killings", "Officer star", "Output star",
                 "Wealth star", "Resource star", "Peer star"):
        assert term in paid, term
    assert 'never "Direct Officer (정관)" or "정관"' in paid
    assert '"Officer star", never "관성"' in paid
    assert '"Output star", never "식상"' in paid
    # The free 60-second chat note repeats the ban in its own words.
    demo = prompts.build_demo_chat_instructions(chart, question=QUESTION)
    assert "An English answer carries no Hangul" in demo
    assert "관성, 식상, 정관" in demo
    # The written report prompt too.
    system = prompts.build_report_system()
    assert "When the report is in English, it carries no Hangul" in system
    # And the paid prompt names the one decisive month rather than "a month".
    assert "THE ONE DECISIVE 2027 MONTH in the month-window block" in paid


def test_the_english_fallback_report_bodies_print_no_hangul():
    chart = chart_of(LIVE)
    report = prompts.fallback_report(chart, "")
    for section in report["sections"]:
        body = section["body"]
        if section["heading"].startswith("A Warm Letter"):
            continue  # the reader's own name (하늘) is a signature, not a chart term
        for word in JARGON:
            assert word not in body, (section["heading"], word)
        assert not HANGUL.search(body), (section["heading"], body[:120])


def test_english_screens_say_talisman_not_bujeok_in_hangul(client):
    home = client.get("/").text
    card = home[home.index('id="chartReading"'):home.index('id="chartKicker"')]
    assert "부적" not in card
    # 2027-01-02: the couple card's three-line terms gave way to the one line of
    # checkout facts, so the card says "talisman" in its locked row and note.
    assert "talisman" in card
    assert "Your 2027 talisman (bujeok) — lock screen" in " ".join(card.split())
    # /bazi-calculator carries the same free card.
    calc = client.get("/bazi-calculator").text
    calc_card = calc[calc.index('id="chartReading"'):calc.index('id="chartKicker"')]
    assert "부적" not in calc_card
    # The room's paywall markup.
    token = client.get("/demo-room?mode=chat&dob=1990-05-14",
                       follow_redirects=False).headers["location"].split("token=")[1].split("&")[0]
    room = client.get(f"/start?token={token}").text
    paywall = room[room.index('id="demoChatCard"'):]
    paywall = paywall[:paywall.index("</div>\n      </div>") if "</div>\n      </div>" in paywall else 6000]
    assert "부적" not in paywall
    assert "Custom 2027 talisman" in " ".join(paywall.split())
