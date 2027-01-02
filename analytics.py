"""Visit metering — how many people arrive, how far they get, and where they stop.

Two questions this answers, and nothing else: is anybody coming, and does the
money leak at the checkout? It counts anonymous steps (a page was served, a demo
started, a checkout button was pressed, a payment ping landed) per day.

What is never written down: no IP address, no hashed IP, no email, no name, no
user agent, no cookie or visitor id. An arrival keeps at most the short name of
where it came from — `ref:quora.com`, `ref:t.co`, `ref:direct` — never the
referrer URL, its path or its query string. A row in `events` is only "this step
happened N times on this day, on this route" — that is the whole record.

Failure is contained: every call is wrapped, and callers schedule it after the
response, so a broken counter can never change what a visitor gets.
"""

from __future__ import annotations

import logging
import re
from datetime import timedelta
from typing import Any, Optional
from urllib.parse import urlsplit

import store

log = logging.getLogger("ksaju.analytics")

# Event names. Page views share one name and are told apart by their route.
VIEW = "view"                          # a page was served (path: the route)
CHART_PREVIEW = "chart_preview"        # the free chart was calculated
DEMO_START = "demo_start"              # a free 1-minute demo link was issued
DEMO_NO_DATE = "demo_no_date"          # a free door opened with no usable birth date (crawler / stale link)
DEMO_PLAY = "demo_play"                # the free room actually opened
PAID_START = "paid_start"              # a paid room actually opened
CHECKOUT_CLICK = "checkout_click"      # the Gumroad buy button was pressed
TALISMAN_CHECKOUT_CLICK = "talisman_checkout_click"   # a charm's own buy button
PAY_PING = "pay_ping"                   # a reading payment was confirmed
EXTEND_CHECKOUT_CLICK = "extend_checkout_click"   # the paid-continuation button
EXTEND_PING = "extend_ping"            # a continuation payment was confirmed

# Which door a reading was opened through. The room can switch between the two
# at any moment; this records only how the visitor chose to begin, so "nobody
# wants to speak" can be told apart from "nobody arrives at all".
CHAT_START = "chat_start"              # a reading begun by typing
VOICE_START = "voice_start"            # a reading begun by speaking
CHAT_MESSAGE = "chat_messages"         # one message typed into the room's box
# The landing page's quieter door: the press that opens the free typed preview.
# Counted so "nobody takes the free question" can be told apart from "nobody sees it".
DEMO_CHAT_CLICK = "demo_chat_click"
# The 2027-01-02 UX funnel (P1–P3): the first-screen steps before a chart exists.
# Each is a count only — the page's short token rides along, never an identity.
HOOK_DOB_FOCUS = "hook_dob_focus"      # the first-screen birth-date field was tapped / focused
DOB_SHEET_OPEN = "dob_sheet_open"      # the one-tap year / month / day sheet opened
SAMPLE_CHART_OPEN = "sample_chart_open"  # "Try a sample chart" drew the 1992-05-18 sample
TOP_CTA_CLICK = "top_cta_click"        # the reading card's top $4.99 door was pressed

# The only names a browser may report through POST /api/track, and the route each
# one is filed under. A whitelist, so nothing a visitor sends can become a row.
TRACKABLE = {CHECKOUT_CLICK: "/", EXTEND_CHECKOUT_CLICK: "/start", CHAT_MESSAGE: "/start",
             DEMO_CHAT_CLICK: "/", TALISMAN_CHECKOUT_CLICK: "/",
             HOOK_DOB_FOCUS: "/", DOB_SHEET_OPEN: "/", SAMPLE_CHART_OPEN: "/",
             TOP_CTA_CLICK: "/"}

# The browser-reported steps that also say which page they happened on (the
# same short tokens a checkout click sends). Anything unreadable is filed as
# `other`; a beacon without a token keeps the event's own route.
PAGE_TOKEN_EVENTS = frozenset({CHECKOUT_CLICK, HOOK_DOB_FOCUS, DOB_SHEET_OPEN,
                               SAMPLE_CHART_OPEN, TOP_CTA_CLICK})

