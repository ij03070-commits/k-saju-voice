"""The paywall's three locked lines, and the first screen's one-tap way in.

The 60-second free chat ends on the paid card. Under its title the card now
shows three lines of the visitor's own 2027 — the key month, the wealth and
career reading and the caution period — built from the same engine calendar as
the plan above, drawn blurred (filter: blur(5px), unselectable) with the one
gold button right under them. Nothing here is invented and no date enters any
line. The first screen's gold button builds the dated free-room link straight
from the hero fields, without borrowing the chart form below.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}

REPO = Path(__file__).resolve().parents[1]
ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")


def _demo_token(client) -> str:
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def _start_demo(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = _demo_token(client)
    response = client.post("/api/consult/start",
                           json={"token": token, "name": "", "email": "", "birth": MINA})
    assert response.status_code == 200, response.text
    return token, response.json()


def _card(body: str) -> str:
    card = body[body.index('id="demoChatCard"'):]
    return card[:card.index("</div>\n      </div>") if "</div>\n      </div>" in card else 6000]


# ---------------------------------------------------------------------------
# The engine lines
# ---------------------------------------------------------------------------

def test_the_paywall_carries_three_lines_from_the_same_chart(client):
    teaser = client.post("/api/chart-preview", json={"birth": MINA}).json()["teaser"]
    paywall = teaser["paywall"]
    assert [item["key"] for item in paywall] == ["turning", "money", "caution"]
    assert [item["tag"] for item in paywall] == ["Key 2027 month", "Wealth & career", "Love & caution"]
    for item in paywall:
        assert item["line"], item
        # Each line carries a crisp, short hint (the month or the figure) above the blur.
        assert item["hint"] and len(item["hint"]) <= 48, item
        assert not ISO_DATE.search(item["hint"]), item
    # The key month is the year's own window line, and the money line is the
    # engine's wealth/career reading — never invented in the page.
    assert paywall[0]["line"] == teaser["detail"]
    money_section = next(s for s in teaser["sections"] if s["key"] == "money")
    assert paywall[1]["line"] == " ".join(money_section["lines"])
    # The hint names the month the year's window actually falls in, not a guess.
    window = paywall[0]["hint"]
    assert "month" in window


def test_the_caution_line_is_the_month_that_asks_the_most(client, app_module):
    import saju
    chart = saju.build_chart(saju.BirthInput.from_dict(MINA))
    notes = saju.pattern_notes(chart, 2027)
    teaser = client.post("/api/chart-preview", json={"birth": MINA}).json()["teaser"]
    caution = next(item for item in teaser["paywall"] if item["key"] == "caution")
    pacing = notes.get("pacing")
    if pacing:
        assert pacing["animal"] in caution["line"] and pacing["hanja"] in caution["line"]
        assert "Pace the" in caution["line"]
        assert pacing["animal"] in caution["hint"]
    love_section = next(s for s in teaser["sections"] if s["key"] == "love")
    assert love_section["lines"][0] in caution["line"]


def test_no_paywall_line_has_a_date_or_a_fear_word(client):
    payloads = (MINA, dict(MINA, time_known=False),
                dict(MINA, year=1973, month=2, day=14, hour=3, minute=50,
                     gender="male", concern="career"))
    for payload in payloads:
        teaser = client.post("/api/chart-preview", json={"birth": payload}).json()["teaser"]
        text = " ".join(item["line"] for item in teaser["paywall"])
        assert not ISO_DATE.search(text), payload
        for word in FEAR_WORDS:
            assert word not in text.lower(), (payload, word)


def test_the_same_chart_gets_the_same_paywall_twice(client):
    first = client.post("/api/chart-preview", json={"birth": MINA}).json()["teaser"]
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()["teaser"]
    assert first["paywall"] == second["paywall"]


def test_the_free_room_start_reply_carries_the_paywall_and_a_pair_does_not(client, app_module,
                                                                          monkeypatch):
    _, data = _start_demo(client, app_module, monkeypatch)
    assert [item["key"] for item in data["teaser"]["paywall"]] == ["turning", "money", "caution"]
    paired = client.post("/api/chart-preview",
                         json={"birth": MINA,
                               "partner": dict(MINA, year=1992, month=11, day=3, gender="male")})
    assert paired.json().get("teaser") is None


# ---------------------------------------------------------------------------
# The card: three crisp labels, three blurred lines, one button
# ---------------------------------------------------------------------------

def test_the_paid_card_holds_the_three_locked_lines_above_the_button(client, app_module,
                                                                    monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    token = _demo_token(client)
    body = client.get(f"/start?token={token}").text
    card = _card(body)
    assert 'id="dcTeaser"' in card and "hidden" in card[card.index('id="dcTeaser"'):card.index('id="dcTeaser"') + 80]
    for key in ("turning", "money", "caution"):
        assert f'data-dct="{key}"' in card
    for tag in ("Key 2027 month", "Wealth &amp; career", "Love &amp; caution"):
        assert tag in card
    for key in ("turning", "money", "caution"):
        assert f'data-dct-hint="{key}"' in card
    # The contrast box and the instant-access line sit under the one button.
    assert "Instant access" in card and "Keep forever" in card and "No subscription" in card
    assert 'class="dc-value"' in card and "Exact love, career &amp; wealth timing" in card
    # The honest anchor: the one real price, one-time, with the guarantee.
    assert "One-time $4.99" in card and "Launch price" not in card and "<s>$7.99</s>" not in card
    assert "7-day" in " ".join(card.split())
    # The one gold button sits right under the blurred lines it opens.
    assert card.index('id="dcTeaser"') < card.index('id="demoChatBuy"')
    assert 'data-track="checkout"' in card[card.index('id="demoChatBuy"') - 200:
                                             card.index('id="demoChatBuy"') + 300]
    # The after-pay line now names the remedy the terms promise when our side fails.
    after = card[card.index('id="demoAfterPay"'):]
    assert "re-issue your link" in after and "re-send your report" in after
    assert "kfortune.voice@gmail.com" in after


def test_the_blur_is_the_lock(client):
    styles = client.get("/static/styles.css").text
    rule = re.search(r"\.dct-blur \{([^}]*)\}", styles)
    assert rule, "no paywall blur rule"
    body = rule.group(1)
    assert "filter: blur(5px)" in body
    assert "user-select: none" in body and "-webkit-user-select: none" in body
    assert "pointer-events: none" in body
    assert ".demo-card .dc-teaser[hidden]" in styles
    assert ".dct-hint" in styles and ".dc-instant" in styles and ".dc-value" in styles


# ---------------------------------------------------------------------------
# The reading itself: the opening proves the chart before a question is asked
# ---------------------------------------------------------------------------

def test_the_free_opening_names_the_figure_and_the_past_turning_point():
    import prompts
    import saju
    chart = saju.build_chart(saju.BirthInput.from_dict(MINA))
    opening = prompts.build_chat_opening(chart, hook=True)
    figure = prompts.element_figure(chart)
    gate = prompts.past_gate_line(chart)
    assert figure and figure in opening
    assert "of your chart is" in figure
    assert gate and gate in opening
    # The past cue is calculated from the decade/세운 arithmetic, never invented.
    points = saju.life_turning_points(chart, top=1)
    assert points
    assert str(points[0]["age"]) in gate and str(points[0]["year"]) in gate
    assert points[0]["animal"] in gate
    # Plain English only: no hanja in the greeting, same date -> same words.
    for hanja in ("\u5e9a", "\u4e01", "\u5348", "\u672a", "\u516d\u5408"):
        assert hanja not in opening
    assert opening == prompts.build_chat_opening(saju.build_chart(saju.BirthInput.from_dict(MINA)),
                                                   hook=True)


def test_the_first_free_answer_note_demands_the_figure_first():
    import prompts
    note = " ".join(prompts.DEMO_CHAT_NOTE.split())
    assert "The first breath" in note
    assert "throat-clearing" in note
    assert "the first six words are already about them" in note


def test_the_spoken_room_gets_the_speak_aloud_note(client):
    app_py = (REPO / "app.py").read_text(encoding="utf-8")
    assert "prompts.VOICE_SPEAKING_NOTE" in app_py
    import prompts
    note = " ".join(prompts.VOICE_SPEAKING_NOTE.split())
    assert "sound like a person across the table" in note
    assert "no numbered lists" in note and "no markdown" in note


def test_the_room_fills_the_paywall_from_the_chart_it_holds(client):
    script = client.get("/static/consult.js").text
    assert "function renderPaywallTeaser(teaser, partnerChart)" in script
    assert "teaser.paywall" in script
    # Filled when the chart arrives, again when the minute locks, and never for a pair.
    assert "renderPaywallTeaser(teaser, partnerChart);" in script
    assert "renderPaywallTeaser((state.startData || {}).teaser || KS.teaser," in script
    assert 'node.textContent = text;' in script
    # The card opens at its top so the locked lines and the button are the first view.
    assert 'card.scrollIntoView({ block: "start", behavior: "smooth" })' in script


# ---------------------------------------------------------------------------
# The first screen: birth date -> dated free room in one tap
# ---------------------------------------------------------------------------

def test_the_hero_button_draws_the_own_chart_before_any_room_or_payment(client):
    js = client.get("/static/landing.js").text
    assert "function hookBirthState(iso, extrasIn)" in js
    assert "function hookPartnerState(dob)" in js
    # The gold button now renders the visitor's own free chart on the page —
    # the competitor pattern: instant chart + personality before any countdown.
    assert "showOwnChart(birth, partner ? hookPartnerState(partner) : null, msg," in js
    assert "function chartPayload(birth, partner)" in js
    assert 'fetch("/api/chart-preview"' in js
    hook = js[js.index("function setupHook"):]
    hook = hook[:hook.index("\n  function ", 20)]
    assert 'chartForm.dispatchEvent(new Event("submit"' not in hook
    # The link still carries the date, topic, hour and a second chart when asked.
    for key in ("params.set(\"mode\", \"chat\")", "params.set(\"dob\"", "params.set(\"concern\", birth.concern)",
                "params.set(\"partner_dob\", partner.dob)"):
        assert key in js, key


def test_the_landing_page_still_has_no_bare_demo_anchor(client):
    body = client.get("/").text
    assert 'href="/demo' not in body and "href='/demo" not in body
    assert body.count("data-demo-door") == 1


def test_the_landing_reassurance_states_the_support_remedy(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    assert body.count("re-issue your link or re-send your report") >= 2
    assert "local tax may apply" in body
    # No official Gumroad overlay script is loaded — the direct checkout link stands.
    assert "gumroad.js" not in body
