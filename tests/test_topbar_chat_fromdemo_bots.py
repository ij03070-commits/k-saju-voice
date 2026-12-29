"""Three conversion fixes of 2026-12-28 12:30, pinned:

1. The topbar "Start a 60-second free chat" on the two guide tool pages
   (/bazi-calculator, /bazi-compatibility) was an <a href="/#chart"> (the couple
   page: /?mode=couple#chart) — the label promised a chat, the destination was
   the home page's chart card. On a desktop, where the topbar button is shown,
   a reader who pressed it left the page for another page's form. It is now
   #topFreeChat, a button wired in guide_chart.js to the same dated
   /demo?mode=chat room the card's door opens — with a chart already drawn or a
   date just typed — and with no usable date it marks #birthDate and says so.

2. A date-less /demo or /demo-room hit is redirected to /?from=demo#hook, but
   the home page ignored `from=demo`: the visitor who tapped a free-chat link
   saw the ordinary hero and the gold button drew a chart (jumping to the chart
   card 18,000px below). With from=demo the hero says the chat is one date
   away, the button reads "Start my free 60-second chat →", and a submit opens
   the dated room straight away.

3. analytics._BOT_MARKERS named the in-app browsers (whatsapp, telegram,
   twitter, reddit, pinterest, linkedin, discord, slack, skype) by a bare word
   they share with their own link-preview crawler, so a reader inside those
   apps was filed as a bot. Only the crawlers are bots now.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")
OTHER_GUIDES = ("/2027-fire-goat-bazi", "/day-master")

WHATSAPP_ANDROID_INAPP = (
    "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.6478.186 Mobile Safari/537.36 WhatsApp/2.24.13.79")
TWITTER_IPHONE_INAPP = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Twitter for iPhone/10.52")
TELEGRAM_ANDROID_INAPP = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Mobile Safari/537.36 Telegram 10.9.1")
TELEGRAM_IOS_INAPP = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Telegram-iOS/10.9")
REDDIT_IPHONE_INAPP = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Reddit/Version 2024.26.0/Build 613942")
PINTEREST_ANDROID_INAPP = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Mobile Safari/537.36 Pinterest for Android/12.14.0")
LINKEDIN_IPHONE_INAPP = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 LinkedInApp/9.28.0")
DISCORD_ANDROID_INAPP = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Mobile Safari/537.36 Discord/240.10")
SLACK_ANDROID_INAPP = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Mobile Safari/537.36 Slack/24.06.10")

CRAWLERS = (
    "WhatsApp/2.19.81 A",
    "Twitterbot/1.0",
    "TelegramBot (like TwitterBot)",
    "LinkedInBot/1.0 (compatible; Mozilla/5.0; Apache-HttpClient +http://www.linkedin.com)",
    "Pinterest/0.2 (+http://www.pinterest.com/bot.html)",
    "Discordbot/2.0; +https://discordapp.com",
    "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
    "Mozilla/5.0 (Windows NT 6.1; WOW64) SkypeUriPreview Preview/0.5",
)


def _topbar(body: str) -> str:
    start = body.index('<header class="topbar">')
    return body[start:body.index("</header>", start)]


# ---------------------------------------------------------------------------
# 1) The tool pages' topbar chat door is the chat, not a link home
# ---------------------------------------------------------------------------

def test_the_tool_page_topbar_chat_is_a_real_door(client):
    for path in TOOL_PAGES:
        bar = _topbar(client.get(path).text)
        assert bar.count('id="topFreeChat"') == 1, path
        assert "Start a 60-second free chat" in bar, path
        assert 'type="button"' in bar, path
        # The old mismatch: the same label as a link to another page's chart.
        assert 'href="/#chart"' not in bar, path
        assert 'href="/?mode=couple#chart"' not in bar, path
        # Its press is counted as the free-chat door, like the card's door.
        assert 'data-track="demo-chat"' in bar, path
        # Still no /demo address written in the HTML (a crawler must not mint one).
        assert "/demo?" not in bar, path


def test_the_other_guides_topbar_chat_link_opens_the_free_chat_hero(client):
    for path in OTHER_GUIDES:
        bar = _topbar(client.get(path).text)
        assert "topFreeChat" not in bar, path
        # The label promised a chat; the link is now the hero's free-chat mode
        # (from=demo), which asks for one date and opens the typed 60-second room.
        assert 'href="/?from=demo#hook">Start a 60-second free chat</a>' in bar, path
        assert 'href="/#chart">Start a 60-second free chat</a>' not in bar, path
        assert "/demo?" not in bar, path


def test_the_guide_script_wires_the_topbar_door():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    assert '$("#topFreeChat")' in js
    block = js[js.index('const topFree = $("#topFreeChat");'):]
    block = block[:block.index("\n    }", block.index("addEventListener"))]
    # A drawn chart, or a date just typed, opens the very same room door.
    assert "if (lastBirth) { openCardFreeChat(); return; }" in block
    assert "countFreeChat();" in block
    assert "window.location.href = freeChatHref(birth, partner);" in block
    assert "birth.year >= 1900 && birth.year <= 2050" in block
    # No usable date: the shared one-tap date sheet opens — never silence.
    assert "askBirthForChat();" in block
    sheet = js[js.index("const askBirthForChat = () => {"):js.index("const openCardFreeChat = () => {")]
    assert "dateSheet.open({" in sheet and 'mode: "chat"' in sheet
    # Typing again clears the mark.
    pair = js[js.index("function wireDatePair("):]
    pair = pair[:pair.index("function wireChoice(")]
    assert 'text.removeAttribute("aria-invalid");' in pair


def test_the_tool_page_marks_the_date_field_in_cinnabar():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert '.seo-tool-page .date-input input[aria-invalid="true"],' in css
    assert '.seo-tool-page .date-input input[aria-invalid="true"]:focus {' in css


# ---------------------------------------------------------------------------
# 2) The home page honours ?from=demo: the chat is one date away
# ---------------------------------------------------------------------------

def test_a_date_less_demo_hit_still_lands_on_the_hero_form(client):
    response = client.get("/demo-room", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/?from=demo#hook"


def test_the_home_hero_turns_from_demo_into_a_chat_door(client):
    js = client.get("/static/landing.js").text
    hook = js[js.index("function setupHook()"):]
    assert 'new URLSearchParams(window.location.search).get("from") === "demo"' in hook
    assert 'cta.dataset.soloMain = "Start my free 60-second chat →";' in hook
    assert 'cta.dataset.pairMain = "Start our free 60-second chat →";' in hook
    assert ("Your free 60-second chat is one date away — enter your birth date and "
            "tap the button to open the room.") in hook
    submit = hook[hook.index('form.addEventListener("submit"'):]
    # Submitting with from=demo opens the dated room, not the chart card.
    assert "if (fromDemo) {" in submit
    demo_block = submit[submit.index("if (fromDemo) {"):]
    demo_block = demo_block[:demo_block.index("return;") + len("return;")]
    assert "openRoomFrom(birth, partner ? hookPartnerState(partner) : null);" in demo_block
    assert "showOwnChart" not in demo_block
    # The ordinary home submit is untouched: it still draws the chart card.
    assert "showOwnChart(birth, partner ? hookPartnerState(partner) : null, msg," in submit


def test_the_home_hero_template_still_carries_the_solo_and_pair_labels(client):
    body = client.get("/").text
    assert 'data-solo-main="See My Free 2027 Chart →"' in body
    assert 'data-pair-main="See Our 2027 Compatibility Chart →"' in body


# ---------------------------------------------------------------------------
# 3) In-app browsers are people; their link-preview crawlers stay bots
# ---------------------------------------------------------------------------

def test_in_app_browsers_are_people_not_bots():
    import analytics
    for ua in (WHATSAPP_ANDROID_INAPP, TWITTER_IPHONE_INAPP, TELEGRAM_ANDROID_INAPP,
               TELEGRAM_IOS_INAPP, REDDIT_IPHONE_INAPP, PINTEREST_ANDROID_INAPP,
               LINKEDIN_IPHONE_INAPP, DISCORD_ANDROID_INAPP, SLACK_ANDROID_INAPP):
        assert analytics.is_bot(ua) is False, ua


def test_the_link_preview_crawlers_are_still_bots():
    import analytics
    for ua in CRAWLERS:
        assert analytics.is_bot(ua) is True, ua


def test_a_whatsapp_in_app_reader_reaches_the_human_funnel(client):
    client.get("/", headers={"user-agent": WHATSAPP_ANDROID_INAPP})
    block = client.get("/health").json()["analytics"]["today"]
    assert block["home_views"] == 1 == block["human_views"]
    assert block["bot_views"] == 0


def test_a_whatsapp_link_preview_stays_in_the_bot_bucket(client):
    client.get("/", headers={"user-agent": "WhatsApp/2.19.81 A"})
    block = client.get("/health").json()["analytics"]["today"]
    assert block["human_views"] == 0
    assert block["bot_views"] == 1