# A checkout click can say which page it was pressed on. Only these short names
# are accepted from the beacon and folded to a route here; anything unreadable
# is filed as `other` (and a beacon with no page at all keeps `/`, the old way).
CHECKOUT_PAGES = {
    "home": "/",
    "room": "/start",
    "calculator": "/bazi-calculator",
    "compatibility": "/bazi-compatibility",
    "fire-goat": "/2027-fire-goat-bazi",
    "day-master": "/day-master",
    "other": "/other",
}


def checkout_route(page: str = "") -> str:
    """The route a checkout click is filed under: a known page, `other`, or `/`."""
    token = (page or "").strip().lower()
    if not token:
        return "/"
    return CHECKOUT_PAGES.get(token, "/other")


def page_route(page: str = "", default: str = "/") -> str:
    """The route a page-token event is filed under — the token wins when it is known."""
    token = (page or "").strip().lower()
    if not token:
        return default
    return CHECKOUT_PAGES.get(token, "/other")


# The pages that draw the free chart in place: the home page and the two guide
# tools. A chart_preview row is filed under the page it was drawn on (from the
# request's own Referer path) so /stats can say which landing converts; the
# funnel totals count every chart_preview whatever its path.
CHART_PAGES = {
    "/": "/",
    "/bazi-calculator": "/bazi-calculator",
    "/bazi-compatibility": "/bazi-compatibility",
}


def chart_route(referer: str = "", page: str = "") -> str:
    """The page a free chart was drawn on.

    The page's own short token (the same names the checkout beacon uses:
    `home`, `calculator`, `compatibility`) wins when the request carries one,
    so a browser that strips the Referer for privacy no longer files a
    calculator or couple chart under the home page. Without a token the route
    comes from the Referer path, and with neither it is the home page.
    """
    token = (page or "").strip().lower()
    if token:
        route = CHECKOUT_PAGES.get(token, "")
        if route in CHART_PAGES:
            return route
    if not referer:
        return "/"
    try:
        path = urlsplit(referer).path or "/"
    except ValueError:
        return "/"
    return CHART_PAGES.get(path.rstrip("/") or "/", "/")


# Why a step was kept out of the human funnel. Both are still counted — in their
# own table — so "nobody came" can be told apart from "only machines came".
KIND_BOT = "bot"            # a crawler, a link preview, a scripted client
KIND_TEST = "test"          # our own probe: X-KSaju-Test: 1, ?internal=1, or an is_test session
SKIP_HEADER = "x-ksaju-test"
SKIP_QUERY = "internal"

# What a header or query flag has to say to mean "this is one of our own checks".
_TRUTHY = frozenset({"1", "true", "yes", "y", "on"})


def is_probe(test_header: str = "", internal_query: str = "") -> bool:
    """True when a request marks itself as our own check, not a visitor."""
    return ((test_header or "").strip().lower() in _TRUTHY
            or (internal_query or "").strip().lower() in _TRUTHY)

# Click-tracking has to be cheap to serve and impossible to inflate from one
# connection beyond the per-connection ceiling the endpoint applies. A typed
# message gets its own, looser bucket: one reading can hold more messages than
# a visitor presses buy buttons, and a chat counted as a click would stop halfway.
TRACK_LIMIT_PER_HOUR = 30
MESSAGE_LIMIT_PER_HOUR = 120

# Substrings that mean "a machine, not a reader". Deliberately broad: an
# undercount from a stripped user agent is cheaper than counting crawlers and
# chat previews as visitors, and a human browser always sends one of the rest.
#
# Quora is named by its two crawlers, never by the bare word: Quora is the
# site's largest arrival source, and a reader who taps a link inside the Quora
# app arrives in its in-app browser, whose user agent is
# `Quora 8.4.30 rv:3230 env:prod (iPhone14,7; iOS 18.0.1; en_IN) AppleWebKit…`
# (Android: `Quora 3.2.30 rv:2609.0 env:prod wv:129.0.6668.100 (…; Android OS 14)`).
# The bare marker `quora` filed every one of those people as a bot until 12-27.
# Quora's own fetchers still say Quora-Bot/1.0 or Quora Link Preview/1.0.
_BOT_MARKERS = (
    "bot", "crawl", "spider", "slurp", "scrap", "archiver", "preview", "fetch",
    "monitor", "uptime", "pingdom", "lighthouse", "headless", "phantom",
    "python", "curl", "wget", "httpie", "httpx", "aiohttp", "go-http-client",
    "java/", "okhttp", "axios", "node-fetch", "libwww", "guzzle",
    "powershell", "winhttp", "playwright", "puppeteer", "selenium", "webdriver",
    "scrapy", "facebookexternalhit", "embedly",
    "quora-bot", "quora link preview",
    "twitterbot", "telegrambot", "redditbot", "linkedinbot", "slackbot", "discordbot",
    "xing", "ahrefs", "semrush", "mj12", "dotbot", "dataforseo", "zgrab",
    "masscan", "nmap", "nuclei", "censys", "netcraft", "expanse", "shodan",
    "google-inspectiontool", "googleother", "adsbot", "mediapartners",
    "yandex", "baidu", "sogou", "bytespider", "petal", "applebot", "bing",
    "duckduck", "gptbot", "claude", "anthropic", "perplexity", "ccbot", "cohere",
)


def is_bot(user_agent: str) -> bool:
    """True when this request is plausibly not a person reading the page."""
    ua = (user_agent or "").strip().lower()
    if not ua:
        # A browser always identifies itself; no user agent at all is a script.
        return True
    if any(marker in ua for marker in _BOT_MARKERS):
        return True
    # WhatsApp's link preview fetcher is a bare `WhatsApp/2.19.81 A` with no
    # browser engine. The WhatsApp in-app browser on Android is a WebView:
    # `Mozilla/5.0 (Linux; Android …) … Chrome/… Mobile Safari/… WhatsApp/2.23`.
    # It was filed as a bot by the bare word `whatsapp` until 12-28, along with
    # the other in-app browsers (Twitter/X, Telegram, Reddit, Pinterest,
    # LinkedIn, Discord, Slack) that share a word with their link-preview bot.
    # Those bots still say `bot` (`Twitterbot`, `TelegramBot`, `LinkedInBot`,
    # `Slackbot-LinkExpanding`, `Discordbot`, `Pinterest/0.2 …/bot.html`) or
    # `preview` (`SkypeUriPreview`); a reader inside the app is a person.
    if "whatsapp" in ua and "mozilla" not in ua:
        return True
    return False


def note(user_agent: str, name: str, path: str = "", internal: bool = False,
         machine: bool = False) -> bool:
    """Count one step. Never raises: a lost count is the only possible outcome.

    Only a person's step reaches the funnel (`events`). A crawler's, one of
    our own probes (`internal=True`), or a request whose own shape says no
    person opened it (`machine=True`: a HEAD probe, a browser's prefetch or
    prerender of a link) is counted apart in `skipped_events` under its own
    kind — never in `events`, so the funnel and every old total stay what they
    were, and a prefetched door link can never read as a tap.
    """
    try:
        if internal:
            store.record_skipped_event(KIND_TEST, name, path)
            return False
        if machine or is_bot(user_agent):
            store.record_skipped_event(KIND_BOT, name, path)
            return False
        store.record_event(name, path)
        return True
    except Exception as exc:  # noqa: BLE001 — metering must not break a page
        log.warning("Visit counter skipped %s %s: %s", name, path or "-", exc)
        return False


# Arrivals are filed as `ref:<source>` on the landing route, e.g. `ref:quora.com`,
# `ref:t.co`, `ref:direct`. Only that short name is kept — never the referrer URL,
# its path, its query string or anything a visitor typed.
REFERRAL = "ref:"
REFERRAL_PATH = "/"
SOURCE_MAX = 32

# Lowercase letters, digits, dot and hyphen; everything else is dropped, so no
# value a visitor can send ever becomes part of a name.
_SOURCE_CLEAN = re.compile(r"[^a-z0-9.\-]")

# One bucket per acquisition source. A host is folded to the short key below, and
# a bare utm_source ("quora") folds to the same key as its host ("quora.com"),
# so the two roads into the site are counted together.
_KNOWN_HOSTS = {
    "quora.com": "quora.com",
    "t.co": "t.co",
    "x.com": "x.com",
    "twitter.com": "x.com",
    "youtube.com": "youtube.com",
    "youtu.be": "youtube.com",
    "reddit.com": "reddit.com",
    "medium.com": "medium.com",
    "neeed.directory": "neeed.directory",
    "fazier.com": "fazier.com",
    "producthunt.com": "producthunt.com",
    "news.ycombinator.com": "news.ycombinator.com",
    "linkedin.com": "linkedin.com",
    "lnkd.in": "linkedin.com",
    "facebook.com": "facebook.com",
    "fb.com": "facebook.com",
    "instagram.com": "instagram.com",
    "threads.net": "threads.net",
    "tiktok.com": "tiktok.com",
    "pinterest.com": "pinterest.com",
    "substack.com": "substack.com",
    "bing.com": "bing.com",
    "duckduckgo.com": "duckduckgo.com",
    "yahoo.com": "yahoo.com",
    "naver.com": "naver.com",
    "daum.net": "daum.net",
    "brunch.co.kr": "brunch.co.kr",
}
_KNOWN_KEYS = tuple(sorted(_KNOWN_HOSTS, key=len, reverse=True))

_KNOWN_NAMES = {
    "quora": "quora.com", "reddit": "reddit.com", "youtube": "youtube.com",
    "twitter": "x.com", "x": "x.com", "tiktok": "tiktok.com",
    "google": "google.com", "medium": "medium.com", "producthunt": "producthunt.com",
    "hackernews": "news.ycombinator.com", "hn": "news.ycombinator.com",
    "linkedin": "linkedin.com", "facebook": "facebook.com", "fb": "facebook.com",
    "instagram": "instagram.com", "threads": "threads.net",
    "pinterest": "pinterest.com", "substack": "substack.com",
    "neeed": "neeed.directory", "fazier": "fazier.com",
    "bing": "bing.com", "duckduckgo": "duckduckgo.com", "yahoo": "yahoo.com",
    "naver": "naver.com", "daum": "daum.net", "brunch": "brunch.co.kr",
}
# Second-level labels that belong to the domain, not to a subdomain.
_SECOND_LEVEL = {"co.kr", "or.kr", "go.kr", "ne.kr", "ac.kr", "pe.kr",
                 "co.uk", "org.uk", "com.au", "co.jp", "ne.jp", "co.nz", "com.br"}


def _bare_host(value: str) -> str:
    """A hostname with its port and the usual front labels (www, m, l, amp) gone."""
    host = (value or "").strip().lower().strip(".")
    if ":" in host:
        host = host.rsplit(":", 1)[0]
    for prefix in ("www.", "m.", "l.", "lm.", "amp."):
        if host.startswith(prefix):
            host = host[len(prefix):]
            break
    return host


def _host_of(url: str) -> str:
    try:
        return urlsplit((url or "").strip()).hostname or ""
    except ValueError:
        return ""


def _clean_source(raw: str) -> str:
    return _SOURCE_CLEAN.sub("", (raw or "").strip().lower())[:SOURCE_MAX]


def _canonical_host(hostname: str) -> str:
    """The short name a referrer host is counted under."""
    host = _bare_host(hostname)
    if not host:
        return ""
    # Every google.<tld> is one source.
    if host.startswith("google.") or ".google." in host:
        return "google.com"
    for key in _KNOWN_KEYS:
        if host == key or host.endswith("." + key):
            return _KNOWN_HOSTS[key]
    parts = host.split(".")
    keep = 3 if len(parts) >= 3 and ".".join(parts[-2:]) in _SECOND_LEVEL else 2
    return _clean_source(".".join(parts[-keep:]))


def referral_source(referer: str = "", utm_source: str = "", host: str = "",
                    base_url: str = "") -> str:
    """Where an arrival came from, as one short anonymous name.

    `utm_source` wins when it is present and cleanable; otherwise the `Referer`
    header's hostname, folded to a representative domain; otherwise `direct`.
    Returns "" when the arrival is our own page (not an acquisition at all), so
    the caller counts nothing.
    """
    own = {_bare_host(host), _bare_host(_host_of(base_url))}
    own.discard("")

    utm = _clean_source(utm_source)
    if utm:
        return _KNOWN_NAMES.get(utm, utm)
    if (utm_source or "").strip():
        return ""              # a source we cannot read is never called direct

    if not (referer or "").strip():
        return "direct"

    hostname = _bare_host(_host_of(referer))
    if not hostname:
        return "direct"        # a scheme we cannot read (an app, a data: page)
    if hostname in own or any(hostname.endswith("." + one) for one in own):
        return ""              # we sent ourselves here: not a new source
    source = _canonical_host(hostname)
    return "" if source in own else (source or "direct")


def note_referral(user_agent: str, referer: str = "", utm_source: str = "",
                  host: str = "", base_url: str = "", internal: bool = False,
                  machine: bool = False) -> Optional[str]:
    """Count one anonymous arrival source for the day. Never raises."""
    try:
        if internal or machine or is_bot(user_agent):
            return None
        source = referral_source(referer, utm_source, host, base_url)
        if not source:
            return None
        store.record_event(REFERRAL + source, REFERRAL_PATH)
        return source
    except Exception as exc:  # noqa: BLE001 — metering must not break a page
        log.warning("Referrer counter skipped: %s", exc)
        return None


def referrers(rows: list[dict[str, Any]], limit: int = 10) -> dict[str, int]:
    """Top arrival sources in these rows, biggest first."""
    totals: dict[str, int] = {}
    for row in rows:
        name = str(row["name"])
        if name.startswith(REFERRAL):
            source = name[len(REFERRAL):]
            totals[source] = totals.get(source, 0) + int(row["count"])
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return dict(ranked[:limit])


def _today() -> str:
    return store.now().strftime("%Y-%m-%d")


def _sum(rows: list[dict[str, Any]], name: str, path: Optional[str] = None) -> int:
    return sum(int(row["count"]) for row in rows
               if row["name"] == name and (path is None or row["path"] == path))


def start_counters(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Readings begun by typing or by speaking, and messages typed in the room."""
    return {
        "chat_starts": _sum(rows, CHAT_START),
        "voice_starts": _sum(rows, VOICE_START),
        "chat_messages": _sum(rows, CHAT_MESSAGE),
    }


def landing_views(rows: list[dict[str, Any]]) -> int:
    """Human views of every page a visitor can land on: the home page and the
    guide/tool pages (the room /start and the continuation page are not
    arrivals). `human_views` / `home_views` keep their old meaning — the home
    page alone — so the tool-page arrivals a Quora link brings are visible here."""
    return sum(int(row["count"]) for row in rows
               if row["name"] == VIEW and row.get("path") not in ("/start", "/extend"))


# The landings /health names one by one — a whitelist of route names only: the
# home page, the two tool pages, the 2027 guide and the day-master hub. The ten
# day-master guides share one bucket (`/day-master/*`); any other path is counted
# only in `other`, never named. No query string, token or visitor input can
# appear here: the stored path is the server's own route.
LANDING_PATHS = ("/", "/bazi-calculator", "/bazi-compatibility",
                 "/2027-fire-goat-bazi", "/day-master")
DAY_MASTER_BUCKET = "/day-master/*"
OTHER_PATH = "other"
PATH_BUCKETS = (*LANDING_PATHS, DAY_MASTER_BUCKET, OTHER_PATH)


def path_bucket(path: str = "") -> str:
    """The whitelisted bucket a route falls in: a known landing, day-master/*, or other."""
    clean = (path or "/").strip().rstrip("/") or "/"
    if clean in LANDING_PATHS:
        return clean
    if clean.startswith("/day-master/") and len(clean) > len("/day-master/"):
        return DAY_MASTER_BUCKET
    return OTHER_PATH


def path_breakdown(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Per-landing anonymous counts: human views and free charts, by whitelisted route.

    Views are the same human `view` rows `landing_views` adds up (the room and
    the continuation page are not arrivals), so the buckets' views sum to
    `landing_views`. chart_previews are filed under the page that drew them
    (`chart_route`). Every bucket is always present, zeros included.
    """
    out: dict[str, dict[str, int]] = {name: {"views": 0, "chart_previews": 0}
                                      for name in PATH_BUCKETS}
    for row in rows:
        name = row["name"]
        count = int(row["count"])
        if name == VIEW:
            path = row.get("path") or "/"
            if path in ("/start", "/extend"):
                continue
            out[path_bucket(path)]["views"] += count
        elif name == CHART_PREVIEW:
            out[path_bucket(row.get("path") or "/")]["chart_previews"] += count
    return out


def funnel(rows: list[dict[str, Any]]) -> dict[str, int]:
    """The funnel in the order a visitor walks it."""
    return {
        "home_views": _sum(rows, VIEW, "/"),
        "room_views": _sum(rows, VIEW, "/start"),
        "chart_previews": _sum(rows, CHART_PREVIEW),
        "demo_starts": _sum(rows, DEMO_START),
        # A /demo hit that arrived without a usable birth date: a crawler that
        # followed a stale link, or a bookmark from before the dated door. Kept
        # beside demo_starts so the funnel can tell those hits from people.
        "demo_no_date": _sum(rows, DEMO_NO_DATE),
        "demo_plays": _sum(rows, DEMO_PLAY),
        "paid_starts": _sum(rows, PAID_START),
        **start_counters(rows),
        "checkout_clicks": _sum(rows, CHECKOUT_CLICK),
        "talisman_checkout_clicks": _sum(rows, TALISMAN_CHECKOUT_CLICK),
        "paid_pings": _sum(rows, PAY_PING),
        "extend_checkout_clicks": _sum(rows, EXTEND_CHECKOUT_CLICK),
        "extend_pings": _sum(rows, EXTEND_PING),
    }


def _kind_rows(rows: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("kind") == kind]


def skipped_funnel(rows: list[dict[str, Any]], kind: str) -> dict[str, int]:
    """The same steps the human funnel counts, for the traffic it left out."""
    picked = _kind_rows(rows, kind)
    return {
        "views": _sum(picked, VIEW, "/"),
        "room_views": _sum(picked, VIEW, "/start"),
        "chart_previews": _sum(picked, CHART_PREVIEW),
        "demo_starts": _sum(picked, DEMO_START),
        "demo_no_date": _sum(picked, DEMO_NO_DATE),
        "demo_plays": _sum(picked, DEMO_PLAY),
        "checkout_clicks": _sum(picked, CHECKOUT_CLICK),
        "pay_pings": _sum(picked, PAY_PING),
        "total": sum(int(row["count"]) for row in picked),
    }


def checkout_by_page(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Checkout clicks grouped by the page whose button was pressed."""
    totals: dict[str, int] = {}
    for row in rows:
        if row["name"] == CHECKOUT_CLICK:
            page = row["path"] or "/"
            totals[page] = totals.get(page, 0) + int(row["count"])
    return dict(sorted(totals.items(), key=lambda item: (-item[1], item[0])))


# The short doors an offer written outside the site opens (`/go/voice`,
# `/go/couple`, `/go/talisman`). /health names them one by one so a DM or answer
# link's own taps can be read apart from the buttons on our pages; anything
# else under /go/ is only counted as `other`. Only the server's own door name is
# ever a key — never the utm values the link carried.
DOOR_PREFIX = "/go/"
DOOR_SLUGS = ("voice", "couple", "talisman")
DOOR_OTHER = "other"
DOOR_BUCKETS = (*DOOR_SLUGS, DOOR_OTHER)


def door_breakdown(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Human checkout clicks through the /go/ doors, one count per door name."""
    out: dict[str, int] = {name: 0 for name in DOOR_BUCKETS}
    for row in rows:
        if row["name"] != CHECKOUT_CLICK:
            continue
        path = row.get("path") or ""
        if not path.startswith(DOOR_PREFIX):
            continue
        slug = path[len(DOOR_PREFIX):]
        out[slug if slug in DOOR_SLUGS else DOOR_OTHER] += int(row["count"])
    return out


def checkout_sources(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Human checkout clicks split by how they were made.

    page: the buy button inside one of our own pages (the POST /api/track
          beacon the page sends when the button is pressed). A browser loaded
          the page, ran its script and the button was pressed — a link
          fetcher cannot make this number move.
    door: the /go/<slug> offer links written outside the site (a DM, a Quora
          answer). Any follower of a link makes these requests — a reader or a
          link preview — so they are counted, but apart from the page presses.
    """
    out = {"page": 0, "door": 0}
    for row in rows:
        if row["name"] != CHECKOUT_CLICK:
            continue
        path = row.get("path") or ""
        out["door" if path.startswith(DOOR_PREFIX) else "page"] += int(row["count"])
    return out


def _traffic_breakdown(human_rows: list[dict[str, Any]],
                       skipped_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Human views beside the crawler and probe views that were kept apart."""
    return {
        "human_views": _sum(human_rows, VIEW, "/"),
        "bot_views": _sum(_kind_rows(skipped_rows, KIND_BOT), VIEW, "/"),
        "test_views": _sum(_kind_rows(skipped_rows, KIND_TEST), VIEW, "/"),
        "bot": skipped_funnel(skipped_rows, KIND_BOT),
        "test": skipped_funnel(skipped_rows, KIND_TEST),
    }


def summary(days: int = 7) -> dict[str, Any]:
    """Today and the last `days` days, for /health. Totals only, never identities."""
    today = _today()
    since = (store.now() - timedelta(days=max(days, 1) - 1)).strftime("%Y-%m-%d")
    rows = store.event_rows(since)
    skipped = store.skipped_event_rows(since)
    today_rows = [row for row in rows if row["day"] == today]
    today_skipped = [row for row in skipped if row["day"] == today]
    return {
        "anonymous": True,
        "stores": ("day, event, route and count only — no IP, email, name, user agent, cookie "
                   "or visitor id; arrivals keep a short referrer name at most"),
        "today": {**funnel(today_rows),
                  **_traffic_breakdown(today_rows, today_skipped),
                  "landing_views": landing_views(today_rows),
                  # checkout_clicks is the old total (page + door). A press on
                  # one of our own pages is the one a link fetcher cannot make;
                  # the /go/ doors are link follows, shown apart below in `doors`.
                  "human_checkout_clicks": checkout_sources(today_rows)["page"],
                  "door_checkout_clicks": checkout_sources(today_rows)["door"],
                  "paths": path_breakdown(today_rows),
                  "doors": door_breakdown(today_rows),
                  "referrers": referrers(today_rows)},
        "last_days": {"days": days, **funnel(rows),
                      **_traffic_breakdown(rows, skipped),
                      "landing_views": landing_views(rows),
                      "human_checkout_clicks": checkout_sources(rows)["page"],
                      "door_checkout_clicks": checkout_sources(rows)["door"],
                      "paths": path_breakdown(rows),
                      "doors": door_breakdown(rows),
                      "referrers": referrers(rows)},
    }


def details(days: int = 14) -> dict[str, Any]:
    """Day-by-day counters, for the token-guarded /stats endpoint."""
    days = max(1, min(days, 90))
    since = (store.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    today = _today()
    rows = store.event_rows(since)
    skipped = store.skipped_event_rows(since)
    today_rows = [row for row in rows if row["day"] == today]
    today_skipped = [row for row in skipped if row["day"] == today]
    by_day: dict[str, dict[str, int]] = {}
    for row in rows:
        # One row per (day, event, route), so the counter is the value itself.
        by_day.setdefault(row["day"], {})[f"{row['name']}|{row['path']}"] = int(row["count"])
    skipped_by_day: dict[str, dict[str, int]] = {}
    for row in skipped:
        key = f"{row['kind']}|{row['name']}|{row['path']}"
        skipped_by_day.setdefault(row["day"], {})[key] = int(row["count"])
    return {
        "since": since,
        "funnel": funnel(rows),
        "referrers": referrers(rows, limit=50),
        "rows": rows,
        "by_day": by_day,
        # The funnel is people only (crawlers and our probes were always kept
        # out of `events`). These are the same counters, named plainly, with
        # what was kept out beside them.
        "human_today": {**funnel(today_rows), "referrers": referrers(today_rows)},
        "human_last_days": {"days": days, **funnel(rows),
                            "referrers": referrers(rows, limit=50)},
        "bot": {"today": skipped_funnel(today_skipped, KIND_BOT),
                "last_days": skipped_funnel(skipped, KIND_BOT)},
        "test": {"today": skipped_funnel(today_skipped, KIND_TEST),
                 "last_days": skipped_funnel(skipped, KIND_TEST)},
        "skipped_rows": skipped,
        "skipped_by_day": skipped_by_day,
        "checkout_by_page": checkout_by_page(rows),
        "retention_days": 400,
    }
