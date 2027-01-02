"""
K-Saju · Korean Fortune & Destiny — English AI voice reading service
=====================================================================

A fully unattended, browser-based Korean saju (Four Pillars) reading:

  landing page ─▶ free chart preview ─▶ Gumroad checkout (or Lemon Squeezy)
                                           │  Ping webhook (signed / pinned seller)
                                           ▼
                          one-time private link (/start?token=...)
                                           │
                     chart calculated ─▶ Realtime (ears + transcript)
                                           │
                                  gpt-4.1 (the master's answer)
                                           │
                          gpt-4o-mini-tts (the reader's own voice)
                                           │
                                   written report (/report/<id>)

Run locally:  uvicorn app:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import mimetypes
import os
import re
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager, suppress
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, parse_qsl, quote, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

import httpx  # noqa: E402
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import (HTMLResponse, JSONResponse, PlainTextResponse,  # noqa: E402
                               RedirectResponse, Response, StreamingResponse)
from fastapi.staticfiles import StaticFiles  # noqa: E402
from fastapi.templating import Jinja2Templates  # noqa: E402
from jinja2 import ChoiceLoader, FileSystemLoader  # noqa: E402

import analytics  # noqa: E402
import chatcache  # noqa: E402
import notify  # noqa: E402
import places  # noqa: E402
import prompts  # noqa: E402
import reading_card  # noqa: E402
import readers  # noqa: E402
import realtime  # noqa: E402
import report_calendar  # noqa: E402
import saju, teaser2027  # noqa: E402
import seo_pages  # noqa: E402
import showcase  # noqa: E402
import talisman  # noqa: E402
import store  # noqa: E402

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
)
log = logging.getLogger("ksaju")

BRAND = os.getenv("BRAND_NAME", "K-Saju")
PRICE_LABEL = os.getenv("PRICE_LABEL", "$4.99")
# The regular price this price is measured against, if the operator ever runs a
# real discount. Unset by default: the single reading has always been sold at
# PRICE_LABEL, so there is no honest higher price to strike through and the page
# shows the one real price ($4.99) instead. Set it only to a price the product
# genuinely had — never to a made-up anchor.
LIST_PRICE_LABEL = os.getenv("LIST_PRICE_LABEL", "").strip()
# The only address the service publishes; never a personal one.
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "kfortune.voice@gmail.com").strip() or "kfortune.voice@gmail.com"
SESSION_SECONDS = int(os.getenv("SESSION_SECONDS", "300"))
# The free preview: one minute of typed chat, then the paid card. The clock
# starts with the visitor's first question (not with the page), so a slow reader
# is never hurried, and inside that minute there is no limit on how many times
# they can ask — the minute itself is the meter. Voice stays off: the free room
# is a text room, so nothing in it is spoken.
DEMO_SECONDS = int(os.getenv("DEMO_SECONDS", "60"))
# A paid continuation: five more minutes of the same reading, bought on its own.
# The timer is one block of EXTEND_SECONDS; a customer may buy as many as they like.
EXTEND_SECONDS = int(os.getenv("EXTEND_SECONDS", "300"))
EXTEND_PRICE_LABEL = os.getenv("EXTEND_PRICE_LABEL", PRICE_LABEL)
# The end screen and the report send the buyer to Gumroad in a second tab and
# stay open behind it, asking every few seconds whether the money landed. Three
# seconds is fast enough to feel automatic; the bucket is sized for a twenty
# minute wait (400 asks) so a patient buyer is never cut off by the limiter.
EXTEND_WATCH_SECONDS = 3
EXTEND_WATCH_LIMIT_PER_HOUR = 1500

# --- a reading that nobody came back to -------------------------------------
# A paid reading is five minutes of live voice. If the buyer shuts the tab, the
# phone rings or the connection drops and they never return, they have paid for a
# report they will never see. So a paid reading that has not been heard from for
# REPORT_IDLE_SECONDS is written up from its chart and whatever was said, and the
# report is mailed to the address the reading was bought with. The idle window is
# longer than a reading and longer than the pause a phone call makes, so a reading
# still in progress — or one the buyer will pick up through "Resume my reading" —
# is never written up underneath them.
REPORT_IDLE_SECONDS = int(os.getenv("REPORT_IDLE_SECONDS", "600"))
REPORT_SWEEP_SECONDS = int(os.getenv("REPORT_SWEEP_SECONDS", "60"))   # 0 turns it off
REPORT_MAX_AGE_HOURS = float(os.getenv("REPORT_MAX_AGE_HOURS", "24"))
REPORT_EMAIL_MAX_ATTEMPTS = int(os.getenv("REPORT_EMAIL_MAX_ATTEMPTS", "3"))


def price_context() -> dict[str, Any]:
    """The price, and the launch framing only when the two numbers really differ."""
    return {"price": PRICE_LABEL, "list_price": LIST_PRICE_LABEL,
            "launch_offer": bool(LIST_PRICE_LABEL) and LIST_PRICE_LABEL != PRICE_LABEL}


def wants_json(request: Request) -> bool:
    """Whether the caller asked for a machine-readable body.

    The free demo is opened by an ordinary link on the landing page, so HTML is
    the default. A caller that sends ``Accept: application/json`` (or asks for
    ``?format=json``) keeps the plain ``{"detail": ...}`` 429 it always parsed.
    """
    if (request.query_params.get("format") or "").strip().lower() in {"json", "api"}:
        return True
    accept = (request.headers.get("accept") or "").lower()
    return "application/json" in accept and "text/html" not in accept

CHECKOUT_URL = os.getenv("LEMONSQUEEZY_CHECKOUT_URL", "").strip()
WEBHOOK_SECRET = os.getenv("LEMONSQUEEZY_WEBHOOK_SECRET", "").strip()

# --- payments -------------------------------------------------------------
# Gumroad is the primary rail; the Lemon Squeezy path is kept for compatibility.
# PAYMENT_PROVIDER pins which checkout the landing page points at (gumroad |
# lemonsqueezy); when it is unset the Gumroad URL wins if it is configured.
PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "").strip().lower()
GENERIC_CHECKOUT_URL = os.getenv("CHECKOUT_URL", "").strip()
GUMROAD_CHECKOUT_URL = os.getenv("GUMROAD_CHECKOUT_URL", "").strip()
# The extension is a separate Gumroad product at the same price: its sales add
# five minutes to the reading the buyer is already in, so they must not mint a
# new reading link. The checkout link carries the session id as a URL parameter,
# which Gumroad hands back to the ping in url_params — that is what ties a
# payment to the room it was made from.
# The extension product created for this store; overridable, but the default keeps
# the room working when the dashboard variable was never added.
GUMROAD_EXTENSION_URL = os.getenv("GUMROAD_EXTENSION_URL",
                                  "https://ijaydreamer66.gumroad.com/l/k-saju-extension").strip()
GUMROAD_EXTENSION_PRODUCT_ID = os.getenv("GUMROAD_EXTENSION_PRODUCT_ID", "").strip()
GUMROAD_EXTENSION_SLUG = os.getenv("GUMROAD_EXTENSION_SLUG", "k-saju-extension").strip().lower()
# The short product id is the one in the dashboard URL (.../products/xjdsrh).
GUMROAD_EXTENSION_SHORT_ID = os.getenv("GUMROAD_EXTENSION_SHORT_ID", "xjdsrh").strip()
EXTENSION_URL_PARAM = "ksession"
# The talisman is a product of its own at $3.99: one custom 2027 부적 and a
# one-page summary, with no reading. Its sales must never mint a reading link,
# and a reading or extension sale must never be taken for one. It is recognised
# by its own identifiers below, never by price.
GUMROAD_TALISMAN_URL = os.getenv("GUMROAD_TALISMAN_URL",
                                 "https://ijaydreamer66.gumroad.com/l/k-saju-talisman").strip()
GUMROAD_TALISMAN_PRODUCT_ID = os.getenv("GUMROAD_TALISMAN_PRODUCT_ID", "").strip()
GUMROAD_TALISMAN_SLUG = os.getenv("GUMROAD_TALISMAN_SLUG", "k-saju-talisman").strip().lower()
GUMROAD_TALISMAN_SHORT_ID = os.getenv("GUMROAD_TALISMAN_SHORT_ID", "dqsmfy").strip()
TALISMAN_URL_PARAM = "ktalisman"
TALISMAN_PRICE_LABEL = "$3.99"
# The couple set: the same custom charm twice, one cut for each chart, at twice
# the single price. It is its own Gumroad product and its own kind of order, so a
# couple sale can never mint a single charm and a single sale can never open a
# two-chart page. Recognised by its own identifiers, never by price.
GUMROAD_COUPLE_URL = os.getenv("GUMROAD_COUPLE_URL",
                               "https://ijaydreamer66.gumroad.com/l/k-saju-couple-talisman").strip()
GUMROAD_COUPLE_PRODUCT_ID = os.getenv("GUMROAD_COUPLE_PRODUCT_ID", "").strip()
GUMROAD_COUPLE_SLUG = os.getenv("GUMROAD_COUPLE_SLUG", "k-saju-couple-talisman").strip().lower()
GUMROAD_COUPLE_SHORT_ID = os.getenv("GUMROAD_COUPLE_SHORT_ID", "").strip()
COUPLE_URL_PARAM = "kcouple"
COUPLE_PRICE_LABEL = "$7.99"
GUMROAD_SELLER_ID = os.getenv("GUMROAD_SELLER_ID", "").strip()
GUMROAD_PRODUCT_ID = os.getenv("GUMROAD_PRODUCT_ID", "").strip()
# The main reading — the $4.99 bundle. Its checkout link uses this slug as the
# product permalink, and since 2026-12-31 its Gumroad name is "5-Min Reading +
# 2027 Report + Custom K-Talisman": the charm is part of the bundle, so the word
# "Talisman" inside that name must never sort the sale to the $3.99 single charm.
# The slug and these words say "this is the reading", whatever else the name says.
GUMROAD_READING_SLUG = os.getenv("GUMROAD_READING_SLUG", "k-saju-voice").strip().lower()
READING_NAME_MARKERS = ("reading", "report", "5-min", "5 min", "five-min", "five min")
# Ping signing (X-Gumroad-Signature: t=…,v1=…) — off by default on Gumroad.
GUMROAD_SIGNATURE_SECRET = os.getenv("GUMROAD_SIGNATURE_SECRET", "").strip()
# Alternative when signing is off: a shared secret appended to the ping URL.
GUMROAD_PING_SECRET = os.getenv("GUMROAD_PING_SECRET", "").strip()
# Gumroad sends test=true for its “Send test ping” button and for the seller's
# own test purchases. Off by default so neither mints a paid link.
GUMROAD_ALLOW_TEST = os.getenv("GUMROAD_ALLOW_TEST", "0").strip().lower() in ("1", "true", "yes", "on")
GUMROAD_MAX_SKEW_SECONDS = int(os.getenv("GUMROAD_MAX_SKEW_SECONDS", "300"))
# Hosts whose pages are a Gumroad checkout: gumroad.com itself (any subdomain)
# and the store's own Gumroad custom domain. Checked by host, never by substring,
# so a link on any other provider keeps its own query string untouched.
GUMROAD_CHECKOUT_HOSTS = {"gumroad.com", "pay.ksajuvoice.com"}

CHECKOUT_ENV_VARS = {"gumroad": "GUMROAD_CHECKOUT_URL", "lemonsqueezy": "LEMONSQUEEZY_CHECKOUT_URL",
                     "checkout": "CHECKOUT_URL"}
PROVIDER_LABELS = {"gumroad": "Gumroad", "lemonsqueezy": "Lemon Squeezy"}

# --- lost-link recovery (/retrieve) ----------------------------------------
# A buyer who closes the /thanks page has nothing left but their receipt, so the
# reading link has to be reachable again from the address they paid with. Two
# sources back that page: the sale record in the local database, and — when the
# address cannot be found locally (a redeploy wiped the SQLite file, or the ping
# never arrived) — Gumroad's own sales API. The API road needs a personal access
# token; without one, the page explains that a human has to resend by hand.
GUMROAD_ACCESS_TOKEN = os.getenv("GUMROAD_ACCESS_TOKEN", "").strip()
GUMROAD_API_BASE = os.getenv("GUMROAD_API_BASE", "https://api.gumroad.com").rstrip("/")
RETRIEVE_LIMIT_PER_HOUR = int(os.getenv("RETRIEVE_LIMIT_PER_HOUR", "10"))
# Show the link on screen even when email delivery works (handy while testing).
RETRIEVE_SHOW_ON_SCREEN = os.getenv("RETRIEVE_SHOW_ON_SCREEN", "0").strip().lower() in ("1", "true", "yes", "on")
TRUTHY = {"1", "true", "yes", "on"}
# The words that say no. `&deep=0` is how the owner asks `/admin/free-test` for the
# short room the reading had before 2026-12-15; the long reading is the default.
FALSY = {"0", "false", "no", "off"}

# How the visitor wants to start: typing in the chat, or speaking. It is a
# starting point only — the room switches between the two while it is open.
ENTRY_MODES = ("chat", "voice")


def entry_mode(raw: str) -> str:
    """'chat' or 'voice'; anything else starts as a voice reading."""
    value = (raw or "").strip().lower()
    return value if value in ENTRY_MODES else "voice"


def session_modalities(mode: str) -> list[str]:
    """What a Realtime session may answer with.

    A chat reading is text only: the session is created without audio, so the
    reader's answer cannot reach the speaker even before the room mutes its
    player. The API accepts exactly ``["text"]`` or ``["audio"]`` (not both),
    so a voice reading keeps the spoken answer, whose transcript still streams.
    """
    return ["text"] if entry_mode(mode) == "chat" else ["audio"]


DOB_PATTERN = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
BIRTH_TIME_PATTERN = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


GENDERS = ("female", "male")
CALENDARS = ("solar", "lunar")


def prefill_birth(dob: str, concern: str, gender: str = "", calendar: str = "",
                  birth_time: str = "", leap: str = "", place: str = "") -> dict[str, str]:
    """The birth details typed on the first screen, carried into the room.

    They travel in the link — `dob`, `gender`, `calendar` and `birth_time` — so
    the room can open its chart without a second form. They are checked here,
    not trusted: a real calendar date inside the engine's range leaves as the
    same ISO string, the focus topic only survives when it is one of the six the
    engine knows, the gender only when it is one of the two the chart reads, the
    calendar only as solar or lunar, and the hour only as HH:MM. Anything else
    is dropped, so a stray query string can never reach the page as an input
    value or as text. An unanswered detail is not guessed: a lunar birthday
    without an hour stays without one.
    """
    text = (dob or "").strip()
    match = DOB_PATTERN.match(text)
    if not match:
        return {}
    year, month, day = (int(part) for part in match.groups())
    try:
        date(year, month, day)
    except ValueError:
        return {}
    if not (saju.MIN_YEAR <= year <= saju.MAX_YEAR):
        return {}
    picked = (concern or "").strip().lower()
    carried = {"dob": f"{year:04d}-{month:02d}-{day:02d}"}
    if picked in saju.CONCERNS:
        carried["concern"] = picked
    who = (gender or "").strip().lower()
    if who in GENDERS:
        carried["gender"] = who
    cal = (calendar or "").strip().lower()
    if cal in CALENDARS:
        carried["calendar"] = cal
    clock = BIRTH_TIME_PATTERN.match((birth_time or "").strip())
    if clock:
        carried["birth_time"] = f"{int(clock.group(1)):02d}:{clock.group(2)}"
    if carried.get("calendar") == "lunar" and (leap or "").strip().lower() in TRUTHY:
        carried["leap"] = "1"
    # The birth city, when the engine's own table knows it: it moves the clock to
    # the sun's time there, so carrying it is carrying the same chart. An unknown
    # city is dropped here rather than failing the room a screen later.
    city = " ".join((place or "").split())[:60]
    if city:
        found = places.find(city)
        if found:
            carried["place"] = found["name"]
    return carried


# ---------------------------------------------------------------------------
# Two-person readings · the partner's birth details
# ---------------------------------------------------------------------------
# A compatibility reading adds one more person to the same intake. The browser
# sends a nested ``partner`` object (or flat ``partner_*`` fields, for older
# clients); both are read here into a BirthInput the engine already knows how to
# draw. Nothing about the seeker's own path changes: without a partner this
# returns None and the reading is the one-person reading it always was.

PARTNER_DATE_KEYS = ("dob", "date", "birth_date")
PARTNER_TIME_KEYS = ("birth_time", "time")


def prefill_partner(dob: str = "", calendar: str = "", leap: str = "", birth_time: str = "",
                    gender: str = "", name: str = "", place: str = "") -> dict[str, str]:
    """The partner's details carried in a link, checked the same way as the seeker's.

    A compatibility link (`/demo-room?...&partner_dob=...`) opens the room with
    both people already in the form; anything unreadable is dropped rather than shown.
    """
    match = DOB_PATTERN.match((dob or "").strip())
    if not match:
        return {}
    year, month, day = (int(part) for part in match.groups())
    try:
        date(year, month, day)
    except ValueError:
        return {}
    if not (saju.MIN_YEAR <= year <= saju.MAX_YEAR):
        return {}
    carried = {"dob": f"{year:04d}-{month:02d}-{day:02d}"}
    cal = (calendar or "").strip().lower()
    if cal in CALENDARS:
        carried["calendar"] = cal
    clock = BIRTH_TIME_PATTERN.match((birth_time or "").strip())
    if clock:
        carried["birth_time"] = f"{int(clock.group(1)):02d}:{clock.group(2)}"
    who = (gender or "").strip().lower()
    if who in GENDERS:
        carried["gender"] = who
    called = " ".join((name or "").split())[:40]
    if called:
        carried["name"] = called
    if carried.get("calendar") == "lunar" and (leap or "").strip().lower() in TRUTHY:
        carried["leap"] = "1"
    city = " ".join((place or "").split())[:60]
    if city:
        found = places.find(city)
        if found:
            carried["place"] = found["name"]
    return carried


def partner_request(payload: dict[str, Any]) -> Optional[dict[str, Any]]:
    """The partner's raw birth details from a request, or None if there is no partner."""
    raw = payload.get("partner")
    if isinstance(raw, dict):
        data = dict(raw)
    elif payload.get("compatibility") and isinstance(payload.get("compatibility"), dict):
        data = dict(payload["compatibility"])
    else:
        data = {}
        for key in ("dob", "date", "birth_date", "year", "month", "day", "calendar", "leap",
                    "birth_time", "time", "hour", "minute", "time_known", "gender", "name",
                    "birth_place", "city", "longitude"):
            value = payload.get(f"partner_{key}")
            if value not in (None, ""):
                data[key] = value
    if not data:
        return None
    # A form that was opened and left empty is not a partner: the mode has to
    # bring a date with it, and an empty one is the same as no partner at all.
    has_date = any(str(data.get(key) or "").strip() for key in PARTNER_DATE_KEYS) or \
        (data.get("year") not in (None, "") and data.get("month") not in (None, "")
         and data.get("day") not in (None, ""))
    return data if has_date else None


def partner_birth(data: dict[str, Any]) -> saju.BirthInput:
    """The partner's BirthInput from the request shape, validated by the engine."""
    birth: dict[str, Any] = {}
    dob = next((str(data.get(key) or "").strip() for key in PARTNER_DATE_KEYS
                if str(data.get(key) or "").strip()), "")
    match = DOB_PATTERN.match(dob)
    if match:
        birth["year"], birth["month"], birth["day"] = (int(part) for part in match.groups())
    else:
        for key in ("year", "month", "day"):
            birth[key] = data.get(key)
    calendar = str(data.get("calendar") or "solar").strip().lower()
    birth["calendar"] = calendar if calendar in CALENDARS else "solar"
    birth["leap"] = str(data.get("leap") or "").strip().lower() in TRUTHY
    clock = next((BIRTH_TIME_PATTERN.match(str(data.get(key) or "").strip())
                  for key in PARTNER_TIME_KEYS
                  if BIRTH_TIME_PATTERN.match(str(data.get(key) or "").strip())), None)
    if clock:
        birth["hour"], birth["minute"], birth["time_known"] = int(clock.group(1)), int(clock.group(2)), True
    elif data.get("time_known") is not None:
        birth["time_known"] = bool(data.get("time_known"))
        birth["hour"] = data.get("hour")
        birth["minute"] = data.get("minute") or 0
    else:
        birth["time_known"] = False
    who = str(data.get("gender") or "unspecified").strip().lower()
    birth["gender"] = who if who in ("female", "male") else "unspecified"
    birth["name"] = str(data.get("name") or "")[:60].strip()
    # The partner can have a birthplace too: the same optional True Solar Time
    # correction the seeker's own chart takes.
    for key in ("birth_place", "city", "place", "longitude", "lon"):
        if data.get(key) not in (None, ""):
            birth[key if key != "place" else "birth_place"] = data[key]
    try:
        birth["tz_offset"] = float(data.get("tz_offset", 9.0))
    except (TypeError, ValueError):
        birth["tz_offset"] = 9.0
    return saju.BirthInput.from_dict(birth)


def partner_reading(payload: dict[str, Any]) -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]]]:
    """(partner birth as stored, partner chart) — (None, None) for a one-person reading.

    A partner date that cannot make a chart is the visitor's error, not the
    server's: it comes back as a 400 with the engine's own words, prefixed so the
    page can point at the second date rather than the first.
    """
    data = partner_request(payload)
    if not data:
        return None, None
    try:
        birth = partner_birth(data)
        birth.validate()
        chart = saju.build_chart(birth)
    except saju.SajuError as exc:
        raise HTTPException(400, f"Partner's birth details: {exc}")
    return birth.__dict__, chart


def sealed_pair_months(months: dict[str, Any]) -> dict[str, Any]:
    """The pair's 2027 windows as the free chart may hold them: what, never when.

    Each window keeps the branch it belongs to and the favour it earned, so the page
    can still say one opens a door and one asks for pacing; the dates and the
    sentences that carry them are the calendar the five minutes sell. A value that
    sits in the response source is not sealed at all, which is why this is done on
    the way out rather than left to the page.
    """
    keep = ("hanja", "korean", "animal", "season", "jeol", "jeol_english", "score_a", "score_b")

    def one(item: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
        return {key: item[key] for key in keep if key in item} if item else None

    sealed: dict[str, Any] = {"year": months.get("year")}
    for key in ("good", "careful", "split"):
        sealed[key] = [one(item) for item in (months.get(key) or [])]
    for key in ("best", "hardest"):
        sealed[key] = one(months.get(key))
    return sealed


def compatibility_for(chart: Optional[dict[str, Any]], partner_chart: Optional[dict[str, Any]],
                      *, demo: bool = False) -> Optional[dict[str, Any]]:
    """The calculated pair for a page or a response, or None for one person.

    The free screens get the chemistry and the one insight; the paid and report
    screens get the whole calculation. Nothing here is generated text — it is the
    engine's own facts, drawn the moment both charts exist.
    """
    if not chart or not partner_chart:
        return None
    compat = saju.build_compatibility(chart, partner_chart)
    if demo:
        return saju.compatibility_hook(compat)
    return compat



# The one address the pages, the mails and the search engines are given. The
# canonical host is the default, so a deployment that forgets the variable still
# publishes the address people are meant to share, never a preview host.
CANONICAL_SITE = "https://ksajuvoice.com"
# The addresses the service used to answer on. Every page view that still
# arrives on one of them is sent to the registered domain, permanently, so the
# search engines and old links move their weight to ksajuvoice.com.
LEGACY_HOSTS = {"k-saju-voice.onrender.com"}
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
SITE_URL = PUBLIC_BASE_URL or CANONICAL_SITE
COMMIT = (os.getenv("RENDER_GIT_COMMIT") or os.getenv("GIT_COMMIT") or "")[:7]
# Free demo: a 60-second taste, capped for the whole day and per network so a
# stranger cannot spend the OpenAI budget by circling back to the room. 0 = no cap.
# DEMO_DAILY_LIMIT is the older name and is still read for existing deployments.
DEMO_DAILY_CAP = int(os.getenv("DEMO_DAILY_CAP") or os.getenv("DEMO_DAILY_LIMIT") or "20")
DEMO_IP_DAILY_CAP = int(os.getenv("DEMO_IP_DAILY_CAP") or "2")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# The operator's own free test readings (`/admin/free-test`)
#
# The owner tests the paid five minutes and the free minute as often as they
# like, free, and the visitors' numbers stay clean: a test reading is a real
# session, only marked `is_test`, and every counter and the report sweeper skip
# it. The way in is ADMIN_TOKEN in the link; the first visit also leaves an
# HttpOnly cookie derived from the token, so this browser can mint another test
# later without carrying the token in the link again.
# ---------------------------------------------------------------------------
OWNER_COOKIE = "kf_owner"
OWNER_COOKIE_DAYS = 30
OWNER_TEST_TTL_DAYS = 7
OWNER_TEST_KINDS = {"paid": "paid", "demo": "demo", "full": "paid", "minute": "demo"}
# The chart a test link opens on when the link asks for it with `&sample=1`: a
# plain sample, so a one-tap test costs no typing. Any `dob=` in the link still
# wins, and without either the link opens the intake form to type a real chart.
OWNER_TEST_BIRTH = {"dob": "1990-05-05", "concern": "new_year"}


def owner_cookie_value() -> str:
    """A cookie value derived from ADMIN_TOKEN — never the token itself."""
    return hmac.new(ADMIN_TOKEN.encode("utf-8"), b"kf-owner-v1", hashlib.sha256).hexdigest()[:40]


def is_owner(request: Request) -> bool:
    """Whether this browser was let in with the admin token before."""
    if not ADMIN_TOKEN:
        return False
    supplied = (request.cookies.get(OWNER_COOKIE) or "").strip()
    return bool(supplied) and hmac.compare_digest(supplied, owner_cookie_value())


def minutes_label(seconds: int) -> float:
    """1 for 60s, 5 for 300s — so copy reads “1-minute”, never “1.0-minute”."""
    minutes = seconds / 60
    return int(minutes) if minutes == int(minutes) else round(minutes, 1)

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
# Pages are looked up in templates/ first and next to app.py second, so a copy of
# the service assembled without the templates/ folder still renders (the deployed
# GitHub copy carries thanks.html and retrieve.html at the root for that reason).
templates.env.loader = ChoiceLoader([FileSystemLoader(str(BASE_DIR / "templates")),
                                     FileSystemLoader(str(BASE_DIR))])
# The footer's Contact link is in every page, so the address is a global.
templates.env.globals["contact_email"] = CONTACT_EMAIL
# The report's four scan blocks (In short / From your chart / In daily life / Try this)
# are split in the template so each label can sit in its own gold line; a section
# without labels comes back as plain paragraphs and renders exactly as before.
templates.env.filters["scan_blocks"] = prompts.scan_blocks
# The $3.99 charm on its own is a real gift path: a buyer who has one can have a
# second cut for a partner or a friend. The pages that offer it read these, and
# the line simply disappears where the product URL is not configured. The URL
# itself is set below, beside `direct_checkout`, which is what puts the buyer on
# the card form in one step instead of Gumroad's product page.
templates.env.globals["talisman_gift_price"] = TALISMAN_PRICE_LABEL
# The couple set is offered beside it, everywhere the single charm is: two charts,
# two charms, one shared wish. The wishes a charm can be cut for are the same list
# the claim page offers, so a page never has to repeat them by hand.
templates.env.globals["couple_talisman_price"] = COUPLE_PRICE_LABEL
templates.env.globals["wish_types"] = talisman.wish_type_list()

GUMROAD_SINGLE_WISH_OPTIONS: dict[str, str] = {
    "love": "QGzgIxXauQBAxG5PXRgNyg==",
    "wealth": "rFVr7aJKcEraw6wlhLacZA==",
    "success": "0F8U0BZWW6f1ri3ojLOuEQ==",
    "protection": "iIn--WzYpvhkOqOxI-u2Gw==",
    "blessing": "5Z_X0giX1BquFrNqWuPi6g==",
}
GUMROAD_COUPLE_WISH_OPTIONS: dict[str, str] = {
    "love": "h-vXV_aTe_nwM_QxJOErdQ==",
    "wealth": "sXyuKVbr2ccythxyuuqC7Q==",
    "success": "H6R-kEZCpmkYHXx7oNM-fA==",
    "protection": "s4i9cYCZ9VBMo6w7jqlojA==",
    "blessing": "qhjhwDdBRxsNNyC_0ubeJg==",
}


def _talisman_wish_urls(base: str, options_map: dict[str, str]) -> dict[str, str]:
    base = (base or "").strip()
    if not base:
        return {}
    sep = "&" if "?" in base else "?"
    urls: dict[str, str] = {}
    for wish_key, opt in options_map.items():
        urls[wish_key] = f"{base}{sep}option={quote(opt)}&kwish={quote(wish_key)}&wanted=true"
    return urls


templates.env.globals["talisman_single_urls"] = _talisman_wish_urls(
    GUMROAD_TALISMAN_URL, GUMROAD_SINGLE_WISH_OPTIONS
)
templates.env.globals["talisman_couple_urls"] = _talisman_wish_urls(
    GUMROAD_COUPLE_URL, GUMROAD_COUPLE_WISH_OPTIONS
)


def _gumroad_talisman_type(data: dict[str, Any], params: dict[str, str]) -> Optional[str]:
    variant_bits: list[str] = []
    for k, v in data.items():
        if k == "variants" or k.startswith("variants["):
            if isinstance(v, (list, tuple)):
                variant_bits.extend(str(x) for x in v if x)
            elif v:
                variant_bits.append(str(v))
    joined = " ".join(variant_bits).lower()
    if joined:
        if "緣" in joined or "eternal love" in joined or "love & bond" in joined:
            return "love"
        if "財" in joined or "wealth" in joined:
            return "wealth"
        if "成" in joined or "exam" in joined or "career" in joined:
            return "success"
        if "安" in joined or "protection" in joined:
            return "protection"
        if "福" in joined or "overall peace" in joined or "blessing" in joined:
            return "blessing"
    kwish = (params.get("kwish") or data.get("kwish") or "").strip().lower()
    if kwish in talisman.WISH_TYPES:
        return kwish
    return None


def asset_version() -> str:
    """The `?v=` on every /static link: a string that changes with the files.

    A phone keeps an old landing.js or consult.js through an update — the HTML is
    fresh, the script is not, and a button the new HTML shows has no handler
    behind it ("Lunar · 음력 does nothing"). Browsers re-fetch a file whose URL
    changed, so the version rides on the URL. The deployed commit when Render
    gives one, the assets' own fingerprint otherwise (local runs, tests).
    """
    if COMMIT:
        return COMMIT
    digest = hashlib.sha1()
    for path in sorted((BASE_DIR / "static").glob("*")):
        if path.suffix not in {".css", ".js"}:
            continue
        try:
            digest.update(path.name.encode("utf-8"))
            digest.update(path.read_bytes())
        except OSError:
            continue
    return digest.hexdigest()[:8]


templates.env.globals["asset_v"] = asset_version()


# --- the guide pages a search opens -----------------------------------------
#
# A visitor who typed "bazi calculator" into Google has never heard of K-Saju,
# so these pages are written for that search first and the offer second: the
# chart they asked for, in English, then the five minutes. Everything printed
# in them — a ten god, a month's solar-term date, a branch — is computed once
# here by saju.py, the same engine the free chart runs on, so a guide can never
# disagree with the chart it sends people to. Nothing personal is stored and
# nothing is computed per request.
SEO_PAGES: dict[str, dict[str, Any]] = {}
for _path, _page in seo_pages.build_pages(PRICE_LABEL, minutes_label(SESSION_SECONDS)).items():
    SEO_PAGES[_path] = {**_page, "jsonld": seo_pages.jsonld(_page, SITE_URL)}
SEO_PAGE_PATHS = tuple(SEO_PAGES)


# --- a reading that can be picked up again ---------------------------------
#
# A paid reading is five minutes of live voice, and a phone call is allowed to
# wobble: the tab is closed, the screen locks, the browser reloads. The minutes
# spoken are remembered as they happen (`spent_sec`), so the same link opens the
# room again for whatever is left instead of a dead end. Only a reading whose
# time is gone, or whose report already exists, is finished for good.
MIN_RESUME_SECONDS = 10
# The typed reading keeps the last few turns as context and no more: the
# chart must stay the biggest thing in the request.
CHAT_HISTORY_TURNS = int(os.getenv("CHAT_HISTORY_TURNS", "16"))
# Seconds of grace on the free minute of chat, so a question typed at second 59
# is still answered: the clock is the room's, and a request that crosses the
# line on its way in was written inside the minute.
CHAT_DEMO_GRACE = int(os.getenv("CHAT_DEMO_GRACE", "10"))
# A spoken turn is one model call and one speech call, where a typed turn is one
# model call: the faucet gets a slightly larger bucket, still far above what a
# five-minute reading can spend.
VOICE_TURN_LIMIT_PER_HOUR = int(os.getenv("VOICE_TURN_LIMIT_PER_HOUR", "360"))
SPEAK_LIMIT_PER_HOUR = int(os.getenv("SPEAK_LIMIT_PER_HOUR", "600"))
# One turn's recording, if a browser sends it instead of its transcript.
MAX_TURN_AUDIO_BYTES = int(os.getenv("MAX_TURN_AUDIO_BYTES", str(8 * 1024 * 1024)))
READING_COOKIE = "kf_reading"
READING_COOKIE_DAYS = 30


def reading_budget(session: dict[str, Any]) -> int:
    """The seconds this reading is entitled to, bought extensions included."""
    if session.get("kind") != "paid":
        return DEMO_SECONDS
    bought = max(0, int(session.get("extensions") or 0)) * EXTEND_SECONDS
    return SESSION_SECONDS + bought


def remaining_seconds(session: dict[str, Any]) -> int:
    """What is left of a reading — never below zero."""
    spent = max(0, int(session.get("spent_sec") or 0))
    return max(0, reading_budget(session) - spent)


def can_resume(session: Optional[dict[str, Any]]) -> bool:
    """Whether this link still has minutes to give back to its buyer."""
    return bool(session) and session.get("kind") == "paid" \
        and session.get("status") == "started" and bool(session.get("chart")) \
        and not session.get("report_id") and remaining_seconds(session) >= MIN_RESUME_SECONDS


def demo_chat_started(session: dict[str, Any]) -> Optional[datetime]:
    """The moment the free chat's minute began — the visitor's first question.

    Written once on the session by the first typed question (``store.
    start_demo_chat``), so a reload, a second tab or a resend cannot restart the
    clock. None means the visitor has not asked anything yet and the whole
    minute is still ahead of them.
    """
    stamp = session.get("demo_started_at")
    if not stamp:
        return None
    try:
        started = datetime.fromisoformat(str(stamp))
    except (TypeError, ValueError):
        return None
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return started


def demo_seconds_left(session: dict[str, Any]) -> int:
    """How much of the free minute of chat is left, from the server's own clock.

    Before the first question the whole minute is there — the room does not
    count down while the visitor is still reading the intake. After it, the
    minute runs from that question, less the seconds given back while the reader
    was writing its answers (``demo_bonus_sec``, added by /api/consult/chat),
    and never reads above its own length; the extra ``CHAT_DEMO_GRACE`` is not
    shown to anyone, it only lets a question written at second 59 finish.
    """
    started = demo_chat_started(session)
    if started is None:
        return DEMO_SECONDS
    elapsed = (datetime.now(timezone.utc) - started).total_seconds()
    elapsed -= _demo_bonus(session)
    return max(0, min(DEMO_SECONDS, int(round(DEMO_SECONDS - elapsed))))


# A single answer can hold the clock for at most this long: a stuck request
# cannot turn the free minute into an open tap.
DEMO_PAUSE_CAP = 30.0


def _demo_bonus(session: dict[str, Any]) -> float:
    """The seconds of the free minute already given back while the reader wrote."""
    try:
        return max(0.0, min(float(session.get("demo_bonus_sec") or 0), float(DEMO_SECONDS)))
    except (TypeError, ValueError):
        return 0.0


def demo_chat_over(session: dict[str, Any]) -> bool:
    """Whether the free minute of chat is spent (a demo that never asked is not).

    The minute itself is what ends the room, and a request that began inside it
    (typed at second 59, answered a moment later) still lands: the room closes
    once the minute and its short grace are both gone. The wait while the reader
    was writing (``demo_bonus_sec``) is not held against the visitor.
    """
    started = demo_chat_started(session)
    if started is None:
        return False
    elapsed = (datetime.now(timezone.utc) - started).total_seconds() - _demo_bonus(session)
    return elapsed >= DEMO_SECONDS + CHAT_DEMO_GRACE


def chat_remaining_seconds(session: dict[str, Any]) -> int:
    """How much of a typed reading is left, from the server's own clock.

    A paid reading is metered by its heartbeat, exactly as the voice room is. The
    free room is one minute of chat, counted from its first question.
    """
    if session.get("kind") == "paid":
        return remaining_seconds(session)
    return demo_seconds_left(session)


def chat_messages(turns: list[dict[str, Any]], limit: int = CHAT_HISTORY_TURNS) -> list[dict[str, str]]:
    """The conversation as Chat Completions messages: the last few turns, text only.

    The chart and the rules ride in the system message, so the history is only
    what was said — enough context to keep the thread, short enough that the
    chart stays the largest thing in the request.
    """
    said = [turn for turn in turns if (turn.get("text") or "").strip()]
    sent = []
    for turn in said[-max(2, limit):]:
        role = "assistant" if turn.get("role") == "master" else "user"
        sent.append({"role": role, "content": str(turn["text"])[:4000]})
    while sent and sent[0]["role"] != "user":
        sent.pop(0)
    if not sent:
        sent = [{"role": "user", "content": said[-1]["text"][:4000] if said else "Hello."}]
    return sent


def _prior_seeker_question(turns: list[dict[str, Any]], question: str) -> str:
    """The seeker's own question just before this one, if there is one.

    A short question — "what about that?" — means what the turn before it meant,
    so that turn is part of its cache key (see ``chatcache``). The current
    question is skipped: the list already ends with it.
    """
    asked = " ".join(str(question or "").split())
    for turn in reversed(turns):
        if turn.get("role") != "seeker":
            continue
        text = " ".join(str(turn.get("text") or "").split())
        if text and text != asked:
            return text
    return ""


def _same_question_key(session: dict[str, Any], *, question: str,
                       turns: list[dict[str, Any]], partner_chart: Any = None,
                       extra: str = "") -> Optional[str]:
    """The key this turn's answer is kept under, or None when it is not a question."""
    return chatcache.key(chart=session.get("chart") or {},
                         kind=session.get("kind") or "",
                         reader_id=session.get("reader_id") or "",
                         question=question, partner_chart=partner_chart,
                         context=_prior_seeker_question(turns, question), extra=extra)


def _question_with_context(question: str, turns: list[dict[str, Any]]) -> str:
    """This turn's question, with the seeker's words behind it when it names no subject.

    The engine fixes the direction of an answer from the subject the question names
    (``saju.verdict_anchor``). A short follow-up — "그럼 떨어질까?" — names none, and
    reading it as a general question is how one chart came to answer one subject two
    ways. So a question with no subject of its own is read together with the seeker's
    own earlier words; a question that names its subject is read alone, so a new
    subject is never dragged back to the old one.
    """
    if saju.question_topics(question):
        return question
    earlier = " ".join(str(turn.get("text") or "") for turn in turns
                       if turn.get("role") == "seeker"
                       and str(turn.get("text") or "").strip() != question.strip())
    earlier = " ".join(earlier.split())[-400:].strip()
    return f"{earlier} {question}".strip() if earlier else question


def _answer_from_cache(cache_key: Optional[str], session: dict[str, Any]) -> Optional[dict[str, Any]]:
    """The answer already given to this question, in the model's own shape.

    A seeker who asks again hears exactly what they heard: this is the whole
    point of the table, so it is returned as the model's answer and the room
    takes it down the same path — written to the transcript, spoken in the same
    sentences — rather than a second, differently worded reading.
    """
    kept = chatcache.get(cache_key)
    if not kept:
        return None
    log.info("Session %s: the same question was asked before — kept answer reused",
             session.get("id"))
    return {"text": kept["text"], "model": kept.get("model") or realtime.CHAT_MODEL,
            "usage": {}, "cached": True}


def cookie_secure(request: Request) -> bool:
    """Secure cookies only where the page itself was https (Render sends the header)."""
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").split(",")[0].strip()
    return proto == "https"


def remember_reading(response: Any, request: Request, session: Optional[dict[str, Any]]) -> Any:
    """Keep this browser's paid reading in an HttpOnly cookie.

    The buyer who pays on a phone and closes the tab should not have to find the
    receipt email: the same browser comes back to the home page and the reading
    is one tap away. The cookie holds the private link itself, so it is HttpOnly,
    SameSite=Lax and — on https — Secure; it is only ever set for a paid reading.
    """
    if not session or session.get("kind") != "paid" or not session.get("token"):
        return response
    response.set_cookie(READING_COOKIE, session["token"], max_age=READING_COOKIE_DAYS * 86400,
                        path="/", httponly=True, samesite="lax", secure=cookie_secure(request))
    return response


def reading_from_cookie(request: Request) -> Optional[dict[str, Any]]:
    """The paid reading this browser last opened, if it is still worth offering."""
    token = (request.cookies.get(READING_COOKIE) or "").strip()
    session = store.get_by_token(token) if token else None
    if not session or session.get("kind") != "paid" or store.is_expired(session):
        return None
    return session


def reading_banner(session: Optional[dict[str, Any]]) -> Optional[dict[str, str]]:
    """The home page's top line for a buyer who already has a reading."""
    if not session:
        return None
    # A paid block nobody has opened outranks everything else on this line — the
    # finished report included. The money is already in, and what the buyer came
    # back to the site for is those five minutes, not a page they have read: the
    # money would sit unused if the report won the slot.
    pending, _used = store.extension_counts(session["id"])
    if pending:
        return {"title": "Your 5 extra minutes are ready",
                "note": (f"{minutes_label(EXTEND_SECONDS)} more minutes are paid for and waiting — "
                         "the reader carries on from exactly where you stopped."),
                "label": "Continue my reading",
                "href": f"/extend?token={session['token']}",
                "urgent": "1"}
    if session.get("report_id"):
        return {"title": "Your written report is ready",
                "note": "The full reading, kept as a page you can return to.",
                "label": "Open my report",
                "href": f"/report/{session['report_id']}"}
    left = remaining_seconds(session)
    if session.get("status") == "issued":
        return {"title": "You have a paid reading waiting",
                "note": f"{minutes_label(SESSION_SECONDS)} minutes of live voice, bought and unopened.",
                "label": "Start my reading", "href": f"/start?token={session['token']}"}
    if session.get("status") == "started" and session.get("chart"):
        if left >= MIN_RESUME_SECONDS:
            return {"title": f"Your reading is waiting — {left // 60}:{left % 60:02d} left",
                    "note": "Pick up where you left off, no need to find the email.",
                    "label": "Resume my reading", "href": f"/start?token={session['token']}"}
        return {"title": "Your five minutes are used up",
                "note": "The reading can be written up as a report, or continued for five more minutes.",
                "label": "Continue my reading", "href": f"/extend?token={session['token']}"}
    return None


def direct_checkout(url: str) -> str:
    """The Gumroad link that opens the card form in one step.

    Adds ``?wanted=true``, which skips the product page and puts the buyer
    straight into the payment step. Other providers (and an empty link) are
    returned unchanged, and an existing wanted=true is kept. The host decides,
    not the text: a product page served from Gumroad's custom domain for this
    store (``pay.ksajuvoice.com``) is the same checkout and gets the flag too,
    while a look-alike host is left alone.
    """
    target = (url or "").strip()
    if not target:
        return target
    parts = urlsplit(target)
    host = (parts.hostname or "").lower()
    if host not in GUMROAD_CHECKOUT_HOSTS and not host.endswith(".gumroad.com"):
        return target
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    wanted = {key.lower(): value for key, value in pairs}.get("wanted", "")
    if wanted.lower() != "true":
        pairs = [(key, value) for key, value in pairs if key.lower() != "wanted"]
        pairs.append(("wanted", "true"))
    return urlunsplit((parts.scheme, parts.netloc, parts.path,
                       urlencode(pairs), parts.fragment))


# The two standalone charms are ordered the way the reading is: one step, onto the
# card form — never Gumroad's product page, whose first screen is a newsletter box
# the buyer did not ask for. Set here rather than with the prices above because
# `direct_checkout` has to exist first; the template reads the value at render
# time, so later in the module is soon enough.
templates.env.globals["talisman_gift_url"] = direct_checkout(GUMROAD_TALISMAN_URL)
templates.env.globals["couple_talisman_url"] = direct_checkout(GUMROAD_COUPLE_URL)


def resolve_checkout() -> dict[str, str]:
    """Which checkout the buy buttons point at: Gumroad first, then Lemon Squeezy.

    Read at request time so a dashboard change (or a test) takes effect without a
    restart of the module-level constants.
    """
    pinned = PAYMENT_PROVIDER if PAYMENT_PROVIDER in PROVIDER_LABELS else ""
    if pinned == "gumroad":
        url, provider = GUMROAD_CHECKOUT_URL or GENERIC_CHECKOUT_URL, "gumroad"
    elif pinned == "lemonsqueezy":
        url, provider = CHECKOUT_URL or GENERIC_CHECKOUT_URL, "lemonsqueezy"
    elif GUMROAD_CHECKOUT_URL:
        url, provider = GUMROAD_CHECKOUT_URL, "gumroad"
    elif CHECKOUT_URL:
        url, provider = CHECKOUT_URL, "lemonsqueezy"
    elif GENERIC_CHECKOUT_URL:
        url, provider = GENERIC_CHECKOUT_URL, "checkout"
    else:
        url, provider = "", "gumroad"
    label = PROVIDER_LABELS.get(provider, "")
    note = (f"Secure checkout by {label}. Payment details never touch this service."
            if label else "Secure checkout. Payment details never touch this service.")
    return {"url": url, "provider": provider, "label": label or "secure checkout",
            "processor": label or "the payment provider",
            "note": note, "env_var": CHECKOUT_ENV_VARS.get(provider, "GUMROAD_CHECKOUT_URL")}


def extension_checkout(session_id: str) -> str:
    """The Gumroad link that sells one more five minutes for this session.

    The session id rides along as a URL parameter; Gumroad returns URL parameters
    to the ping in ``url_params``, so the payment can be attached to the room it
    was made from even when the buyer pays with another address. ``?wanted=true``
    is added by direct_checkout so the card form opens in one step.
    """
    target = GUMROAD_EXTENSION_URL.strip()
    if not target or not session_id:
        return ""
    parts = urlsplit(target)
    pairs = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if key.lower() not in ("wanted", EXTENSION_URL_PARAM)]
    pairs.append((EXTENSION_URL_PARAM, session_id))
    return direct_checkout(urlunsplit((parts.scheme, parts.netloc, parts.path,
                                       urlencode(pairs), parts.fragment)))


def is_extension_ping(product_id: str, permalink: str, url_params: dict[str, str],
                      short_id: str = "", product_name: str = "") -> bool:
    """Tell an extension sale from a reading sale.

    A configured extension product id wins, then the product's own identifiers
    (permalink, short id) and finally its name. Only when none of those say
    anything does the session parameter decide — it appears on the extension link
    and nowhere else. A ping that carries nothing at all is treated as a reading,
    which is the older, safe behaviour.
    """
    if GUMROAD_EXTENSION_PRODUCT_ID:
        return bool(product_id) and hmac.compare_digest(product_id,
                                                       GUMROAD_EXTENSION_PRODUCT_ID)
    slug = (permalink or "").strip().lower()
    if slug and GUMROAD_EXTENSION_SLUG and slug.split("/")[-1] == GUMROAD_EXTENSION_SLUG:
        return True
    if (short_id or "").strip() and GUMROAD_EXTENSION_SHORT_ID \
            and short_id.strip() == GUMROAD_EXTENSION_SHORT_ID:
        return True
    if "extension" in (product_name or "").strip().lower():
        return True
    if GUMROAD_PRODUCT_ID and product_id:
        return False
    return bool(url_params.get(EXTENSION_URL_PARAM))


def _slug_tail(permalink: str) -> str:
    """The product's slug, whether Gumroad sent it bare or as a full URL."""
    return (permalink or "").strip().lower().split("/")[-1]


def _name_reads_as_reading(product_name: str) -> bool:
    """Does the name name the reading bundle (its minutes, its report)?"""
    name = (product_name or "").strip().lower()
    return any(marker in name for marker in READING_NAME_MARKERS)


def _name_is_single_talisman(product_name: str) -> bool:
    """Does the name name one charm and nothing else?

    "Custom Korean Saju Talisman Wallpaper (2027)" does. The $4.99 bundle
    "5-Min Reading + 2027 Report + Custom K-Talisman" does not: it is the reading,
    and the charm is one of the three things it comes with.
    """
    name = (product_name or "").strip().lower()
    if "talisman" not in name:
        return False
    if "couple" in name or _name_reads_as_reading(name):
        return False
    return True


def is_talisman_ping(product_id: str, permalink: str, url_params: dict[str, str],
                     short_id: str = "", product_name: str = "") -> bool:
    """Tell a $3.99 single-charm sale from a reading, an extension or a couple set.

    The configured talisman product id wins. Failing that, the other products
    are ruled out **first** — the couple set, the reading, the extension — by
    their own ids, slug and (for the reading) the name words that make it the
    bundle. Only then are the talisman product's own marks read: slug, dashboard
    short id, and a name that names the charm alone (never one that also names a
    reading or a report). The last resort is the URL parameter its link carries.
    """
    if GUMROAD_TALISMAN_PRODUCT_ID:
        return bool(product_id) and hmac.compare_digest(product_id, GUMROAD_TALISMAN_PRODUCT_ID)
    # The couple set is a different product at a different price: its sale must
    # never be read as one charm, whatever its name says.
    if _couple_identifiers(product_id, permalink, short_id, product_name, url_params):
        return False
    if product_id:
        if GUMROAD_PRODUCT_ID and hmac.compare_digest(product_id, GUMROAD_PRODUCT_ID):
            return False
        if GUMROAD_EXTENSION_PRODUCT_ID and hmac.compare_digest(product_id,
                                                                GUMROAD_EXTENSION_PRODUCT_ID):
            return False
    slug = _slug_tail(permalink)
    if slug and GUMROAD_TALISMAN_SLUG and slug == GUMROAD_TALISMAN_SLUG:
        return True
    if (short_id or "").strip() and GUMROAD_TALISMAN_SHORT_ID \
            and short_id.strip() == GUMROAD_TALISMAN_SHORT_ID:
        return True
    # The main reading and the extension stay theirs, whatever else a ping says.
    if slug and GUMROAD_READING_SLUG and slug == GUMROAD_READING_SLUG:
        return False
    if _name_reads_as_reading(product_name):
        return False
    if is_extension_ping(product_id, permalink, url_params, short_id=short_id,
                         product_name=product_name):
        return False
    if _name_is_single_talisman(product_name):
        return True
    return bool(url_params.get(TALISMAN_URL_PARAM))


def _couple_identifiers(product_id: str, permalink: str, short_id: str, product_name: str,
                        url_params: dict[str, str]) -> bool:
    """Does this ping carry the couple set's own marks?

    Never by price: a discounted couple sale is still a couple sale. The reading,
    the extension and the single charm are ruled out first by their pinned ids, so
    a ping that carries one of them is never a couple sale even when a name or a
    link parameter says otherwise.
    """
    if product_id:
        for pinned in (GUMROAD_PRODUCT_ID, GUMROAD_EXTENSION_PRODUCT_ID, GUMROAD_TALISMAN_PRODUCT_ID):
            if pinned and hmac.compare_digest(product_id, pinned):
                return False
    slug = (permalink or "").strip().lower()
    if slug and GUMROAD_COUPLE_SLUG and slug.split("/")[-1] == GUMROAD_COUPLE_SLUG:
        return True
    if (short_id or "").strip() and GUMROAD_COUPLE_SHORT_ID \
            and short_id.strip() == GUMROAD_COUPLE_SHORT_ID:
        return True
    name = (product_name or "").strip().lower()
    if "couple" in name and "talisman" in name:
        return True
    return bool(url_params.get(COUPLE_URL_PARAM))


def is_couple_talisman_ping(product_id: str, permalink: str, url_params: dict[str, str],
                           short_id: str = "", product_name: str = "") -> bool:
    """Tell the $7.99 couple set from the single charm and from every other sale."""
    if GUMROAD_COUPLE_PRODUCT_ID:
        return bool(product_id) and hmac.compare_digest(product_id, GUMROAD_COUPLE_PRODUCT_ID)
    return _couple_identifiers(product_id, permalink, short_id, product_name, url_params)


def url_parameters(data: dict[str, Any]) -> dict[str, str]:
    """Gumroad's url_params, form-encoded as url_params[key]=value or as JSON."""
    out: dict[str, str] = {}
    raw = data.get("url_params")
    if isinstance(raw, dict):
        out.update({str(k): str(v) for k, v in raw.items()})
    elif isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                out.update({str(k): str(v) for k, v in parsed.items()})
        except ValueError:
            pass
    prefix = "url_params["
    for key, value in data.items():
        if isinstance(key, str) and key.startswith(prefix) and key.endswith("]"):
            out[key[len(prefix):-1]] = str(value)
    return out


# --- naive in-process rate limits (per IP) ----------------------------------
_LIMITS: dict[str, deque[float]] = defaultdict(deque)


def rate_limited(bucket: str, limit: int, window_sec: int) -> bool:
    now = time.monotonic()
    q = _LIMITS[bucket]
    while q and now - q[0] > window_sec:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return (forwarded.split(",")[0].strip() if forwarded else
            (request.client.host if request.client else "unknown"))


def base_url(request: Request) -> str:
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL
    scheme = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{scheme}://{host}"


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.init_db()
    # The first boot of this release marks the moment from which readings are
    # swept; anything older is left to its buyer (and out of the mail).
    watched_since = store.begin_report_watch()
    log.info("=" * 70)
    log.info("%s · Korean Fortune & Destiny voice service", BRAND)
    log.info("  model %s / voice %s / report %s",
             realtime.REALTIME_MODEL, realtime.REALTIME_VOICE, realtime.REPORT_MODEL)
    log.info("  openai key: %s | email: %s | lemon webhook secret: %s",
             "set" if realtime.configured() else "MISSING",
             notify.mode(),
             "set" if WEBHOOK_SECRET else "MISSING")
    checkout = resolve_checkout()
    log.info("  checkout: %s (%s)", checkout["url"] or "MISSING", checkout["provider"] or "none")
    log.info("  gumroad ping /api/webhook/gumroad · verification %s · seller %s · product %s",
             gumroad_verification() if gumroad_verification() != "none" else
             "UNVERIFIED (set GUMROAD_SIGNATURE_SECRET, GUMROAD_PING_SECRET or GUMROAD_SELLER_ID)",
             GUMROAD_SELLER_ID or "-", GUMROAD_PRODUCT_ID or "-")
    log.info("  price %s · paid session %ss · demo %ss (daily cap %s, %s per network) · db %s",
             PRICE_LABEL, SESSION_SECONDS, DEMO_SECONDS,
             DEMO_DAILY_CAP or "none", DEMO_IP_DAILY_CAP or "none", store.DB_PATH)
    log.info("  lost-link recovery: /retrieve · gumroad sales API %s · %s lookups/hour/IP · %s",
             "token set" if GUMROAD_ACCESS_TOKEN else "NO TOKEN (local sale records only)",
             RETRIEVE_LIMIT_PER_HOUR,
             "email" if notify.mode() != "off" else "shows the link on screen")
    log.info("  report sweeper: every %ss · quiet %ss · readings since %s · mails %s",
             REPORT_SWEEP_SECONDS or "off", REPORT_IDLE_SECONDS, watched_since,
             "on" if notify.mode() != "off" else "OFF (no email backend)")
    log.info("=" * 70)
    sweeper = (asyncio.create_task(_report_sweeper(), name="report-sweeper")
               if REPORT_SWEEP_SECONDS > 0 else None)
    try:
        yield
    finally:
        if sweeper:
            sweeper.cancel()
            with suppress(asyncio.CancelledError):
                await sweeper


app = FastAPI(title=f"{BRAND} — Korean Fortune & Destiny voice reading", version="1.0.0",
              lifespan=lifespan)
# The reader portraits are WebP; a slim image can ship without the system mime table,
# which would serve them as application/octet-stream.
mimetypes.add_type("image/webp", ".webp")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


def request_host(request: Request) -> str:
    """The host the visitor asked for, without the port, in lower case.

    Render terminates TLS in front of the app, so the browser's own host
    arrives in X-Forwarded-Host; the plain Host header is the fallback and
    also what a direct test client sends.
    """
    raw = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    host = raw.split(",")[0].strip().lower()
    # A port is not part of the name (`host:443`, `[::1]:8000`).
    if host.startswith("["):
        host = host.partition("]")[0] + "]"
    else:
        host = host.partition(":")[0]
    return host.rstrip(".")


@app.middleware("http")
async def the_old_address_moves_to_the_domain(request: Request, call_next):
    """A page view on an old address is answered with 301 to ksajuvoice.com.

    Only page views move: `/health` stays where Render watches it, and `/api/`
    (the Gumroad and Lemon Squeezy webhooks) must keep answering on the host
    the payment processors were given, because a redirect on a POST body would
    lose the sale. The path and the query travel unchanged.
    """
    if request_host(request) in LEGACY_HOSTS and request.method in ("GET", "HEAD"):
        path = request.scope.get("path") or "/"
        if path != "/health" and not path.startswith("/api/"):
            query = request.scope.get("query_string", b"").decode("latin-1")
            target = f"{CANONICAL_SITE}{path}" + (f"?{query}" if query else "")
            return RedirectResponse(target, status_code=301)
    return await call_next(request)


@app.middleware("http")
async def pages_are_revalidated(request: Request, call_next):
    """A page is checked before it is reused; a /static file is not.

    A phone that keeps yesterday's HTML shows yesterday's buttons. Pages carry
    no version of their own, so they are marked `no-cache` (revalidate, then a
    304 costs almost nothing), while the assets they point at carry `?v=` and
    may be cached for as long as the browser likes.
    """
    response = await call_next(request)
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response


def _is_probe(request: Request) -> bool:
    """Our own verification request: `X-KSaju-Test: 1` or `?internal=1`."""
    return analytics.is_probe(request.headers.get(analytics.SKIP_HEADER, ""),
                              request.query_params.get(analytics.SKIP_QUERY, ""))


# The shapes a request takes when no person pressed anything: a HEAD probe (a
# link checker that asks for the headers only), a browser's prefetch or
# prerender run ahead of the reader (Sec-Purpose / Purpose / X-Purpose / X-Moz),
# or a subresource request that is not a top-level page navigation
# (Sec-Fetch-Mode / Sec-Fetch-Dest, sent by every current browser). A real tap
# on a link or a button is a GET whose Sec-Fetch-Mode is `navigate` for a
# `document`; a browser old enough to send no Sec-Fetch-* header at all is left
# as a person, so nothing is lost. Counted apart in the bot bucket, never in
# the human funnel.
_PREFETCH_HINTS = ("prefetch", "prerender", "preview", "preload")


def _is_machine_request(request: Request) -> bool:
    """True when the request's own shape says a machine, not a tap, opened it.

    Only page loads are judged: a POST is the page's own beacon or a payment
    webhook (the browser marks a beacon `Sec-Fetch-Mode: cors`), so it keeps
    counting as before.
    """
    if request.method == "HEAD":
        return True
    if request.method != "GET":
        return False
    hints = " ".join((request.headers.get("sec-purpose") or "",
                      request.headers.get("purpose") or "",
                      request.headers.get("x-purpose") or "",
                      request.headers.get("x-moz") or "")).lower()
    if any(word in hints for word in _PREFETCH_HINTS):
        return True
    mode = (request.headers.get("sec-fetch-mode") or "").strip().lower()
    if mode and mode != "navigate":
        return True
    dest = (request.headers.get("sec-fetch-dest") or "").strip().lower()
    return bool(dest and dest != "document")


def _note(request: Request, name: str, path: str = "", internal: bool = False) -> None:
    """Count one anonymous step for this request.

    A probe (`internal=True`, the test header, `?internal=1`, or an owner test
    session) is filed in the test bucket and never touches the human funnel.
    A request whose shape says no person opened it (HEAD, prefetch, prerender,
    a non-navigation fetch) is filed in the bot bucket by `_is_machine_request`.
    """
    analytics.note(request.headers.get("user-agent", ""), name, path,
                   internal=bool(internal) or _is_probe(request),
                   machine=_is_machine_request(request))


def _note_referral(request: Request) -> None:
    """Count where this arrival came from, unless it is one of our own probes."""
    analytics.note_referral(request.headers.get("user-agent", ""),
                            request.headers.get("referer", ""),
                            request.query_params.get("utm_source", ""),
                            request.headers.get("host", ""), PUBLIC_BASE_URL,
                            internal=_is_probe(request),
                            machine=_is_machine_request(request))


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def landing(request: Request, background: BackgroundTasks):
    checkout = resolve_checkout()
    # Counted after the response is served, so metering never delays a page.
    background.add_task(_note, request, analytics.VIEW, "/")
    # Where the visit came from: a utm source or the referrer's hostname only,
    # folded to one short name (`quora.com`, `t.co`, `direct`). The URL itself is
    # never kept.
    background.add_task(_note_referral, request)
    return templates.TemplateResponse(request, "landing.html", {
        "brand": BRAND,
        **price_context(),
        "reading": reading_banner(reading_from_cookie(request)),
        "checkout_url": direct_checkout(checkout["url"]),
        "checkout_provider": checkout["label"],
        "checkout_processor": checkout["processor"],
        "checkout_note": checkout["note"],
        "checkout_env_var": checkout["env_var"],
        "session_minutes": minutes_label(SESSION_SECONDS),
        "demo_minutes": minutes_label(DEMO_SECONDS),
        "readers": readers.public_readers(),
        "default_reader": readers.public_card(readers.get_reader(None)),
        "webhook_ready": bool(WEBHOOK_SECRET or GUMROAD_SIGNATURE_SECRET or GUMROAD_PING_SECRET
                              or GUMROAD_SELLER_ID or GUMROAD_PRODUCT_ID),
        # The charm the five minutes end on, shown on the first screen as the sample
        # chart's own talisman — promised, not handed over: no file leaves the page.
        "talisman_sample": talisman.sample_talisman(talisman_site()),
        # The four wishes, laid side by side on the same sample chart: what the
        # choice of charm actually changes, shown before anything is paid for.
        "talisman_wishes": talisman.sample_talisman_set(talisman_site()),
        # One real chart a stranger can inspect before paying: the 2027 month
        # windows (KASI solar-term dates), the element balance and the five charm
        # paintings, all calculated from the same 1992-05-18 London sample.
        "sample": showcase.sample_showcase(),
        # The birth cities the True Solar Time field suggests, from places.py.
        "birth_cities": places.names(),
        "commit": COMMIT,
    })


@app.get("/privacy", response_class=HTMLResponse)
async def privacy(request: Request):
    """Public privacy policy — read before handing over a birth date and a voice."""
    return templates.TemplateResponse(request, "privacy.html", {
        "brand": BRAND, "commit": COMMIT, "contact_email": CONTACT_EMAIL,
    })


@app.get("/terms", response_class=HTMLResponse)
async def terms(request: Request):
    """Public terms: what a reading is (and is not), price, delivery, refunds."""
    return templates.TemplateResponse(request, "terms.html", {
        "brand": BRAND, **price_context(), "commit": COMMIT,
        "contact_email": CONTACT_EMAIL,
    })


def _guide_page(request: Request, background: BackgroundTasks, path: str) -> HTMLResponse:
    """One static BaZi guide, with the visit counted under its own path."""
    page = SEO_PAGES.get(path)
    if page is None:
        raise HTTPException(404, "Not found.")
    background.add_task(_note, request, analytics.VIEW, path)
    background.add_task(_note_referral, request)
    return templates.TemplateResponse(request, "seo_page.html", {
        "brand": BRAND,
        "site": SITE_URL,
        "price": PRICE_LABEL,
        "minutes": minutes_label(SESSION_SECONDS),
        "free_cta": seo_pages.FREE_CTA,
        "paid_cta": seo_pages.PAID_CTA,
        # The two tool pages draw the free chart in place: the same checkout door
        # the home chart uses (other guides never render it).
        "checkout_url": direct_checkout(resolve_checkout()["url"]),
        # The two tool pages show the same 1992-05-18 London sample chart the
        # home hero carries, under the form: proof of what a chart is before a
        # date is typed. Other guides do not render it (no tool, no sample).
        "sample": showcase.sample_showcase() if page.get("tool") else None,
        "page": page,
        "commit": COMMIT,
    })


# The three searches the guide pages answer, each its own address so a result
# can land on the page that answers it rather than on the front door.
@app.get("/bazi-calculator", response_class=HTMLResponse)
async def bazi_calculator(request: Request, background: BackgroundTasks):
    return _guide_page(request, background, "/bazi-calculator")


@app.get("/bazi-compatibility", response_class=HTMLResponse)
async def bazi_compatibility(request: Request, background: BackgroundTasks):
    return _guide_page(request, background, "/bazi-compatibility")


@app.get("/2027-fire-goat-bazi", response_class=HTMLResponse)
async def bazi_2027(request: Request, background: BackgroundTasks):
    return _guide_page(request, background, "/2027-fire-goat-bazi")


@app.get("/day-master", response_class=HTMLResponse)
async def day_master_hub(request: Request, background: BackgroundTasks):
    return _guide_page(request, background, "/day-master")


@app.get("/day-master/{slug}", response_class=HTMLResponse)
async def day_master_page(request: Request, background: BackgroundTasks, slug: str):
    return _guide_page(request, background, f"/day-master/{slug}")


# ---------------------------------------------------------------------------
# Offer doors: links written outside the site (Substack DM and replies, Quora)
# ---------------------------------------------------------------------------
# An offer sent in a DM carried the Gumroad address itself
# (pay.ksajuvoice.com/l/…?wanted=true). Gumroad tells us nothing until a payment
# lands, so a tap on that link never reached our counters: the offer read as
# "0 checkout_clicks" whether nobody tapped it, or fifty people did and left.
# These short doors on our own domain count the tap — the same `checkout_click`
# the page button sends, filed under /go/<what> so a DM link can be told apart
# from a button pressed on a page — keep the utm_* the message carried, and
# hand the visitor straight to the same one-step Gumroad checkout. The door is
# a GET redirect: a link preview or a crawler is filed in the bot bucket by the
# same filter as every other count, and never in the human funnel.
OFFER_DOOR_UTMS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term")


def offer_door_target(slug: str) -> str:
    """The one-step Gumroad checkout a /go/<slug> door opens; "" for an unknown door."""
    if slug == "voice":
        url = resolve_checkout()["url"]
    elif slug == "couple":
        url = GUMROAD_COUPLE_URL
    elif slug == "talisman":
        url = GUMROAD_TALISMAN_URL
    else:
        return ""
    return direct_checkout(url)


@app.get("/go/{slug}")
async def offer_door(request: Request, background: BackgroundTasks, slug: str):
    """A counted door to Gumroad for an offer written outside the site.

    The redirect answers every request the same way; only a person's GET tap
    (no HEAD, no prefetch hint, a top-level navigation) is counted in the human
    funnel. The rest land in the bot bucket (`_is_machine_request`).
    """
    target = offer_door_target(slug)
    if not target:
        raise HTTPException(404, "Not found.")
    parts = urlsplit(target)
    pairs = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if key.lower() not in OFFER_DOOR_UTMS]
    for key in OFFER_DOOR_UTMS:
        value = (request.query_params.get(key) or "").strip()
        if value:
            pairs.append((key, value[:120]))
    location = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(pairs), parts.fragment))
    background.add_task(_note, request, analytics.CHECKOUT_CLICK, f"/go/{slug}")
    return RedirectResponse(location, status_code=302)


# ---------------------------------------------------------------------------
# Search engines
# ---------------------------------------------------------------------------
# The two files a crawler asks for before it walks a site. A result in Google is
# only the beginning: /robots.txt says what may be indexed and names the sitemap,
# and /sitemap.xml lists the pages worth indexing, so a page is found without
# waiting for someone to link to it. Both name the canonical host rather than
# whatever host the request arrived on (a Render preview address, say), so what
# an engine indexes is the address people are meant to share.

# The pages a visitor may land on straight from a search result. Neither /demo
# nor the room behind it is listed on purpose — /demo only sends a visitor to the
# landing page, and /demo-room spends a free voice minute. /admin, /api,
# /retrieve and the token pages (/start, /thanks) are private and never listed.
# The BaZi guide pages sit high because they are the doors a search opens: a
# visitor who arrives there is one press from the free chart.
INDEXABLE_PAGES = (("/", "daily", "1.0"),
                   ("/bazi-calculator", "weekly", "0.9"),
                   ("/bazi-compatibility", "weekly", "0.9"),
                   ("/2027-fire-goat-bazi", "weekly", "0.9"),
                   ("/day-master", "weekly", "0.8"),
                   *((f"/day-master/{m['slug']}", "monthly", "0.6")
                     for m in seo_pages.DAY_MASTERS),
                   ("/privacy", "monthly", "0.3"),
                   ("/terms", "monthly", "0.3"))

ROBOTS_TXT = """User-agent: *
Allow: /
Disallow: /admin/
Disallow: /api/

Sitemap: {site}/sitemap.xml
"""


@app.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
async def robots_txt():
    """What a crawler may walk, and where the sitemap is."""
    return PlainTextResponse(ROBOTS_TXT.format(site=SITE_URL),
                             media_type="text/plain; charset=utf-8")


@app.get("/sitemap.xml", response_class=Response, include_in_schema=False)
async def sitemap_xml():
    """Every public page, in the form a crawler reads."""
    urls = "\n".join(
        f"  <url><loc>{SITE_URL}{path}</loc>"
        f"<changefreq>{changefreq}</changefreq>"
        f"<priority>{priority}</priority></url>"
        for path, changefreq, priority in INDEXABLE_PAGES)
    body = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
            f"{urls}\n</urlset>\n")
    return Response(content=body, media_type="application/xml; charset=utf-8")


@app.get("/thanks", response_class=HTMLResponse)
async def thanks(request: Request, sale_id: str = ""):
    """Landing spot for the Gumroad product's “Redirect URL after purchase”.

    The buyer has just paid and is standing here with the tab open: the reading is
    one press away, whether or not the Ping webhook has arrived and whether or not
    the link has been emailed. The link is handed over as the page's first action
    (the emailed copy is a backup, not the only door), the sale id is looked up
    again from the page when the webhook is still on its way, and a link that
    cannot start a reading is never shown.
    """
    sale_id = sale_id.strip()
    session = store.get_by_order(sale_id) if sale_id else None
    base = base_url(request)
    # A talisman bought on its own: no reading is prepared, so the page hands over
    # the private chart page instead of a start button, and never waits for one.
    talisman_order = store.get_talisman_by_order(sale_id) if sale_id else None
    if talisman_order and talisman_order.get("status") == "withdrawn":
        # A charm page opened by mistake for a reading sale is not an order.
        talisman_order = None
    if talisman_order:
        couple = talisman_order.get("kind") == "couple"
        return templates.TemplateResponse(request, "thanks.html", {
            "brand": BRAND, "state": "talisman_couple" if couple else "talisman",
            "masked": _mask_email(talisman_order.get("email") or ""),
            "link": (f"{base}/talisman-claim?token={talisman_order['token']}"
                     if talisman_order.get("status") != "revoked" else ""),
            "emailed": (talisman_order.get("email_status") or "").startswith("sent"),
            "price": COUPLE_PRICE_LABEL if couple else TALISMAN_PRICE_LABEL,
            "sale_id": sale_id,
            "retrieve_url": f"{base}/retrieve",
        })
    extension = store.get_extension_sale(sale_id) if sale_id else None
    if extension:
        # An extension payment: the five minutes belong to the reading the buyer
        # was in. No new link is minted — the old tab picks it up, and this page
        # is how they get back to it if that tab is gone.
        owner = store.get(extension["session_id"]) if extension.get("session_id") else None
        return remember_reading(templates.TemplateResponse(request, "thanks.html", {
            "brand": BRAND, "state": "extension", "masked": _mask_email(extension.get("email") or ""),
            "link": (f"{base}/extend?token={owner['token']}" if owner and not store.is_expired(owner) else ""),
            "report_url": (f"{base}/report/{owner['report_id']}" if owner and owner.get("report_id") else ""),
            "minutes": minutes_label(extension.get("seconds") or EXTEND_SECONDS),
            "sale_id": sale_id,
            "retrieve_url": f"{base}/retrieve",
        }), request, owner)
    if session and session.get("report_id"):
        return remember_reading(RedirectResponse(f"/report/{session['report_id']}", status_code=303),
                                request, session)
    context = thanks_context(session, base)
    context["sale_id"] = sale_id
    return remember_reading(templates.TemplateResponse(request, "thanks.html", context), request, session)


def thanks_context(session: Optional[dict[str, Any]], base: str) -> dict[str, Any]:
    """What /thanks can honestly offer this buyer right now.

    `ready` is the state that matters: a paid reading exists and can be opened
    from this page. It is chosen from the session alone — not from whether the
    mail went out — because the buyer is right here and the reading is theirs.
    """
    context: dict[str, Any] = {"brand": BRAND, "state": "preparing", "masked": "", "link": "",
                               "label": "", "left": "", "emailed": False, "report_url": "",
                               "retrieve_url": f"{base}/retrieve"}
    if not session:
        return context
    context["masked"] = _mask_email(session.get("email") or "")
    context["emailed"] = (session.get("email_status") or "").startswith("sent")
    if store.is_expired(session) or session.get("status") not in ("issued", "started"):
        context["state"] = "closed"
        return context
    if session["status"] == "issued":
        context.update(state="ready", label="Start my reading",
                       link=f"{base}/start?token={session['token']}")
        return context
    # Already opened once: hand back what is left of the five minutes, or the way
    # to buy five more if they are spent.
    left = remaining_seconds(session)
    context["left"] = f"{left // 60}:{left % 60:02d}"
    if left >= MIN_RESUME_SECONDS:
        context.update(state="ready", label="Resume my reading",
                       link=f"{base}/start?token={session['token']}")
    else:
        context.update(state="ready", label="Continue my reading",
                       link=f"{base}/extend?token={session['token']}")
    return context


@app.get("/api/purchase")
async def api_purchase(request: Request, sale_id: str = ""):
    """The same answer the /thanks page renders, for the page to ask again.

    Used while a Gumroad Ping is still on its way, so the buyer does not have to
    sit on a dead screen or go hunting in their inbox. Rate-limited like
    `/retrieve`, because it hands out a link to whoever knows the sale id.
    """
    if rate_limited("purchase_status", 120, 3600):
        raise HTTPException(429, "Too many lookups. Try again in a little while.")
    session = store.get_by_order(sale_id.strip()) if sale_id.strip() else None
    context = thanks_context(session, base_url(request))
    return JSONResponse({"state": context["state"], "link": context["link"],
                         "label": context["label"], "left": context["left"],
                         "masked": context["masked"], "emailed": context["emailed"],
                         "report_url": context["report_url"]})


# ---------------------------------------------------------------------------
# Lost-link recovery: /retrieve
# ---------------------------------------------------------------------------
# The link is a one-time credential and the deployment has no mail service yet, so
# a buyer who closes /thanks has no obvious way back. /retrieve takes the address
# they paid with and looks the sale up in two places, in this order:
#
#   1. the local sale record (Gumroad ping -> sessions row, keyed by sale id)
#   2. Gumroad's own sales API, when a token is configured — this is the road that
#      survives a redeploy wiping the SQLite file
#
# A guessed address finds nothing unless a payment was actually made with it, and
# each address is looked up at most RETRIEVE_LIMIT_PER_HOUR times an hour. When
# email delivery is configured the link is sent to that address instead of being
# printed, which is what turns the address from a guess into proof of ownership.


def _mask_email(email: str) -> str:
    email = email.strip()
    if "@" not in email:
        return ""
    user, _, domain = email.partition("@")
    if len(user) <= 2:
        return f"{user[:1]}***@{domain}"
    return f"{user[:2]}***@{domain}"


async def gumroad_find_sale(email: str) -> tuple[str, Optional[dict[str, Any]]]:
    """Ask Gumroad whether this address bought the reading.

    Returns (status, sale) where status is one of 'found', 'none', 'unconfigured'
    or 'error'. Only a sale that is neither refunded, disputed nor a test purchase
    counts as found.
    """
    if not GUMROAD_ACCESS_TOKEN:
        return "unconfigured", None
    params: dict[str, str] = {"access_token": GUMROAD_ACCESS_TOKEN, "email": email}
    if GUMROAD_PRODUCT_ID:
        params["product_id"] = GUMROAD_PRODUCT_ID
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(f"{GUMROAD_API_BASE}/v2/sales", params=params)
        payload = resp.json() if resp.content else {}
    except Exception as exc:
        log.warning("Gumroad sale lookup failed for a /retrieve request: %s", exc)
        return "error", None
    if resp.status_code >= 400:
        log.error("Gumroad sale lookup answered %s: %s", resp.status_code, str(payload)[:200])
        return "error", None
    sales = payload.get("sales") if isinstance(payload, dict) else None
    if not isinstance(sales, list):
        log.warning("Gumroad sale lookup returned an unexpected body: %s", str(payload)[:200])
        return "error", None

    wanted = store.normalize_email(email)
    for sale in sales:
        if not isinstance(sale, dict):
            continue
        if store.normalize_email(str(sale.get("email") or "")) != wanted:
            continue
        product_id = str(sale.get("product_id") or "")
        permalink = str(sale.get("product_permalink") or sale.get("permalink") or "")
        short_id = str(sale.get("short_product_id") or "")
        product_name = str(sale.get("product_name") or "")
        params = url_parameters(sale)
        # A charm (single or couple) or an extension is another product: it must
        # never mint a reading link, however the sale reached this lookup.
        if is_couple_talisman_ping(product_id, permalink, params,
                                   short_id=short_id, product_name=product_name):
            continue
        if is_talisman_ping(product_id, permalink, params,
                            short_id=short_id, product_name=product_name):
            continue
        if is_extension_ping(product_id, permalink, params,
                             short_id=short_id, product_name=product_name):
            continue
        if GUMROAD_PRODUCT_ID and product_id not in ("", GUMROAD_PRODUCT_ID):
            continue
        if str(sale.get("refunded") or "").strip().lower() in TRUTHY:
            continue
        if str(sale.get("disputed") or "").strip().lower() in TRUTHY:
            continue
        if str(sale.get("test") or "").strip().lower() in TRUTHY and not GUMROAD_ALLOW_TEST:
            continue
        sale_id = str(sale.get("id") or sale.get("sale_id") or "").strip()
        if not sale_id or store.is_revoked(sale_id):
            continue
        return "found", sale
    return "none", None


def withdraw_stray_talisman(sale_id: str) -> bool:
    """Close a talisman page that belongs to a sale which is really the reading.

    From 2026-12-31 the $4.99 bundle's Gumroad name carries "Talisman", and the
    old name fallback in the ping classifier filed every reading sale as a single
    charm. When the same sale is now read as the reading it is, that charm page
    goes away: the buyer paid for a reading, not a charm.
    """
    order = store.get_talisman_by_order(sale_id) if sale_id else None
    if not order or order.get("status") == "withdrawn":
        return False
    if store.withdraw_talisman(sale_id):
        log.info("Talisman order %s withdrawn — sale %s was the reading, not a charm",
                 order["id"], sale_id)
        return True
    return False


def session_from_gumroad_sale(sale: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Recreate the paid session from a Gumroad sale record (idempotent on sale id)."""
    sale_id = str(sale.get("id") or sale.get("sale_id") or "").strip()
    if not sale_id:
        return None
    existing = store.get_by_order(sale_id)
    if existing:
        withdraw_stray_talisman(sale_id)
        return existing
    amount: Optional[int] = None
    try:
        amount = int(sale.get("price")) if sale.get("price") is not None else None
    except (TypeError, ValueError):
        amount = None
    session = store.create_session(
        kind="paid", email=str(sale.get("email") or "")[:120], order_id=sale_id,
        amount_cents=amount, currency=str(sale.get("currency") or "").upper()[:8],
    )
    store.set_email_status(session["id"], "recovered from the Gumroad sales API")
    withdraw_stray_talisman(sale_id)
    log.info("Paid session %s recreated from Gumroad sale %s for /retrieve", session["id"], sale_id)
    return session


def talisman_retrieval_rows(orders: list[dict[str, Any]], base: str) -> list[dict[str, str]]:
    """A talisman purchase, for /retrieve: its private page, or why it is closed."""
    rows: list[dict[str, str]] = []
    for order in orders:
        if order.get("status") == "withdrawn":
            # Opened by mistake for a reading sale; the reading's own link is
            # the one this buyer is shown.
            continue
        couple = order.get("kind") == "couple"
        if order.get("status") == "revoked":
            rows.append({"label": "Couple talismans — refunded" if couple else "Talisman — refunded",
                         "url": "",
                         "note": "This purchase was refunded, so its page no longer opens.",
                         "kind": "revoked"})
            continue
        rows.append({"label": "Open your two 2027 talismans" if couple
                     else "Open your 2027 talisman",
                     "url": f"{base}/talisman-claim?token={order['token']}",
                     "note": (("Your couple page keeps working — enter or check both sets of birth "
                               "details and save both wallpapers again.") if couple else
                              ("Your custom page keeps working — enter or check your birth details and "
                               "save the wallpaper again.")),
                     "kind": "talisman"})
    return rows


def retrieval_rows(sessions: list[dict[str, Any]], base: str) -> list[dict[str, str]]:
    """Turn sale records into what the buyer may be shown, never inventing one."""
    rows: list[dict[str, str]] = []
    for session in sessions:
        if session.get("report_id"):
            rows.append({"label": "Your written report", "url": f"{base}/report/{session['report_id']}",
                         "note": "This reading is complete — the report is yours to keep.",
                         "kind": "report"})
        elif session.get("status") == "issued" and not store.is_expired(session):
            rows.append({"label": "Open your reading",
                         "url": f"{base}/start?token={session['token']}",
                         "note": "Works once.", "kind": "start"})
        elif session.get("status") == "started":
            rows.append({"label": "Reading already started", "url": "",
                         "note": "A reading was started with this purchase, so the link has been "
                                 "used. Its report appears here once the call has ended.",
                         "kind": "started"})
        elif session.get("status") == "revoked":
            rows.append({"label": "Refunded", "url": "",
                         "note": "This purchase was refunded, so its link no longer opens.",
                         "kind": "revoked"})
        else:
            rows.append({"label": "Link expired", "url": "",
                         "note": "This link was valid for a limited time and has expired.",
                         "kind": "expired"})
    return rows


def _retrieve_context(request: Request) -> dict[str, Any]:
    return {"brand": BRAND, "email": "", "state": "form", "rows": [], "masked": "",
            "message": "", "api": "", "delivery": notify.mode(),
            "retrieve_url": f"{base_url(request)}/retrieve"}


@app.get("/retrieve", response_class=HTMLResponse)
async def retrieve_form(request: Request):
    return templates.TemplateResponse(request, "retrieve.html", _retrieve_context(request))


@app.post("/retrieve", response_class=HTMLResponse)
async def retrieve_submit(request: Request):
    ip = client_ip(request)
    if rate_limited(f"retrieve:{ip}", limit=RETRIEVE_LIMIT_PER_HOUR, window_sec=3600):
        context = _retrieve_context(request)
        context.update(state="error", message="Too many lookups from this network. Please wait a "
                                               "little while and try again.")
        return templates.TemplateResponse(request, "retrieve.html", context, status_code=429)

    try:
        form = await request.form()
    except Exception:
        form = {}
    raw = str(form.get("email") or "")
    email = store.normalize_email(raw)
    context = _retrieve_context(request)
    context["email"] = email
    if "@" not in email or email.startswith("@") or email.endswith("@") or " " in email or len(email) > 120:
        context.update(state="error", message="Please enter the email address you paid with.")
        return templates.TemplateResponse(request, "retrieve.html", context, status_code=400)

    sessions = store.paid_sessions_for_email(email)
    talisman_orders = store.talisman_orders_for_email(email)
    # Gumroad is asked whenever this address has no reading on record yet — even
    # when a talisman page is on record. Until 2027-01-02 the ping classifier read
    # the $4.99 bundle's "... + Custom K-Talisman" name as a single charm and
    # filed a reading sale there; the fixed classifier sorts the Gumroad sale out
    # again, and a reading mints its session (and withdraws the stray charm page).
    # A real charm sale is recognised as one by the same classifier and is left
    # alone.
    if not sessions and GUMROAD_ACCESS_TOKEN:
        lookup, sale = await gumroad_find_sale(email)
        context["api"] = lookup
        if lookup == "found" and sale:
            recovered = session_from_gumroad_sale(sale)
            if recovered:
                sessions = [recovered]
                talisman_orders = [order for order in store.talisman_orders_for_email(email)
                                   if order.get("status") != "withdrawn"]
    else:
        talisman_orders = [order for order in talisman_orders
                           if order.get("status") != "withdrawn"]

    rows = retrieval_rows(sessions, base_url(request))
    rows += talisman_retrieval_rows(talisman_orders, base_url(request))
    context["masked"] = _mask_email(email)
    context["rows"] = rows
    log.info("/retrieve lookup from %s: %d sale(s) for %s (api: %s)",
             ip, len(rows), context["masked"] or "?", context["api"] or "not used")

    if not rows:
        context["state"] = "none"
        context["message"] = ("We could not find a purchase for that address. Check the exact "
                              "address on your Gumroad receipt — it is the address the link was "
                              "sent to. If it still does not appear, reply to your receipt and a "
                              "person will send the link by hand.")
        return templates.TemplateResponse(request, "retrieve.html", context)

    links = [(row["label"], row["url"]) for row in rows if row["url"]]
    delivery = notify.mode()
    context["delivery"] = delivery
    if links and delivery != "off" and not RETRIEVE_SHOW_ON_SCREEN:
        subject, text, html = notify.retrieve_email(links, BRAND, context["masked"])
        result = await notify.send(email, subject, text, html)
        log.info("/retrieve delivery to %s: %s", context["masked"], result)
        if result.startswith("sent"):
            context["state"] = "emailed"
            context["rows"] = []
            return templates.TemplateResponse(request, "retrieve.html", context)
        context["message"] = ("We found your purchase but could not email it just now — here is "
                              "the link instead.")
    context["state"] = "show"
    return templates.TemplateResponse(request, "retrieve.html", context)


# ---------------------------------------------------------------------------
# The $3.99 talisman, bought on its own: /talisman-claim
# ---------------------------------------------------------------------------
# A talisman sale ("k-saju-talisman") never mints a reading. The webhook gives it
# its own row, and this page is the whole product: the buyer enters a birth date,
# a birth time (or "unknown"), a gender and one wish; the engine draws the chart
# and the charm is the same one a paid five minutes end on — cut from saju.py and
# talisman.py, drawn at 1080x1920 on the buyer's own device and saved there.
#
# The page keeps working (there is nothing to spend and the same chart always draws
# the same talisman), so a buyer can come back to it, correct a birth time, and
# save the picture again. A refund closes it.

TALISMAN_DATE_RE = re.compile(r"(?P<y>\d{4})\s*[-./]\s*(?P<m>\d{1,2})\s*[-./]\s*(?P<d>\d{1,2})")
TALISMAN_TIME_RE = re.compile(r"(?P<h>\d{1,2})\s*:\s*(?P<mi>\d{2})")


def talisman_summary(chart: dict[str, Any], wish: str = "",
                     wish_for: str = talisman.DEFAULT_WISH_TYPE) -> dict[str, Any]:
    """The one page of 2027 that comes with the wallpaper — all of it calculated.

    Nothing here is written for the moment: the Day Master's picture, the season
    and element balance, the 2027 pillar read against this chart, and the month
    window the charm itself is built on. The wish and the purpose are the only
    things the buyer chose, and they are repeated back, never interpreted.
    """
    plain = saju.plain_chart(chart, 2027)
    year = saju.sewoon(2027, chart)
    month = talisman.breathing_month(chart, 2027) or {}
    percents = chart.get("element_percent") or {}
    counts = chart.get("elements") or {}
    purpose = talisman.WISH_TYPES[talisman.wish_type(wish_for)]
    return {
        "day_master": plain["day_master"],
        "day_line": plain["day"]["line"],
        "day_image": plain["day"]["image"],
        "season": chart.get("season") or "",
        "dominant": chart.get("dominant_element") or "",
        "missing": list(chart.get("missing_elements") or []),
        "elements": [{"name": name, "count": counts.get(name, 0),
                      "percent": round(percents.get(name, 0))}
                     for name in saju.ELEMENTS],
        "year": {"hanja": year.get("hanja") or "", "animal": year.get("animal") or "",
                 "label": year.get("label") or "", "theme": year.get("theme") or "",
                 "god": (year.get("ten_god") or {}).get("english") or "",
                 "god_meaning": (year.get("ten_god") or {}).get("meaning") or ""},
        "month": {"animal": month.get("animal") or "", "hanja": month.get("hanja") or "",
                  "starts": month.get("starts") or "", "ends": month.get("ends") or "",
                  "window": talisman._window(month) if month.get("starts") else ""},
        "line": talisman.comfort_line(chart, month) if chart.get("day_master") else "",
        "type": {"key": purpose["key"], "emoji": purpose["emoji"], "title": purpose["title"],
                 "hanja": purpose["hanja"], "korean": purpose["korean"],
                 "intent": purpose["intent"]},
        "wish": wish,
    }


def _claim_type(form: Any) -> str:
    """The purpose chosen on the claim form, kept to the four the engine knows."""
    try:
        raw = form.get("talisman_type")
    except AttributeError:
        raw = ""
    return talisman.wish_type(str(raw or ""))


def _birth_from_fields(raw_date: str, raw_time: str, time_unknown: bool, calendar: str,
                       gender: str, leap: bool, wish: str = "") -> tuple[dict[str, Any],
                                                                        Optional[dict[str, Any]], str]:
    """One person's four fields, read into (birth details, chart, error).

    The checks are the ones the reading uses: a real calendar date inside the
    engine's range, solar or lunar, an hour only when it was actually given, and
    never an invented one. An error is a sentence for the buyer, not an exception.
    """
    birth: dict[str, Any] = {"calendar": calendar if calendar in ("solar", "lunar") else "solar",
                             "leap": bool(leap), "gender": gender,
                             "time_known": not time_unknown, "wish": wish}
    match = TALISMAN_DATE_RE.search(raw_date)
    if not match:
        return birth, None, "Enter the date of birth as YYYY-MM-DD."
    year, month, day = int(match.group("y")), int(match.group("m")), int(match.group("d"))
    birth.update(year=year, month=month, day=day)

    hour: Optional[int] = None
    minute = 0
    if not time_unknown:
        clock = TALISMAN_TIME_RE.search(raw_time)
        if not clock:
            return birth, None, ("Enter the birth time, or tick “I don’t know my birth time” — "
                                 "the chart is then drawn from three pillars.")
        hour, minute = int(clock.group("h")), int(clock.group("mi"))
        birth.update(hour=hour, minute=minute)

    try:
        drawn = saju.BirthInput.from_dict({
            "calendar": birth["calendar"], "year": year, "month": month, "day": day,
            "leap": birth["leap"], "time_known": birth["time_known"],
            "hour": hour, "minute": minute, "gender": gender, "tz_offset": 9.0,
            "concern": "new_year",
        })
        drawn.validate()
        chart = saju.build_chart(drawn)
    except (saju.SajuError, ValueError) as exc:
        return birth, None, str(exc) or "That date could not be read — please check it."
    return birth, chart, ""


def _claim_template(couple: bool) -> str:
    return "talisman-couple.html" if couple else "talisman.html"


def _talisman_page_context(request: Request, order: Optional[dict[str, Any]] = None,
                           token: str = "") -> dict[str, Any]:
    base = base_url(request)
    return {
        "brand": BRAND,
        "state": "form",
        "token": token,
        "masked": _mask_email((order or {}).get("email") or ""),
        "price": TALISMAN_PRICE_LABEL,
        "retrieve_url": f"{base}/retrieve",
        "error": "",
        "birth": (order or {}).get("birth") or {},
        "wish": (order or {}).get("wish") or "",
        "types": talisman.wish_type_list(),
        "chosen_type": talisman.wish_type((order or {}).get("talisman_type") or ""),
        "talisman": None,
        "summary": None,
    }


def _couple_page_context(request: Request, order: Optional[dict[str, Any]] = None,
                         token: str = "") -> dict[str, Any]:
    base = base_url(request)
    return {
        "brand": BRAND,
        "state": "form",
        "token": token,
        "masked": _mask_email((order or {}).get("email") or ""),
        "price": COUPLE_PRICE_LABEL,
        "retrieve_url": f"{base}/retrieve",
        "error": "",
        "birth_a": (order or {}).get("birth") or {},
        "birth_b": (order or {}).get("partner_birth") or {},
        "wish": (order or {}).get("wish") or "",
        "types": talisman.wish_type_list(),
        "chosen_type": talisman.wish_type((order or {}).get("talisman_type") or ""),
        "talisman_mine": None,
        "talisman_partner": None,
        "summary_mine": None,
        "summary_partner": None,
        "compat": None,
    }


def _compat_view(compat: Optional[dict[str, Any]]) -> dict[str, Any]:
    """The pair's reading, cut down to what the couple page may show.

    The four pillars and the two birth charts stay out of the page entirely: the
    page says what the calculated relation is and which month opens for both, and
    nothing that would print either person's chart.
    """
    data = compat or {}
    months = data.get("months") or {}
    harmony = data.get("harmony") or {}

    def month_view(item: Optional[dict[str, Any]]) -> dict[str, str]:
        if not item:
            return {}
        return {"animal": item.get("animal") or "", "hanja": item.get("hanja") or "",
                "window": talisman._window(item) if item.get("starts") else ""}

    return {
        "one_line": data.get("one_line") or "",
        "day_line": data.get("day_line") or "",
        "band": harmony.get("band") or "",
        "band_line": harmony.get("line") or "",
        "score": harmony.get("score"),
        "best": month_view(months.get("best")),
        "good": [month_view(item) for item in (months.get("good") or [])][:4],
        "hardest": month_view(months.get("hardest")),
    }


@app.get("/talisman-claim", response_class=HTMLResponse)
async def talisman_claim(request: Request, token: str = "", edit: int = 0):
    token = token.strip()
    order = store.get_talisman_by_token(token) if token else None
    couple = bool(order and order.get("kind") == "couple")
    page = _claim_template(couple)
    context = (_couple_page_context if couple else _talisman_page_context)(request, order, token)
    if not order:
        context["state"] = "invalid"
        # An address without its token is not a broken page, it is an address that
        # arrived without its link: a mail app that wraps links, a preview card, a
        # person who typed it from memory. It says where to find the page again and
        # answers 200, so mail scanners and previews do not file the short address
        # as dead. A token that is present but unknown is still a 404 — nothing
        # opens there, and saying so is honest.
        status_code = 200 if not token else 404
        return templates.TemplateResponse(request, page, context, status_code=status_code)
    if order.get("status") == "revoked":
        context["state"] = "revoked"
        return templates.TemplateResponse(request, page, context, status_code=410)
    if order.get("status") == "withdrawn":
        # Not a charm purchase: this sale was the $4.99 reading.
        context["state"] = "withdrawn"
        return templates.TemplateResponse(request, page, context, status_code=410)
    wish_for = talisman.wish_type(order.get("talisman_type") or "")
    chart = order.get("chart")
    if couple:
        partner_chart = order.get("partner_chart")
        if chart and partner_chart and not edit:
            compat = order.get("compat") or saju.build_compatibility(chart, partner_chart)
            mine, partner = talisman.build_couple_talismans(chart, partner_chart, compat,
                                                            site=talisman_site(), wish_for=wish_for)
            context.update(state="ready", talisman_mine=mine, talisman_partner=partner,
                           compat=_compat_view(compat),
                           summary_mine=talisman_summary(chart, order.get("wish") or "", wish_for),
                           summary_partner=talisman_summary(partner_chart, "", wish_for),
                           wish=order.get("wish") or "", chosen_type=wish_for)
            return templates.TemplateResponse(request, page, context)
        context["state"] = "form"
        return templates.TemplateResponse(request, page, context)
    if chart and not edit:
        context.update(state="ready",
                       talisman=talisman.build_talisman(chart, site=talisman_site(),
                                                        wish_for=wish_for),
                       summary=talisman_summary(chart, order.get("wish") or "", wish_for),
                       wish=order.get("wish") or "", chosen_type=wish_for)
        return templates.TemplateResponse(request, page, context)
    context["state"] = "form"
    return templates.TemplateResponse(request, page, context)


@app.post("/talisman-claim", response_class=HTMLResponse)
async def talisman_claim_submit(request: Request):
    ip = client_ip(request)
    if rate_limited(f"talisman:{ip}", limit=40, window_sec=3600):
        raise HTTPException(429, "Too many tries from this network. Please wait a little while.")
    try:
        form = await request.form()
    except Exception:
        form = {}
    token = str(form.get("token") or "").strip()
    order = store.get_talisman_by_token(token) if token else None
    couple = bool(order and order.get("kind") == "couple")
    page = _claim_template(couple)
    context = (_couple_page_context if couple else _talisman_page_context)(request, order, token)
    if not order:
        context["state"] = "invalid"
        return templates.TemplateResponse(request, page, context, status_code=404)
    if order.get("status") == "revoked":
        context["state"] = "revoked"
        return templates.TemplateResponse(request, page, context, status_code=410)
    if order.get("status") == "withdrawn":
        context["state"] = "withdrawn"
        return templates.TemplateResponse(request, page, context, status_code=410)
    if couple:
        return _couple_claim_submit(request, form, order, context, token)

    raw_date = str(form.get("birth_date") or "").strip()
    raw_time = str(form.get("birth_time") or "").strip()
    time_unknown = str(form.get("time_unknown") or "").strip().lower() in TRUTHY
    calendar = str(form.get("calendar") or "solar").strip().lower()
    gender = str(form.get("gender") or "unspecified").strip().lower()
    wish = " ".join(str(form.get("wish") or "").split())[:200]
    wish_for = _claim_type(form)
    birth, chart, error = _birth_from_fields(raw_date, raw_time, time_unknown, calendar,
                                             gender, bool(form.get("leap")), wish)
    context.update(birth=birth, wish=wish, chosen_type=wish_for)
    if error or not chart:
        context.update(state="form", error=error or "That date could not be read — please check it.")
        return templates.TemplateResponse(request, page, context, status_code=400)

    if not store.claim_talisman(token, birth, chart, wish, talisman_type=wish_for):
        context["state"] = "revoked"
        return templates.TemplateResponse(request, page, context, status_code=410)
    log.info("Talisman order %s claimed — chart drawn, wish kept: %s, purpose: %s",
             order["id"], "yes" if wish else "no", wish_for)
    return RedirectResponse(f"/talisman-claim?token={quote(token)}", status_code=303)


def _couple_claim_submit(request: Request, form: Any, order: dict[str, Any],
                         context: dict[str, Any], token: str) -> HTMLResponse:
    """Both people's details in one form: two charts, one read between them."""
    page = _claim_template(True)
    wish = " ".join(str(form.get("wish") or "").split())[:200]
    wish_for = _claim_type(form)
    parsed: dict[str, tuple[dict[str, Any], Optional[dict[str, Any]]]] = {}
    error = ""
    for tag, label in (("a", "Person 1 (you)"), ("b", "Person 2 (your partner)")):
        birth, chart, problem = _birth_from_fields(
            str(form.get(f"date_{tag}") or "").strip(),
            str(form.get(f"time_{tag}") or "").strip(),
            str(form.get(f"time_unknown_{tag}") or "").strip().lower() in TRUTHY,
            str(form.get(f"calendar_{tag}") or "solar").strip().lower(),
            str(form.get(f"gender_{tag}") or "unspecified").strip().lower(),
            bool(form.get(f"leap_{tag}")),
            wish,
        )
        parsed[tag] = (birth, chart)
        if problem and not error:
            error = f"{label}: {problem}"
    context.update(birth_a=parsed["a"][0], birth_b=parsed["b"][0],
                   wish=wish, chosen_type=wish_for)
    chart_a, chart_b = parsed["a"][1], parsed["b"][1]
    if error or not chart_a or not chart_b:
        context.update(state="form", error=error or "That date could not be read — please check it.")
        return templates.TemplateResponse(request, page, context, status_code=400)

    compat = saju.build_compatibility(chart_a, chart_b)
    if not store.claim_couple_talisman(token, parsed["a"][0], chart_a, parsed["b"][0], chart_b,
                                       compat, wish, wish_for):
        context["state"] = "revoked"
        return templates.TemplateResponse(request, page, context, status_code=410)
    log.info("Couple talisman order %s claimed — two charts, harmony %s, purpose %s",
             order["id"], (compat.get("harmony") or {}).get("score"), wish_for)
    return RedirectResponse(f"/talisman-claim?token={quote(token)}", status_code=303)

def reading_over_page(request: Request, session: dict[str, Any]) -> HTMLResponse:
    """The screen a paid reading ends on when its minutes are spent.

    The five minutes are gone, and the next step is the only thing on the page:
    five more minutes for $4.99 — the same chart, the same reader, everything
    said carried over. A second reading is one link away for the buyer who would
    rather start a fresh question.
    """
    budget = reading_budget(session)
    spent = max(0, int(session.get("spent_sec") or 0))
    pending, used = store.extension_counts(session["id"])
    if pending:
        title = "Your five more minutes are waiting"
        body = ("Five more minutes have already been paid for this reading. Open them and the "
                "reader carries on from exactly where you stopped — same chart, same thread.")
        cta_label = f"Open my {minutes_label(EXTEND_SECONDS)} more minutes"
        cta_sub = "Already paid · no second charge"
    else:
        title = "Your five minutes are complete"
        body = ("Every minute of this reading has been used. If the question is not finished, "
                f"continue with the same reader for {minutes_label(EXTEND_SECONDS)} more minutes "
                f"for {EXTEND_PRICE_LABEL} — your chart and everything you said are kept and "
                "carried into the next five minutes.")
        cta_label = f"Continue — {minutes_label(EXTEND_SECONDS)} more minutes · {EXTEND_PRICE_LABEL}"
        cta_sub = "Same chart, same reader · payment on Gumroad"
    # One press, not two: with nothing paid yet the button opens the Gumroad card
    # form for this very reading, the session id riding along so the payment is
    # attached to this room. A paid-but-unopened block still goes through the
    # room, which opens it on the spot. Without a configured extension product
    # there is nothing to buy, so the room's own sheet stays the door.
    room_url = f"/extend?token={session['token']}"
    if pending:
        cta_href = room_url
    else:
        cta_href = extension_checkout(session["id"]) or room_url
    context = {
        "brand": BRAND,
        "title": title,
        "body": body,
        "meter": (f"{minutes_label(spent)} of {minutes_label(budget)} minutes used"
                  f" · {used} continuation block{'s' if used != 1 else ''} bought"),
        "meter_percent": (min(100, round(100 * spent / budget)) if budget else 100),
        "cta_href": cta_href,
        "cta_external": cta_href.startswith("http"),
        # The card form opens in a second tab: this page stays and watches for the
        # payment, so the five more minutes open without another press.
        "room_url": room_url,
        "watch_token": session["token"],
        "watch_param": "token",
        "watch": cta_href.startswith("http"),
        "cta_label": cta_label,
        "cta_sub": cta_sub,
        "cta2_href": direct_checkout(resolve_checkout()["url"]) or "/#pricing",
        "cta2_label": f"Or start a new {minutes_label(SESSION_SECONDS)}-minute reading · {PRICE_LABEL}",
        "report_url": (f"/report/{session['report_id']}" if session.get("report_id") else ""),
    }
    return templates.TemplateResponse(request, "reading_over.html", context, status_code=409)


def demo_limited(request: Request, *, title: str, body: str, detail: str,
                 meter: str = "") -> HTMLResponse | JSONResponse:
    """What a visitor meets when the free minute is already spent.

    A browser gets the same dark stage as the first screen: one headline saying
    which limit they met, the $4.99 reading as the single gold action, and a way
    back home — never the raw ``{"detail": ...}`` that reads as a broken site.
    An API caller still gets that JSON, with the same 429 and the same words.
    """
    if wants_json(request):
        return JSONResponse({"detail": detail}, status_code=429)
    checkout = resolve_checkout()
    return templates.TemplateResponse(request, "demo_limited.html", {
        "brand": BRAND, **price_context(), "title": title, "body": body, "meter": meter,
        "buy_href": direct_checkout(checkout["url"]) or "/#pricing",
        "session_minutes": minutes_label(SESSION_SECONDS),
        "commit": COMMIT,
    }, status_code=429)


@app.get("/demo")
@app.get("/demo-room")
async def demo(request: Request, background: BackgroundTasks, reader: str = "", mode: str = "",
               dob: str = "", concern: str = "", gender: str = "", calendar: str = "",
               birth_time: str = "", leap: str = "", place: str = "",
               partner_dob: str = "", partner_calendar: str = "", partner_leap: str = "",
               partner_birth_time: str = "", partner_gender: str = "", partner_name: str = "",
               partner_place: str = ""):
    """The free preview room — one minute of typed chat, no microphone.

    `/demo` is the door the landing page's free chart opens ("Start My
    60-Second Free Chat — Chat · No Mic"), and `/demo-room` is the same room
    under the address it has had since the free minute: an old link keeps working
    either way. The room is chat only — no Realtime session is minted for it, so
    a visitor costs a text-model answer — and the minute is counted from the
    visitor's first typed question, not from the page, so nobody is hurried
    before they have asked anything.
    """
    ip = client_ip(request)
    # The date of birth typed on the first screen: carried through the redirect
    # so the room can draw the chart and open by itself, no second form.
    carried = prefill_birth(dob, concern, gender, calendar, birth_time, leap, place)
    if not carried.get("dob"):
        # A free door opened with no usable birth date cannot draw a chart: it is
        # a crawler following an old /demo link, a prefetch, or a stale bookmark.
        # It is counted apart (anonymous, day and count only), and it mints NO
        # session and spends NO free preview — otherwise bots alone would eat the
        # day's 100 free minutes before a real visitor arrived. Send it to the
        # first screen's date field instead (`#hook` is the hero form the gold
        # button belongs to), which is where a person types one.
        background.add_task(_note, request, analytics.DEMO_NO_DATE, "/demo-room")
        log.info("Demo door %s opened without a birth date — sent to the first screen's date field", ip)
        return RedirectResponse("/?from=demo#hook", status_code=302)

    # A burst of taps in one hour: still a page, never the raw 429 a browser
    # would show as a broken site. The hourly window sits above the two caps,
    # so this is what a visitor sees once they keep pressing past them.
    if rate_limited(f"demo:{ip}", limit=5, window_sec=3600):
        log.info("Demo blocked for %s: hourly limit reached", ip)
        return demo_limited(
            request,
            title="The free preview needs a moment",
            body=("This network has opened several free previews in the last hour. Give it a little "
                  f"while and the free 60-second chat opens again — or take the whole reading now: "
                  f"{minutes_label(SESSION_SECONDS)} minutes of live chat or voice for {PRICE_LABEL}, "
                  "no subscription."),
            meter="Free preview · the hourly window is full",
            detail="Too many demo sessions from this network. Please try again later.")

    # Two caps keep the free room from becoming a free faucet for the OpenAI
    # voice API: a whole-service daily ceiling, and a small per-network one so a
    # single visitor cannot walk off with the day's supply. Neither opens a session.
    used_today, used_from_ip = store.demo_hits_today(ip)
    if DEMO_DAILY_CAP and used_today >= DEMO_DAILY_CAP:
        log.info("Demo blocked for %s: daily cap of %s reached", ip, DEMO_DAILY_CAP)
        return demo_limited(
            request,
            title="Today's free demo quota is full",
            body=(f"Today's free demo quota is full — every free 60-second chat has been "
                  "taken. You can still preview your full Four Pillars chart for "
                  f"free on the home page, or start the full {minutes_label(SESSION_SECONDS)}-minute "
                  f"reading right now for {PRICE_LABEL}."),
            meter="Free preview · all of today's slots are used",
            detail="Today's free demo quota is full. Please try again tomorrow.")
    if DEMO_IP_DAILY_CAP and used_from_ip >= DEMO_IP_DAILY_CAP:
        log.info("Demo blocked for %s: %s per-network demos already used", ip, used_from_ip)
        return demo_limited(
            request,
            title="You've used today's free preview",
            body=("This connection has already had today's free demo. You can still preview your "
                  "full Four Pillars chart for free on the home page, or start the full "
                  f"{minutes_label(SESSION_SECONDS)}-minute reading right now for {PRICE_LABEL}."),
            meter=(f"Free preview · {used_from_ip} of {DEMO_IP_DAILY_CAP} used from "
                   "this connection today"),
            detail="Too many demo sessions from this network. Please try again later.")

    session = store.create_session(kind="demo", ttl=timedelta(hours=1))
    store.record_demo_hit(ip)
    background.add_task(_note, request, analytics.DEMO_START, "/demo-room")
    log.info("Demo session %s issued to %s (%s/%s today, %s/%s from this network)",
             session["id"], ip, used_today + 1, DEMO_DAILY_CAP or "∞",
             used_from_ip + 1, DEMO_IP_DAILY_CAP or "∞")
    chosen_id = reader.strip().lower()
    suffix = f"&reader={chosen_id}" if readers.is_known(chosen_id) else ""
    # The free room is typed, always: no microphone, no Realtime voice, whichever
    # door the visitor came through or which mode an old link carried.
    suffix += "&mode=chat"
    if carried.get("dob"):
        suffix += f"&{urlencode(carried)}"
    carried_partner = prefill_partner(partner_dob, partner_calendar, partner_leap,
                                      partner_birth_time, partner_gender, partner_name,
                                      partner_place)
    if carried_partner.get("dob"):
        # The pair typed on the landing page's chart travels into the free minute
        # under its own prefix, so the room opens already knowing both people.
        suffix += "&" + urlencode({f"partner_{key}": value
                                   for key, value in carried_partner.items()})
    return RedirectResponse(f"/start?token={session['token']}{suffix}", status_code=303)


@app.get("/r/{token}")
async def short_link(token: str):
    """The same private link, short enough to keep as a bookmark: /r/<token>."""
    return RedirectResponse(f"/start?token={token}", status_code=303)


@app.get("/admin/free-test")
async def admin_free_test(request: Request, token: str = "", kind: str = "paid",
                          reader: str = "", mode: str = "", dob: str = "",
                          concern: str = "", gender: str = "", calendar: str = "",
                          birth_time: str = "", leap: str = "", sample: str = "",
                          place: str = "", deep: str = ""):
    """Mint a free test reading for the owner — the same rooms, no payment.

    `/admin/free-test?token=<ADMIN_TOKEN>&kind=paid|demo`. `paid` is the real
    five minutes, ending in the whole written report and the charm; `demo` is
    the free minute. Both are ordinary sessions marked as tests: they are never
    counted in the day's demo caps, the visit counters or the sales numbers, and
    the report sweeper neither writes one up nor mails it. Each visit mints a
    fresh link, so testing again is opening the link again.

    Without a date the room opens on its intake form, so the owner can type a
    real birth date, solar or lunar, and a birth hour before starting. The URL
    carries them: `&dob=1973-03-15&calendar=lunar&birth_time=05:30`. `&sample=1`
    is the explicit one-tap test, which opens on the sample chart instead.

    The room a test opens is the house reading — the long one: the same room,
    chart and reader a visitor gets, answered with ``prompts.DEEP_NOTE`` — room to
    reason per turn, no repeated evidence between turns, and a comparison question
    ("why A and not B") answered as a comparison.

    `&deep=0` (or `false`, `no`, `off`) opens the short room instead: three to
    five sentences a turn, the reading this service was sold with before
    2026-12-15, kept so the two can be read side by side on one chart. It is the
    only link that ever mints a short session; it is stored on the session
    (``deep_mode``), so every door into that room reads it.
    """
    if not ADMIN_TOKEN:
        raise HTTPException(404, "Not found.")
    supplied = (token or "").strip() or (request.headers.get("x-admin-token") or "").strip()
    allowed = False
    if supplied:
        if not hmac.compare_digest(supplied, ADMIN_TOKEN):
            log.info("Owner test refused for %s: wrong token", client_ip(request))
            raise HTTPException(404, "Not found.")
        allowed = True
    elif is_owner(request):
        allowed = True
    if not allowed:
        raise HTTPException(404, "Not found.")

    chosen_kind = OWNER_TEST_KINDS.get((kind or "").strip().lower(), "paid")
    # The long reading is the house reading, so this link opens it; `&deep=0` is
    # the owner asking for the short room to compare against.
    deep_room = (deep or "").strip().lower() not in FALSY
    session = store.create_session(kind=chosen_kind, ttl=timedelta(days=OWNER_TEST_TTL_DAYS),
                                   is_test=True, deep_mode=deep_room)
    log.info("Owner test session %s minted (%s%s) for %s", session["id"], chosen_kind,
             ", short room" if not deep_room else "", client_ip(request))
    query: dict[str, str] = {"token": session["token"]}
    chosen_id = (reader or "").strip().lower()
    if readers.is_known(chosen_id):
        query["reader"] = chosen_id
    picked_mode = (mode or "").strip().lower()
    if picked_mode in ENTRY_MODES:
        query["mode"] = picked_mode
    carried = prefill_birth(dob, concern, gender, calendar, birth_time, leap, place)
    if not carried.get("dob") and (sample or "").strip().lower() in TRUTHY:
        carried = dict(OWNER_TEST_BIRTH)
    query.update(carried)
    response = RedirectResponse(f"/start?{urlencode(query)}", status_code=303)
    # The cookie is the browser's own pass for the next test, so the token does
    # not have to stay in a bookmark or be typed again. HttpOnly: no page, no
    # script, and no shared screenshot of the room holds it.
    response.set_cookie(OWNER_COOKIE, owner_cookie_value(), max_age=OWNER_COOKIE_DAYS * 86400,
                        path="/", httponly=True, samesite="lax", secure=cookie_secure(request))
    return response


@app.get("/start", response_class=HTMLResponse)
async def start_page(request: Request, background: BackgroundTasks,
                     token: str = "", reader: str = "", mode: str = "",
                     dob: str = "", concern: str = "", gender: str = "",
                     calendar: str = "", birth_time: str = "", leap: str = "", place: str = "",
                     partner_dob: str = "", partner_calendar: str = "", partner_leap: str = "",
                     partner_birth_time: str = "", partner_gender: str = "",
                     partner_name: str = "", partner_place: str = ""):
    session = store.get_by_token(token.strip()) if token else None
    if not session:
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "This link isn't valid",
            "body": "The link may have been copied incompletely. If you bought a reading, enter the "
                    "email address you paid with at /retrieve and we will give you the link again.",
            "cta_href": "/retrieve", "cta_label": "Find my link",
        }, status_code=404)
    if session.get("report_id"):
        return remember_reading(RedirectResponse(f"/report/{session['report_id']}", status_code=303),
                                request, session)
    if store.is_expired(session):
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "This link has expired",
            "body": "Private links stay valid for a limited time. If you bought a reading and never "
                    "used it, enter the email address you paid with at /retrieve.",
            "cta_href": "/retrieve", "cta_label": "Find my link",
        }, status_code=410)
    if session["status"] != "issued":
        # A paid reading whose minutes are not finished: the same link opens the
        # room again for what is left. A phone call may be interrupted — a locked
        # screen, a closed tab, a reload — and none of that costs the buyer the
        # minutes they paid for.
        if can_resume(session):
            left = remaining_seconds(session)
            # Looking at the room is not a session: no time is spent and no
            # stretch of the clock is opened here. The segment starts when the
            # buyer presses Voice or Chat and the room asks for its secret.
            log.info("Session %s re-opened for %s: %ss left of %ss",
                     session["id"], client_ip(request), left, reading_budget(session))
            background.add_task(_note, request, analytics.VIEW, "/start",
                                bool(session.get("is_test")))
            return remember_reading(templates.TemplateResponse(request, "consult.html", {
                "brand": BRAND,
                "token": session["token"],
                "kind": session["kind"],
                "mode": "resume",
                "session_minutes": minutes_label(left),
                "max_seconds": left,
                "entry_mode": "voice",
                **price_context(),
                "extend_seconds": EXTEND_SECONDS,
                "extend_price": EXTEND_PRICE_LABEL,
                "extend_minutes": minutes_label(EXTEND_SECONDS),
                "can_extend": True,
                "pending_extensions": 0,
                "checkout_url": direct_checkout(resolve_checkout()["url"]),
                # The continuation's card form, ready before the buyer asks for
                # it: looking at the page must not cost a request, and one tap
                # on the gold button opens Gumroad itself.
                "extend_checkout_url": extension_checkout(session["id"]),
                "concern_labels": saju.CONCERN_LABEL,
                "turns": session.get("transcript") or [],
                "chart": session.get("chart") or {},
                **talisman_context(session.get("chart") or {}, paid=True),
                "prefill": {},
                "prefill_partner": {},
                "resume_birth": session.get("birth") or {},
                "test_mode": bool(session.get("is_test")),
                "reader": readers.public_card(readers.get_reader(session.get("reader_id") or "")),
                "reader_pinned": True,
                "readers": readers.public_readers(),
            }), request, session)
        # A paid reading that has already been opened: the five minutes may have
        # run out, so instead of a dead end the buyer is offered the paid
        # continuation and the record of where they were. The page is the dark
        # stage with the $4.99 as the one gold door — the same price as a new
        # reading, with the chart and everything said carried over.
        if session["kind"] == "paid":
            return reading_over_page(request, session)
        # A free preview whose first question was already asked: while the minute
        # still has seconds in it the room opens again on the same thread and the
        # same clock, so a reload or a second tab costs the visitor nothing. Once
        # it is spent, the answer they got is theirs and the paid card is the only
        # thing left, never a dead end and never a second free minute.
        if session.get("chart"):
            left_chat = demo_seconds_left(session)
            log.info("Demo session %s re-opened for %s (%ss of free chat left)",
                     session["id"], client_ip(request), left_chat)
            return remember_reading(templates.TemplateResponse(request, "consult.html", {
                "brand": BRAND,
                "token": session["token"],
                "kind": session["kind"],
                "mode": "demo_resume" if left_chat > 0 else "demo_done",
                "session_minutes": minutes_label(DEMO_SECONDS),
                "max_seconds": DEMO_SECONDS,
                "entry_mode": "chat",
                **price_context(),
                "extend_seconds": EXTEND_SECONDS,
                "extend_price": EXTEND_PRICE_LABEL,
                "extend_minutes": minutes_label(EXTEND_SECONDS),
                "can_extend": False,
                "pending_extensions": 0,
                "checkout_url": direct_checkout(resolve_checkout()["url"]),
                "extend_checkout_url": "",
                "concern_labels": saju.CONCERN_LABEL,
                "turns": session.get("transcript") or [],
                "chart": session.get("chart") or {},
                # A free room opened again keeps the same chart in full: the
                # hidden stems, the interactions, the stars and the 대운 are
                # recalculated here so the page draws what the first visit drew.
                "chart_extras": chart_detail(session.get("chart") or {}), "teaser": (teaser2027.teaser_hook(session["chart"]) if (session.get("chart") and not session.get("partner_chart")) else None),
                **talisman_context(session.get("chart") or {}, paid=False),
                "prefill": {},
                "prefill_partner": {},
                "chat_seconds": DEMO_SECONDS,
                "seconds_left": left_chat,
                "test_mode": bool(session.get("is_test")),
                "reader": readers.public_card(readers.get_reader(session.get("reader_id") or "")),
                "reader_pinned": True,
                "readers": readers.public_readers(),
            }), request, session)
        # The free preview is one per link.
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "This reading has already started",
            "body": "Each private link can be used once. If the call ended early, check your "
                    "report or book another reading.",
            "cta_href": "/", "cta_label": "Return home",
        }, status_code=409)

    minutes = DEMO_SECONDS if session["kind"] == "demo" else SESSION_SECONDS
    pinned = readers.is_known(reader.strip().lower())
    chosen_id = reader.strip().lower()
    if not pinned:
        chosen_id = session.get("reader_id") or readers.DEFAULT_READER_ID
    # The consultation room itself was opened (the /consult screen of this app).
    is_test = bool(session.get("is_test"))
    background.add_task(_note, request, analytics.VIEW, "/start", is_test)
    prefill = (prefill_birth(dob, concern, gender, calendar, birth_time, leap, place)
               if (session["kind"] == "demo" or is_test) else {})
    # A free minute whose date came in the link opens by itself (see
    # consult.js prefillRoom). Until the room is drawn, the page shows an
    # opening card instead of an empty date form, so the question the visitor
    # answered on the first screen is never asked a second time.
    autostart = bool(prefill.get("dob")) and session["kind"] == "demo" and not is_test
    return remember_reading(templates.TemplateResponse(request, "consult.html", {
        "brand": BRAND,
        "token": session["token"],
        "kind": session["kind"],
        "mode": "start",
        "autostart": autostart,
        "session_minutes": minutes_label(minutes),
        "max_seconds": minutes,
        # The free preview is a typed room: its start button is "Start chatting"
        # even when a link asks for voice, and no mode choice is shown.
        "entry_mode": "chat" if session["kind"] == "demo" else entry_mode(mode),
        **price_context(),
        "extend_seconds": EXTEND_SECONDS,
        "extend_price": EXTEND_PRICE_LABEL,
        "extend_minutes": minutes_label(EXTEND_SECONDS),
        "can_extend": session["kind"] == "paid",
        "pending_extensions": 0,
        "chat_seconds": DEMO_SECONDS,
        "seconds_left": (demo_seconds_left(session)
                         if session["kind"] == "demo" else 0),
        "checkout_url": direct_checkout(resolve_checkout()["url"]),
        "extend_checkout_url": (extension_checkout(session["id"])
                                if session["kind"] == "paid" else ""),
        "concern_labels": saju.CONCERN_LABEL,
        "turns": [],
        # The room opens with no chart yet; the visitor's own birth details draw
        # it, and the free chart's older layers come back with it.
        "chart_extras": {},
        # A test reading opens with the link's birth details already in the form
        # — a date, solar or lunar, and the hour when one was given — and waits
        # for the owner's own tap.
        "prefill": prefill,
        # A compatibility link carries the second person too, so the room opens
        # with both dates in the form and the visitor types neither again.
        "prefill_partner": (prefill_partner(partner_dob, partner_calendar, partner_leap,
                                            partner_birth_time, partner_gender, partner_name,
                                            partner_place)
                            if (session["kind"] == "demo" or is_test) else {}),
        # The birth-city suggestions, for the one field that moves the clock to the
        # sun's own time: the same list the landing page offers.
        "birth_cities": places.names(),
        "test_mode": is_test,
        "reader": readers.public_card(readers.get_reader(chosen_id)),
        "reader_pinned": pinned,
        "readers": readers.public_readers(),
    }), request, session)


@app.get("/extend", response_class=HTMLResponse)
async def extend_page(request: Request, background: BackgroundTasks,
                      token: str = "", report: str = ""):
    """Come back into a paid reading for another five minutes.

    Three roads lead here: a link from the report page, a buyer whose link was
    already opened, and the Gumroad thank-you page after an extension payment.
    The chart, the reader and the transcript so far are loaded from the session,
    so the reading resumes instead of starting over.
    """
    session = None
    if token.strip():
        session = store.get_by_token(token.strip())
    elif report.strip():
        session = store.get_by_report(report.strip())
    if not session:
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "This link isn't valid",
            "body": "The link may have been copied incompletely. If you bought a reading, enter the "
                    "email address you paid with at /retrieve and we will give you the link again.",
            "cta_href": "/retrieve", "cta_label": "Find my link",
        }, status_code=404)
    if session["kind"] != "paid":
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "A free demo can't be extended",
            "body": (f"The free demo is 60 seconds of typed chat. A paid reading is {minutes_label(SESSION_SECONDS)} "
                     f"minutes for {PRICE_LABEL}, and it can be continued for {EXTEND_PRICE_LABEL} at a "
                     "time for as long as you like."),
            "cta_href": "/#pricing", "cta_label": f"Book a reading · {PRICE_LABEL}",
            "cta2_href": "/", "cta2_label": "Return home",
        }, status_code=403)
    if store.is_expired(session):
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "This link has expired",
            "body": "Private links stay valid for a limited time. If you bought a reading and never "
                    "used it, enter the email address you paid with at /retrieve.",
            "cta_href": "/retrieve", "cta_label": "Find my link",
        }, status_code=410)
    if not session.get("chart"):
        return RedirectResponse(f"/start?token={session['token']}", status_code=303)

    pending, used = store.extension_counts(session["id"])
    chosen = readers.get_reader(session.get("reader_id") or "")
    background.add_task(_note, request, analytics.VIEW, "/extend")
    return templates.TemplateResponse(request, "consult.html", {
        "brand": BRAND,
        "token": session["token"],
        "kind": session["kind"],
        "mode": "extend",
        "prefill": {},
        "session_minutes": minutes_label(EXTEND_SECONDS),
        "max_seconds": EXTEND_SECONDS,
        "entry_mode": "voice",
        **price_context(),
        "extend_seconds": EXTEND_SECONDS,
        "extend_price": EXTEND_PRICE_LABEL,
        "extend_minutes": minutes_label(EXTEND_SECONDS),
        "can_extend": True,
        "pending_extensions": pending,
        "extensions_used": used,
        "extend_checkout_url": extension_checkout(session["id"]),
        "concern_labels": saju.CONCERN_LABEL,
        "turns": session.get("transcript") or [],
        "chart": session.get("chart") or {},
        **talisman_context(session.get("chart") or {}, paid=True),
        "reader": readers.public_card(chosen),
        "reader_pinned": True,
        "readers": readers.public_readers(),
    })


@app.get("/report/{report_id}.md", response_class=PlainTextResponse)
async def report_download(report_id: str):
    session = store.get_by_report(report_id)
    if not session or not session.get("report"):
        raise HTTPException(404, "Report not found.")
    return PlainTextResponse(
        report_markdown(session),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="k-saju-report-{report_id}.md"'},
    )


def _ics_dtstamp(session: dict[str, Any]) -> str:
    """The report's creation stamp as UTC compact time (DTSTAMP) — fixed per report."""
    raw = str(session.get("created_at") or session.get("ended_at") or "")
    try:
        moment = datetime.fromisoformat(raw)
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone(timedelta(hours=9)))
        return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    except ValueError:
        return "20270101T000000Z"


@app.get("/report/{report_id}.ics")
async def report_calendar_download(report_id: str):
    """The twelve 2027 months as an .ics calendar file — paid reports only.

    Same report and chart → the same file: UIDs and timestamps come from the report's own
    id and creation stamp, so a re-download never duplicates or re-dates an event.
    """
    session = store.get_by_report(report_id)
    if not session or not session.get("report") or session.get("kind") != "paid":
        raise HTTPException(404, "Report not found.")
    chart = session.get("chart") or {}
    if not chart:
        raise HTTPException(404, "Report not found.")
    calendar = report_calendar.attach(session["report"], chart)
    body = report_calendar.ics(report_id, calendar, dtstamp=_ics_dtstamp(session),
                               site=talisman_site())
    filename = f"k-saju-2027-{report_id}.ics"
    return Response(content=body.encode("utf-8"),
                    media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"',
                             "Cache-Control": "private, no-store"})


@app.get("/report/{report_id}", response_class=HTMLResponse)
async def report_page(request: Request, report_id: str):
    session = store.get_by_report(report_id)
    if not session or not session.get("report"):
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "Report not found",
            "body": "This report link doesn't exist or has not been generated yet.",
            "cta_href": "/", "cta_label": "Return home",
        }, status_code=404)
    chart = session.get("chart") or {}
    paid = session["kind"] == "paid"
    report = session["report"]
    # P1–P3: the twelve calculated months and the receipt ride on the report object; an
    # older paid report gets them lazily here (same chart → same table, same .ics).
    calendar = report_calendar.attach(report, chart) if (paid and chart) else {}
    receipt = report_calendar.receipt(chart, report_id, calendar) if (paid and chart) else {}
    ui = report_calendar.ui_labels(report_calendar.detect_lang(report))
    followups = ((report.get("followups") or prompts.default_followups(chart, calendar))
                 if calendar else [])
    pending, used = store.extension_counts(session["id"])
    return templates.TemplateResponse(request, "report.html", {
        "brand": BRAND,
        "report": report,
        "chart": chart,
        "paid": paid,
        "report_parts": prompts.REPORT_PARTS,
        "compatibility": (session.get("report") or {}).get("compatibility"),
        "checkout_url": direct_checkout(resolve_checkout()["url"]),
        "lock_headings": [spec["heading"] for spec in prompts.REPORT_SECTIONS
                          if spec["part"] == "saju" and spec.get("heading")],
        **talisman_context(chart, paid=session["kind"] == "paid"),
        "price": PRICE_LABEL,
        "transcript": session.get("transcript") or [],
        "report_id": report_id,
        "reader": readers.public_card(readers.get_reader(session.get("reader_id") or "")),
        "email": session.get("email") or "",
        "email_status": session.get("email_status") or "",
        "created": (session.get("ended_at") or session.get("created_at") or "")[:16].replace("T", " "),
        "summary_lines": saju.chart_summary_lines(chart) if chart else [],
        # P1–P3: the ten-second card, the twelve-month calendar (energy bars + table),
        # the .ics download, the follow-up questions and the calculation receipt.
        "calendar": calendar,
        "receipt": receipt,
        "ui": ui,
        "followups": followups,
        "ics_url": f"/report/{report_id}.ics",
        # The reading can always be taken further, five paid minutes at a time.
        "can_extend": session["kind"] == "paid" and bool(chart) and not store.is_expired(session),
        "extensions_used": used,
        "pending_extensions": pending,
        "extend_minutes": minutes_label(EXTEND_SECONDS),
        "extend_price": EXTEND_PRICE_LABEL,
        "extend_url": f"/extend?report={report_id}",
        # One press from here too, the same shape as the end screen: with a card
        # form to offer the button opens it in a second tab and this page watches
        # for the payment; without one it is the room's door instead.
        "extend_checkout": extension_checkout(session["id"]),
        "extend_room_url": f"/extend?token={session['token']}",
        "token": session["token"],
    })


# ---------------------------------------------------------------------------
# API: the ten AI readers
# ---------------------------------------------------------------------------

@app.get("/api/readers")
async def api_readers():
    """The lineup: id, name, specialty, tone and the Realtime voice each one uses."""
    return JSONResponse({"default": readers.DEFAULT_READER_ID,
                         "count": len(readers.READERS),
                         "readers": readers.public_readers()})


# ---------------------------------------------------------------------------
# API: lunar -> solar
# ---------------------------------------------------------------------------

_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_LEAP_TRUE = {"1", "true", "yes", "on", "y"}


@app.get("/api/lunar-to-solar")
async def api_lunar_to_solar(request: Request, date: str = "", leap: str = "false"):
    """A Korean lunar birthday -> the solar date it falls on.

    The landing page and the room show this under the date the moment Lunar is
    chosen, so a visitor sees the conversion before paying for a reading — the
    chart is always drawn from the solar date, and a wrong calendar draws the
    wrong chart. Pure saju.py maths: no model, no cost.
    """
    if rate_limited(f"lunarsolar:{client_ip(request)}", limit=240, window_sec=3600):
        raise HTTPException(429, "Too many date conversions. Please try again in a little while.")
    match = _ISO_DATE.match((date or "").strip())
    if not match:
        raise HTTPException(400, "Give the lunar date as YYYY-MM-DD.")
    year, month, day = (int(part) for part in match.groups())
    is_leap = (leap or "").strip().lower() in _LEAP_TRUE
    try:
        solar = saju.lunar_to_solar(year, month, day, is_leap)
    except saju.SajuError as exc:
        raise HTTPException(400, str(exc))
    return JSONResponse({
        "lunar": f"{year:04d}-{month:02d}-{day:02d}",
        "leap": is_leap,
        "solar": solar.isoformat(),
        "solar_label": f"{solar.strftime('%B')} {solar.day}, {solar.year}",
    })


# ---------------------------------------------------------------------------
# API: chart preview
# ---------------------------------------------------------------------------

def chart_detail(chart: dict[str, Any]) -> dict[str, Any]:
    """The older layers of a chart, in the shape every screen that draws one takes.

    The hidden stems inside each branch (藏干), the chart's own combinations and
    clashes (合·沖·刑), the symbolic stars (神煞) and the ten-year cycles (大運)
    are table arithmetic on the pillars — the same four blocks the landing page's
    sample chart shows. All of it is served to the free chart, and none of it
    carries a 2027 month or date: the calendar stays sealed in the paid reading.
    """
    if not chart or not chart.get("pillars"):
        return {}
    return {
        "hidden_stems": saju.hidden_stem_table(chart),
        "interactions": saju.natal_interactions(chart),
        "symbolic_stars": saju.symbolic_stars(chart),
        "luck_pillars": saju.luck_pillars(chart),
    }


async def _chart_preview(request: Request, background: BackgroundTasks) -> JSONResponse:
    """Calculate a K-Saju chart from birth details — pure saju.py maths, no OpenAI call.

    The landing page also draws one sample chart on load so a first visitor never
    meets an empty box. That call carries ``sample`` and is not a visitor's chart:
    it neither counts on the funnel nor spends the visitor's rate limit.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")
    sample = bool(payload.get("sample")) or request.query_params.get("sample") == "1"
    if not sample and rate_limited(f"chart:{client_ip(request)}", limit=60, window_sec=3600):
        raise HTTPException(429, "Too many chart requests. Please try again in a little while.")
    try:
        birth = saju.BirthInput.from_dict(payload.get("birth") or payload)
        chart = saju.build_chart(birth)
    except saju.SajuError as exc:
        raise HTTPException(400, str(exc))
    partner_birth_dict, partner_chart = partner_reading(payload)
    if not sample:
        # Filed under the page that drew it (home, calculator or couple page).
        # The page's own short token in the body is exact even when a browser
        # strips the Referer; the Referer path and the home page are fallbacks.
        background.add_task(_note, request, analytics.CHART_PREVIEW,
                            analytics.chart_route(request.headers.get("referer", ""),
                                                  str(payload.get("page") or "")))
    data = {
        "chart": chart,
        "summary": saju.chart_summary_lines(chart),
        "hook": saju.chart_hook(chart),
        "concern_label": saju.CONCERN_LABEL.get(chart["input"]["concern"], ""),
        # Their own charm, half shown: the seal and the year, never the month or
        # the line. Free, and costs nothing to serve — it is drawn in the page.
        "talisman_preview": talisman.preview_talisman(chart, site=talisman_site()),
        # The seals: the 2027 month that presses, the one that supplies what the
        # chart lacks, and the element the charm answers — all calculated from
        # the same months the paid reading explains, with the dates kept back.
        # The marks a reader expects to see on a chart: the ten god over each
        # pillar, and the ten-year cycles with their ages and years. Both are
        # the ordinary jeongmyeong arithmetic above; neither carries a month or
        # a date, so the seal on the 2027 calendar stays where it was.
        "ten_gods": saju.pillar_ten_gods(chart),
        **chart_detail(chart),
        # The free cut (12-29): the chart reply carries only the core line (the
        # Day Master and the strongest / missing element) and — filled just below —
        # the one decisive 2027 month. The three hits, the screenshot line, the two
        # moves and the blurred action plan no longer travel to the free page: the
        # 12-month Go / Watch / Hold, love, the career turn and the charm sit behind the
        # $4.99 door. The sample chart (never the visitor's own) gets the same
        # reveal, and keeps the seals and the four-section plan as its shop window.
        "reading": reading_card.build_free_reveal(chart),
        "lock_hooks": saju.lock_hooks(chart) if sample else [],
        "teaser": (teaser2027.teaser_hook(chart) if (sample and not partner_chart) else None),
    }
    data["reading"]["month"] = (teaser2027.free_month(chart)
                                if not partner_chart else None)
    # The 1:1 closing (2027-01-02): three lines in a reader's own voice from the
    # same calculated chart — the Day Master and its strength (saju.strength),
    # the one decisive 2027 month (saju.decisive_month) and what the $4.99
    # opens. A solo chart only: the pair card carries its own reveal.
    data["reading"]["closing"] = (reading_card.build_closing(chart, data["reading"])
                                   if not partner_chart else None)
    # The old Korean terms (2027-01-02 18:00) are the solo card's marks only — a
    # pair carries its own reveal, so the solo marks do not travel with it.
    if partner_chart:
        data["reading"]["marks"] = None
    compat = compatibility_for(chart, partner_chart)
    if compat:
        # A two-person chart, cut the same way as the solo reveal (12-29 evening,
        # the free cut the solo card got in the afternoon): free shows ONLY the
        # pair's core line (the two Day Masters and how they meet) and ONE
        # decisive 2027 month — the window both charts share, named by its
        # animal and season, never a date. The second window, the spouse-palace
        # knot, the twelve months each and the harmony figure sit behind the
        # $4.99 reading; the pair seal that named both Day branches no longer
        # travels, and neither do the fact lines or the one-line insight.
        data["partner"] = partner_birth_dict
        data["partner_chart"] = partner_chart
        data["pair_reading"] = reading_card.build_pair_reveal(compat)
        data["pair_reading"]["month"] = teaser2027.pair_free_month(compat)
        # The couple's 1:1 closing (2027-01-02): three lines from the same two
        # charts — the two Day Masters and how they meet (stems, saju.strength,
        # Day branches), the one 2027 month both charts share, and what the
        # reading for two opens. Pure engine facts, never a date.
        data["pair_reading"]["closing"] = reading_card.build_pair_closing(
            compat, chart, partner_chart)
        data["lock_hooks"] = []
        # The sealed months still travel for the free page's checks (what, never
        # when: the branch, animal and season only — no dates, no readings).
        data["compatibility"] = {
            "year": compat.get("year"),
            "day_line": compat.get("day_line") or "",
            "months": sealed_pair_months(compat.get("months") or {}),
        }
    # The one-more-thing card names the months and keeps their dates; the public
    # copy of it is passed through the seal once more, so no future phrasing inside
    # saju.py can put a calendar date back onto the free page.
    data["chart"]["plain"]["curiosity"] = saju.seal_curiosity(
        (data["chart"].get("plain") or {}).get("curiosity") or {})
    return JSONResponse(data)


@app.post("/api/chart-preview")
async def api_chart_preview(request: Request, background: BackgroundTasks):
    """The landing page's free chart: visitors get four pillars, day master and element
    balance with no sign-up, no email and no payment. Costs nothing to serve."""
    return await _chart_preview(request, background)


@app.post("/api/chart")
async def api_chart(request: Request, background: BackgroundTasks):
    """Same calculation under its original name, kept for older pages and clients."""
    return await _chart_preview(request, background)


# ---------------------------------------------------------------------------
# API: consultation lifecycle
# ---------------------------------------------------------------------------

async def _resume_reading(session: dict[str, Any], payload: dict[str, Any]) -> JSONResponse:
    """Open the room again for the minutes a paid reading still has.

    The link is already claimed, so nothing is minted: the chart is the one drawn
    at the first visit, the reader is the one who was speaking, and the segment
    starts at the minute the buyer left off. The chart in the request is ignored —
    the stored one is what the reading was about.
    """
    if not realtime.configured():
        raise HTTPException(503, "The voice service is not configured yet (missing API key).")
    left = remaining_seconds(session)
    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    turns = session.get("transcript") or []
    mode = entry_mode(payload.get("entry_mode") if isinstance(payload, dict) else "")
    partner_chart = session.get("partner_chart")
    compat = compatibility_for(chart, partner_chart)
    if mode == "chat":
        # A typed reading reopened: no channel to rebuild, the text model keeps
        # answering over HTTP, and the clock is the minutes that are left.
        store.begin_segment(session["id"])
        log.info("Session %s resumed in chat (%ss left, reader %s)", session["id"], left,
                 chosen["name"])
        return JSONResponse({
            "session_id": session["id"],
            "client_secret": "",
            "model": realtime.CHAT_MODEL,
            "voice": chosen["voice"],
            "max_seconds": left,
            "resumed": True,
            "entry_mode": "chat",
            "chart": chart,
            "partner_chart": partner_chart,
            "compatibility": compat,
            "reader": readers.public_card(chosen),
            "hook": None,
            "opening": prompts.build_resume_opening(chosen, left),
            "chat": True,
            "chat_opening": prompts.build_chat_opening(chart, chosen, partner_chart=partner_chart),
        })
    instructions = prompts.build_continuation_instructions(chart, chosen, turns,
                                                           minutes=max(1, round(left / 60)),
                                                           partner_chart=partner_chart)
    try:
        secret = await realtime.create_client_secret(instructions, left, voice=chosen["voice"],
                                                     modalities=session_modalities(mode),
                                                     create_response=False)
    except realtime.RealtimeError as exc:
        log.error("Realtime resume failed: %s", exc)
        raise HTTPException(503, "The voice service is temporarily unavailable. Your remaining "
                                 "minutes were not used — try again in a minute.")
    except Exception as exc:
        log.error("Unexpected realtime error on resume: %s", exc)
        raise HTTPException(503, "The voice service is temporarily unavailable.")
    store.begin_segment(session["id"])
    log.info("Session %s resumed (%ss left, reader %s, %s)", session["id"], left, chosen["name"], mode)
    return JSONResponse({
        "session_id": session["id"],
        "client_secret": secret["client_secret"],
        "model": secret["model"],
        "voice": secret["voice"],
        "max_seconds": left,
        "resumed": True,
        "entry_mode": mode,
        "chart": chart,
        "partner_chart": partner_chart,
        "compatibility": compat,
        "reader": readers.public_card(chosen),
        "hook": None,
        "opening": prompts.build_resume_opening(chosen, left),
    })


@app.post("/api/consult/start")
async def api_consult_start(request: Request, background: BackgroundTasks):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")

    token = str(payload.get("token") or "").strip()
    session = store.get_by_token(token) if token else None
    if not session:
        raise HTTPException(404, "This link is not valid.")
    if session.get("report_id"):
        raise HTTPException(409, "This reading is already complete.",
                            headers={"X-Report": session["report_id"]})
    if session["status"] == "started":
        # The reading was opened before and its minutes are not spent: hand back
        # a fresh Realtime secret for what is left, without claiming the link
        # again (it is already claimed) and without minting a session.
        if can_resume(session):
            return await _resume_reading(session, payload)
        raise HTTPException(409, "This reading has already started. Each link works once.")
    if session["status"] != "issued":
        raise HTTPException(409, "This link can no longer be used.")
    if store.is_expired(session):
        raise HTTPException(410, "This link has expired.")
    if not realtime.configured():
        raise HTTPException(503, "The voice service is not configured yet (missing API key).")

    try:
        birth = saju.BirthInput.from_dict(payload.get("birth") or payload)
        chart = saju.build_chart(birth)
    except saju.SajuError as exc:
        raise HTTPException(400, str(exc))
    # A compatibility reading: the second chart is drawn from the partner's own
    # birth details, before anything is minted — so a partner date that cannot
    # make a chart gives the visitor the engine's words instead of a used link.
    partner_birth_dict, partner_chart = partner_reading(payload)

    # The name is optional on every screen now. Nothing downstream addresses the
    # seeker by it — the prompts greet the chart, and the report is theirs by
    # session — so a nameless reading is simply recorded without one.
    name = str(payload.get("name") or "")[:60].strip()
    email = str(payload.get("email") or "")[:120].strip()
    max_seconds = DEMO_SECONDS if session["kind"] == "demo" else SESSION_SECONDS

    # Which of the ten AI readers gives this reading, and therefore which Realtime
    # voice the browser will hear. The chosen id travels from the reader cards on
    # the landing page (and a carried free-minute link) into this request.
    reader_id = str(payload.get("reader_id") or session.get("reader_id") or "").strip().lower()
    chosen = readers.get_reader(reader_id)

    # The free minute is a trailer, not a reading: it opens on the two month
    # windows that meet this chart and holds their meaning back for the paid
    # five minutes. The hook is computed once, shown on screen at once, and
    # handed to the reader so the first spoken sentence matches it.
    is_demo = session["kind"] == "demo"
    # The reading's room, read from the session so every door into it answers the
    # same way: the long reading is the house reading, and only the owner's
    # `&deep=0` link mints a session with 0 here.
    deep = bool(session.get("deep_mode"))
    if partner_chart:
        compat = saju.build_compatibility(chart, partner_chart)
        hook: Optional[dict[str, Any]] = (saju.compatibility_hook(compat) if is_demo else None)
    else:
        compat = None
        hook = prompts.demo_hook(chart) if is_demo else None
    instructions = (prompts.build_demo_instructions(chart, chosen, partner_chart=partner_chart,
                                                  deep=deep)
                    if is_demo
                    else prompts.build_master_instructions(chart, chosen,
                                                          partner_chart=partner_chart,
                                                          deep=deep))
    # The door the room was opened through decides what answers: a chat reading
    # is typed, so it needs no Realtime session at all — its answer comes from
    # the text model over HTTP (POST /api/consult/chat), with the same compressed
    # master's prompt a voice reading gets. The free preview is always typed:
    # whatever the link or the page asked for, a demo session never mints a
    # Realtime voice secret, so it costs one text answer and nothing spoken.
    mode = entry_mode(payload.get("entry_mode") if isinstance(payload, dict) else "")
    if is_demo:
        mode = "chat"
    if mode == "chat":
        secret = {"client_secret": "", "model": realtime.CHAT_MODEL, "voice": chosen["voice"]}
    else:
        try:
            secret = await realtime.create_client_secret(instructions, max_seconds,
                                                         voice=chosen["voice"],
                                                         modalities=session_modalities(mode),
                                                         create_response=False)
        except realtime.RealtimeError as exc:
            log.error("Realtime session creation failed: %s", exc)
            raise HTTPException(503, "The voice service is temporarily unavailable. Please try again "
                                     "in a minute — your link was not used.")
        except Exception as exc:
            log.error("Unexpected realtime error: %s", exc)
            raise HTTPException(503, "The voice service is temporarily unavailable.")

    claimed = store.claim_token(token)
    if not claimed:
        raise HTTPException(409, "This reading has already started. Each link works once.")

    store.save_birth(claimed["id"], birth.__dict__, chart, name, email, reader_id=chosen["id"])
    if partner_chart:
        store.save_partner(claimed["id"], partner_birth_dict or {}, partner_chart)
    # A test reading the owner minted for themselves is a real room and a real
    # OpenAI session, but it is not a visitor: its steps go to the test bucket.
    is_test_room = bool(claimed.get("is_test"))
    background.add_task(_note, request,
                        analytics.PAID_START if claimed["kind"] == "paid"
                        else analytics.DEMO_PLAY, "/start", is_test_room)
    # Which door the reading was opened through: the choice made in the intake,
    # sent by the room itself. An unreadable or missing value counts as voice,
    # which is the room's default.
    background.add_task(_note, request,
                        analytics.CHAT_START if mode == "chat" else analytics.VOICE_START,
                        "/start", is_test_room)
    log.info("Session %s started (%s, %ss, %s, reader %s/%s)", claimed["id"], session["kind"],
             max_seconds, chart["four_pillars"], chosen["name"], chosen["voice"])
    # The free minute gets the chemistry it shows, never the whole calculation:
    # the months and the two-chart comparison are what the five minutes open.
    sent_compat = (saju.compatibility_hook(compat) if (compat and is_demo) else compat)
    return JSONResponse({
        "session_id": claimed["id"],
        "client_secret": secret["client_secret"],
        "model": secret["model"],
        "voice": secret["voice"],
        "max_seconds": max_seconds,
        "chart": chart,
        # The visitor's own chart at the density of the landing sample: the hidden
        # stems, the chart's interactions, its symbolic stars and the ten-year
        # cycles. Everything a reader checks first is on the free chart; the 2027
        # months and dates are not in it, so the calendar stays sealed.
        **chart_detail(chart),
        "partner_chart": partner_chart,
        "compatibility": sent_compat,
        # the talisman only a paid reading earns; the free minute gets the promise
        **talisman_context(chart, paid=not is_demo),
        "reader": readers.public_card(chosen),
        "hook": hook, "teaser": (teaser2027.teaser_hook(chart) if (is_demo and not partner_chart) else None),
        # The room's timed cues carry their own facts: a response with its own
        # instructions does not also get the session's chart block. They belong to
        # the spoken minute, so a typed preview gets none of them.
        "cues": (prompts.demo_cues(chart, chosen, partner_chart=partner_chart)
                 if claimed["kind"] == "demo" and mode != "chat" else {}),
        "opening": (prompts.build_demo_opening(chosen, hook, chart)
                    if claimed["kind"] == "demo" and mode != "chat"
                    else ("" if is_demo else prompts.build_greeting_instruction(chosen, chart))),
        # A chat room opens with one written line and no channel behind it.
        "chat": mode == "chat",
        # The free preview's own meter: one minute of typed chat, and how much of
        # it is left. Before the first question the whole minute is theirs; the
        # clock starts on that question (see ``/api/consult/chat``).
        "demo_chat": is_demo and mode == "chat",
        "chat_seconds": DEMO_SECONDS if is_demo else 0,
        "seconds_left": (demo_seconds_left(claimed) if is_demo else max_seconds),
        "chat_opening": (prompts.build_chat_opening(chart, chosen, partner_chart=partner_chart,
                                                    hook=is_demo)
                         if mode == "chat" else ""),
        # The free room's three one-tap questions, drawn from this chart's own
        # 2027 fork (the month that asks the most) and the topic picked on the
        # first screen — the pair's own three when two charts were drawn.
        "ask_chips": (prompts.demo_ask_chips(chart, hook=hook,
                                              concern=str((chart.get("input") or {})
                                                          .get("concern") or ""),
                                              partner_chart=partner_chart)
                      if is_demo and mode == "chat" else []),
    })


def _session_for(payload: dict[str, Any], request: Request) -> Optional[dict[str, Any]]:
    """Find the reading an extension request is about.

    Three handles are accepted, all of them unguessable: the private token (the
    room), the report id (after the reading) and the session id (the room's own
    record). No handle, no session.
    """
    token = str(payload.get("token") or "").strip()
    report = str(payload.get("report_id") or "").strip()
    session_id = str(payload.get("session_id") or "").strip()
    if token:
        return store.get_by_token(token)
    if report:
        return store.get_by_report(report)
    if session_id:
        return store.get(session_id)
    return None


def _extension_ready(session: Optional[dict[str, Any]], request: Request,
                     *, meter: bool = True) -> Optional[JSONResponse]:
    """The checks every extension call shares; None means the reading may go on.

    ``meter=False`` is for the watch endpoint, which a waiting page calls every
    three seconds: it has its own, larger bucket, and must not spend the
    checkout's 180-an-hour allowance on questions that buy nothing.
    """
    if not session:
        raise HTTPException(404, "This reading could not be found.")
    if session["kind"] != "paid":
        raise HTTPException(403, "The free demo is 60 seconds of typed chat and cannot be extended. A paid reading "
                                 f"can be continued for five more minutes at a time.")
    if store.is_expired(session):
        raise HTTPException(410, "This reading link has expired.")
    if not session.get("chart"):
        raise HTTPException(409, "Start the reading first.")
    if meter and rate_limited(f"extend:{client_ip(request)}", limit=180, window_sec=3600):
        raise HTTPException(429, "Too many requests. Please wait a moment.")
    return None


@app.post("/api/consult/extend/checkout")
async def api_consult_extend_checkout(request: Request, background: BackgroundTasks):
    """The Gumroad link for one more five minutes of this reading.

    Nothing is granted here: the five minutes start only when Gumroad confirms the
    payment to the webhook, and the room picks them up by polling.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")
    session = _session_for(payload, request)
    _extension_ready(session, request)
    url = extension_checkout(session["id"])
    if not url:
        raise HTTPException(503, "The extension checkout is not configured yet.")
    log.info("Extension checkout opened for session %s (%s extensions so far)",
             session["id"], session.get("extensions") or 0)
    background.add_task(_note, request, analytics.EXTEND_CHECKOUT_CLICK, "/start")
    return JSONResponse({"url": url, "price": EXTEND_PRICE_LABEL,
                         "seconds": EXTEND_SECONDS,
                         "minutes": minutes_label(EXTEND_SECONDS)})


@app.get("/api/consult/extend/status")
async def api_consult_extend_status(request: Request, token: str = "", report: str = "",
                                    session_id: str = ""):
    """Has a payment landed for this reading yet? Polled by the room while the
    buyer is on Gumroad."""
    session = _session_for({"token": token, "report_id": report, "session_id": session_id}, request)
    _extension_ready(session, request)
    pending, used = store.extension_counts(session["id"])
    return JSONResponse({"pending": pending, "used": used,
                         "extensions": session.get("extensions") or 0,
                         "price": EXTEND_PRICE_LABEL, "seconds": EXTEND_SECONDS})


@app.get("/api/consult/extend/watch")
async def api_consult_extend_watch(request: Request, token: str = "", report: str = "",
                                   session_id: str = ""):
    """The cheapest answer to “has the money landed yet?”.

    The end screen and the report hand the buyer to Gumroad in a second tab and
    stay open behind it, so the tab they left is the one that has to notice the
    payment. It asks this every three seconds — only while it is visible — and
    answers with nothing but the counts, so a waiting page costs one small read.
    """
    if rate_limited(f"extend-watch:{client_ip(request)}",
                    limit=EXTEND_WATCH_LIMIT_PER_HOUR, window_sec=3600):
        raise HTTPException(429, "Too many requests. Please wait a moment.")
    session = _session_for({"token": token, "report_id": report,
                            "session_id": session_id}, request)
    _extension_ready(session, request, meter=False)
    pending, used = store.extension_counts(session["id"])
    return JSONResponse({"pending": pending, "used": used, "ready": pending > 0,
                         "extensions": session.get("extensions") or 0,
                         "poll_seconds": EXTEND_WATCH_SECONDS,
                         "price": EXTEND_PRICE_LABEL, "seconds": EXTEND_SECONDS})


@app.post("/api/consult/extend/claim")
async def api_consult_extend_claim(request: Request):
    """Turn one paid extension into five more minutes of live voice.

    A fresh Realtime client secret is issued with the chart and the transcript so
    far, so the reader carries on the same thread. The paid block is spent only
    after the secret exists — a failure up to that point costs the buyer nothing.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")
    session = _session_for(payload, request)
    _extension_ready(session, request)

    pending, used = store.extension_counts(session["id"])
    if pending <= 0:
        return JSONResponse({"status": "pending", "pending": 0, "used": used})
    if not realtime.configured():
        raise HTTPException(503, "The voice service is not configured yet (missing API key).")

    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    turns = _clean_turns(payload.get("turns")) or (session.get("transcript") or [])
    instructions = prompts.build_continuation_instructions(chart, chosen, turns)
    # Thirteen more minutes can be read quietly too: the room says how it wants
    # to continue, and a chat block is created without audio.
    mode = entry_mode(payload.get("entry_mode") if isinstance(payload, dict) else "")
    if mode == "chat":
        # A typed extension needs no channel: only the block has to be claimed.
        secret = {"client_secret": "", "model": realtime.CHAT_MODEL, "voice": chosen["voice"]}
    else:
        try:
            secret = await realtime.create_client_secret(instructions, EXTEND_SECONDS,
                                                         voice=chosen["voice"],
                                                         modalities=session_modalities(mode),
                                                         create_response=False)
        except realtime.RealtimeError as exc:
            log.error("Extension session creation failed: %s", exc)
            raise HTTPException(503, "The voice service is temporarily unavailable. Your extension was "
                                     "not used — try again in a minute.")
        except Exception as exc:
            log.error("Unexpected realtime error on extension: %s", exc)
            raise HTTPException(503, "The voice service is temporarily unavailable.")

    claimed = store.claim_extension(session["id"])
    if not claimed:
        return JSONResponse({"status": "pending", "pending": 0, "used": used})
    # The new five minutes are a stretch of their own: what was spoken so far
    # becomes the base the room's clock starts from.
    store.begin_segment(session["id"])
    log.info("Session %s extended (sale %s): %ss, %d char transcript",
             session["id"], claimed["sale_id"], EXTEND_SECONDS, len(json.dumps(turns)))
    return JSONResponse({
        "status": "active",
        "session_id": session["id"],
        "client_secret": secret["client_secret"],
        "model": secret["model"],
        "voice": secret["voice"],
        "max_seconds": EXTEND_SECONDS,
        "extension_no": used + 1,
        "entry_mode": mode,
        "chart": chart,
        "reader": readers.public_card(chosen),
        "opening": prompts.build_continuation_opening(chosen),
        "chat": mode == "chat",
        "chat_opening": (prompts.build_chat_opening(chart, chosen) if mode == "chat" else ""),
    })


def _clean_turns(raw: Any) -> list[dict[str, Any]]:
    turns: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return turns
    for item in raw[:400]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").lower()
        role = "seeker" if role in ("seeker", "user", "caller") else "master"
        text = " ".join(str(item.get("text") or "").split())[:4000]
        if text:
            turns.append({"role": role, "text": text, "at": str(item.get("at") or "")[:12]})
    return turns


@app.post("/api/consult/chat")
async def api_consult_chat(request: Request):
    """One typed turn of a reading, answered by the text model.

    A chat room has no Realtime channel and no ephemeral key: the browser sends
    the question here with the talk so far, and ``gpt-4o`` answers from the same
    compressed master's prompt a voice reading gets — with the chart in front of
    it and nothing else competing for its attention. The turns are written back
    to the session, so the report a paid reading earns is built from exactly what
    was said, typed or spoken.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")

    token = str(payload.get("token") or "").strip()
    session_id = str(payload.get("session_id") or "").strip()
    session = store.get_by_token(token) if token else (store.get(session_id) if session_id else None)
    if not session:
        raise HTTPException(404, "This reading could not be found.")
    if store.is_expired(session):
        raise HTTPException(410, "This reading link has expired.")
    if not session.get("chart"):
        raise HTTPException(409, "Start the reading first.")
    if session.get("report_id") and not (session.get("extensions") or 0):
        raise HTTPException(409, "This reading is already complete.")
    if rate_limited(f"chat:{client_ip(request)}", limit=120, window_sec=3600):
        raise HTTPException(429, "Too many messages. Please wait a moment.")

    message = " ".join(str(payload.get("message") or "").split())[:1200]
    if not message:
        raise HTTPException(400, "Ask the reader something first.")
    is_demo = session.get("kind") == "demo"
    # The reading's room. Stored on the session, never taken from the request: the
    # browser cannot change how it is read, and every session is the long reading
    # unless the owner's own `&deep=0` comparison link minted it short.
    deep = bool(session.get("deep_mode"))
    # The free preview is one minute of chat, counted from its first question and
    # from nothing else: inside that minute the visitor may ask as many times as
    # they can type, and the clock — not a question count — is what closes the
    # room. The stamp is written on the session, so a reload or a resent request
    # neither restarts the minute nor buys a second one.
    if is_demo:
        if demo_chat_started(session) is None:
            store.start_demo_chat(session["id"])
            session = store.get(session["id"]) or session
        if demo_chat_over(session):
            return JSONResponse(status_code=403, content={
                "detail": "Your free 60 seconds of chat are over. The full reading is right below.",
                "locked": True, "seconds_left": 0, "chat_seconds": DEMO_SECONDS,
                "checkout_url": direct_checkout(resolve_checkout()["url"]),
            })
    left = chat_remaining_seconds(session)
    if not is_demo and left <= 0:
        raise HTTPException(410, "The minutes for this reading are used up.")
    if not realtime.configured():
        raise HTTPException(503, "The reading service is not configured yet (missing API key).")

    turns = _clean_turns(payload.get("turns"))
    if not turns or turns[-1]["text"] != message:
        turns.append({"role": "seeker", "text": message, "at": ""})
    # A question asked after an earlier one in the same free room is a follow-up:
    # the chart and the first answer are already on screen, so the free minute's
    # note for follow-ups closes the shape instead of opening the door again.
    asked_before = sum(1 for turn in turns[:-1]
                       if turn.get("role") == "seeker" and (turn.get("text") or "").strip())
    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    partner_chart = session.get("partner_chart")
    # A follow-up that names no subject ("그럼 떨어질까?") is read with the question
    # before it, so the direction the engine fixed for this subject holds across both.
    asked = _question_with_context(message, turns)
    instructions = (prompts.build_demo_chat_instructions(chart, chosen, partner_chart=partner_chart,
                                                        question=asked, deep=deep,
                                                        follow_up=asked_before > 0)
                    if is_demo
                    else prompts.build_master_instructions(chart, chosen,
                                                          partner_chart=partner_chart,
                                                          question=asked, deep=deep))
    # The same chart asked this same question already has one answer; it is kept
    # and handed back instead of being written a second time (see ``chatcache``).
    # The long room is its own key: an ordinary answer kept for this question is
    # not the long one, and a test must never teach the cache a longer answer
    # that a paying visitor would then be handed.
    cache_key = _same_question_key(session, question=message, turns=turns,
                                   partner_chart=partner_chart,
                                   extra="deep" if deep else "")
    answer = _answer_from_cache(cache_key, session)
    # The wait while the reader writes is given back to the free minute (demo
    # only): those seconds go on the model, not on the visitor's sixty.
    writing_from = time.monotonic()
    if answer is None:
        try:
            # The paid room names no ceiling (realtime.CHAT_MAX_TOKENS, the long
            # one). The free 60-second room answers in 70 to 100 words at its own
            # short ceiling, so a runaway answer cannot eat the minute.
            if is_demo:
                answer = await realtime.chat_reply(instructions, chat_messages(turns),
                                                   max_tokens=realtime.DEMO_CHAT_MAX_TOKENS)
            else:
                answer = await realtime.chat_reply(instructions, chat_messages(turns))
        except realtime.RealtimeError as exc:
            log.error("Chat turn failed for session %s: %s", session["id"], exc)
            if is_demo:
                # Nothing is spent on a failed answer: the minute keeps running,
                # but the question that failed is not held against them.
                raise HTTPException(503, "The reader could not answer just now — your free minute "
                                         "is still running. Try again in a moment.")
            raise HTTPException(503, "The reader could not answer just now. Your minutes are kept — "
                                     "try again in a moment.")
        chatcache.put(cache_key, answer["text"], answer.get("model") or "")
    if is_demo:
        wrote_for = min(DEMO_PAUSE_CAP, max(0.0, time.monotonic() - writing_from))
        if wrote_for > 0:
            store.add_demo_bonus(session["id"], wrote_for)
    turns.append({"role": "master", "text": answer["text"], "at": ""})
    store.save_turns(session["id"], turns)
    saved = store.get(session["id"]) or session
    # The answer that was already being written when the minute ran out is shown
    # in full; the room locks under it, so the closing card is never opened over
    # an answer the visitor has not read yet.
    left_now = chat_remaining_seconds(saved) if is_demo else left
    log.info("Chat turn %s (%s, %s chars, %ss left of the free chat)",
             session["id"], answer["model"], len(answer["text"]), left_now)
    return JSONResponse({"reply": answer["text"], "model": answer["model"],
                         "remaining_sec": left_now, "turns": len(turns),
                         "cached": bool(answer.get("cached")),
                         "locked": is_demo and left_now <= 0,
                         "seconds_left": left_now if is_demo else 0,
                         "chat_seconds": DEMO_SECONDS if is_demo else 0,
                         "checkout_url": (direct_checkout(resolve_checkout()["url"])
                                          if is_demo else "")})


def _voice_turn_room(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """The reading a spoken turn is allowed to answer in, or the refusal."""
    session = _session_for(payload, request)
    if not session:
        raise HTTPException(404, "This reading could not be found.")
    if session.get("kind") == "demo":
        # The free preview has no microphone and no voice: nothing is spoken into
        # it, so nothing is read out of it. This keeps the room a text room.
        raise HTTPException(403, "The free preview is typed — there is no voice in this room.")
    if store.is_expired(session):
        raise HTTPException(410, "This reading link has expired.")
    if not session.get("chart"):
        raise HTTPException(409, "Start the reading first.")
    if session.get("report_id") and not (session.get("extensions") or 0):
        raise HTTPException(409, "This reading is already complete.")
    if rate_limited(f"voice-turn:{client_ip(request)}", limit=VOICE_TURN_LIMIT_PER_HOUR,
                    window_sec=3600):
        raise HTTPException(429, "Too many turns. Please wait a moment.")
    if not realtime.configured():
        raise HTTPException(503, "The reading service is not configured yet (missing API key).")
    if chat_remaining_seconds(session) <= 0:
        raise HTTPException(410, "The minutes for this reading are used up.")
    return session


async def _voice_turn_brief(payload: dict[str, Any], session: dict[str, Any]) -> dict[str, Any]:
    """What this turn is: the question, the talk so far, and the master's prompt.

    Shared by the whole-turn endpoint and the streamed one, so a turn is heard,
    counted and written down the same way whichever door the room came through.
    """
    mode = str(payload.get("mode") or "answer").strip().lower()
    if mode not in ("answer", "opening", "cue"):
        mode = "answer"
    directive = " ".join(str(payload.get("directive") or "").split())[:6000]
    message = " ".join(str(payload.get("message") or "").split())[:1200]

    # A browser that could not transcribe its own turn sends the recording: the
    # same turn, caught here instead, so the room never loses the question.
    utterance = ""
    if not message:
        raw = _decode_audio(payload)
        if raw:
            try:
                heard = await realtime.transcribe_audio(raw, *_audio_hint(payload))
            except realtime.RealtimeError as exc:
                log.warning("Turn transcription failed for session %s: %s", session["id"], exc)
                raise HTTPException(503, "I could not hear that turn — say it once more, please.")
            message = heard["text"][:1200]
            utterance = message
    if mode == "answer" and not message:
        raise HTTPException(400, "Ask the reader something first.")

    turns = _clean_turns(payload.get("turns")) or (session.get("transcript") or [])
    if message and (not turns or turns[-1].get("text") != message or turns[-1].get("role") != "seeker"):
        turns.append({"role": "seeker", "text": message, "at": ""})

    # The same carry as the typed room: a short spoken follow-up is read with the
    # question before it, never as a fresh general reading.
    instructions = _voice_brain_instructions(session, turns,
                                             question=_question_with_context(message, turns))
    if directive:
        instructions += "\n\n# This turn\n" + directive
    # The free minute's length is the last thing read, after the turn's own
    # directive: sixty seconds cannot hold the paid reading's three sentences.
    if session.get("kind") == "demo":
        instructions += prompts.DEMO_TURN_NOTE
    if mode == "answer":
        messages = chat_messages(turns)
    elif turns:
        messages = chat_messages(turns)
    else:
        messages = [{"role": "user", "content": "(The seeker has just joined and is listening. Speak now.)"}]
    # The room this turn is written in. The long reading is the house reading, so
    # this is 1 for every session except the owner's `&deep=0` comparison room,
    # and it only decides which prompt is built — the ceiling is the long one for
    # every room (realtime.CHAT_MAX_TOKENS).
    deep = bool(session.get("deep_mode"))
    return {"mode": mode, "message": message, "utterance": utterance, "turns": turns,
            "instructions": instructions, "messages": messages, "deep": deep}


@app.post("/api/consult/voice-turn")
async def api_consult_voice_turn(request: Request):
    """One spoken turn of a reading, answered by the master's text model.

    The room's ears are the Realtime session: it hears the seeker, finds the end
    of the turn and transcribes it, and the browser sends that transcript here.
    The answer is written by ``gpt-4.1`` from the same master's prompt the typed
    room uses — the whole chart, the ten gods, the 격국/용신, the 대운 and the 2027
    months — and is spoken afterwards by ``/api/consult/speak``, word for word, so
    the bubble on screen, the voice in the ear and the written report are one text.

    ``mode`` says what the turn is:

    * ``answer`` — the seeker asked something (``message``, or ``audio`` which is
      transcribed here first)
    * ``opening`` — the first line of the reading (``directive`` is the opening
      instruction the room already holds, with this chart's facts in it)
    * ``cue`` — a timed line of the free minute (``directive`` is the cue, computed
      with this chart's two months)

    The turns are written back to the session, so the report a paid reading earns
    is built from exactly what was said, spoken or typed.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")

    session = _voice_turn_room(payload, request)
    left = chat_remaining_seconds(session)
    brief = await _voice_turn_brief(payload, session)
    mode = brief["mode"]
    turns = brief["turns"]
    utterance = brief["utterance"]

    try:
        # The same voice room asked this question before: the answer is kept, and
        # a seeker who repeats themselves hears the reading they already heard.
        cache_key = _same_question_key(session, question=brief["message"], turns=turns,
                                       extra=str(payload.get("directive") or "")
                                       + (" deep" if brief.get("deep") else ""))
        answer = _answer_from_cache(cache_key, session)
        if answer is None:
            answer = await realtime.chat_reply(brief["instructions"], brief["messages"])
            chatcache.put(cache_key, answer["text"], answer.get("model") or "")
    except realtime.RealtimeError as exc:
        log.error("Voice turn failed for session %s: %s", session["id"], exc)
        raise HTTPException(503, "The reader could not answer just now. Your minutes are kept — "
                                 "try again in a moment.")
    turns.append({"role": "master", "text": answer["text"], "at": ""})
    store.save_turns(session["id"], turns)
    log.info("Voice turn %s (%s, %s, %s chars, %ss left)", session["id"], mode, answer["model"],
             len(answer["text"]), left)
    return JSONResponse({
        "reply": answer["text"],
        "model": answer["model"],
        "mode": mode,
        "index": len(turns) - 1,
        "remaining_sec": left,
        "turns": len(turns),
        "utterance": utterance,
        "cached": bool(answer.get("cached")),
        "speak_voice": readers.get_reader(session.get("reader_id") or "")["voice"],
    })


def _sse(event: str, data: dict[str, Any]) -> str:
    """One server-sent event."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/api/consult/voice-turn-stream")
async def api_consult_voice_turn_stream(request: Request):
    """One spoken turn, written and spoken sentence by sentence.

    The room used to wait for the whole answer before the first word: gpt-4.1
    wrote three to five sentences, the whole text went to the speech model, and
    only then did the first syllable play. Here the answer is streamed as the
    model writes it, and every finished sentence is sent to the browser the
    moment it exists — so the first sentence is being heard while the rest is
    still being typed, and the browser fetches the next sentences' audio while
    the one before is playing.

    The turn is written to the session as it grows (``index`` is fixed up front
    with a placeholder), so ``/api/consult/speak?part=n`` reads exactly the words
    the room is hearing and the report is still built from what was said. The
    whole-turn endpoint stays as it was for a browser that does not stream.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")

    session = _voice_turn_room(payload, request)
    left = chat_remaining_seconds(session)
    brief = await _voice_turn_brief(payload, session)
    mode = brief["mode"]
    turns = brief["turns"]
    utterance = brief["utterance"]
    voice = readers.get_reader(session.get("reader_id") or "")["voice"]
    # This turn's kept answer, if the same question was already asked in this
    # reading or any other with this chart (see ``chatcache``).
    cache_key = _same_question_key(session, question=brief["message"], turns=turns,
                                   extra=str(payload.get("directive") or "")
                                   + (" deep" if brief.get("deep") else ""))

    # The turn exists before its words do, so every sentence can be asked for by
    # its turn's index while it is still being written.
    turns.append({"role": "master", "text": "", "at": ""})
    index = len(turns) - 1
    store.save_turns(session["id"], turns)

    async def events():
        started = time.time()
        text = ""
        sent = 0
        meta: dict[str, Any] = {}
        failure = ""
        yield _sse("start", {"index": index, "mode": mode, "voice": voice})
        kept = _answer_from_cache(cache_key, session)
        if kept:
            # The room hears the very sentences it heard the first time, in the
            # same parts: the answer is cut by the same rule the live one is.
            text = kept["text"]
            parts = realtime.split_sentences(text, final=True)
            turns[index]["text"] = text
            store.save_turns(session["id"], turns)
            for part in parts:
                yield _sse("sentence", {"index": index, "part": sent, "text": part})
                sent += 1
            yield _sse("done", {
                "reply": text,
                "model": kept["model"],
                "mode": mode,
                "index": index,
                "parts": len(parts),
                "remaining_sec": left,
                "turns": len(turns),
                "utterance": utterance,
                "speak_voice": voice,
                "partial": False,
                "cached": True,
                "elapsed_sec": round(time.time() - started, 2),
            })
            return
        try:
            async for delta in realtime.chat_reply_stream(brief["instructions"],
                                                          brief["messages"], meta=meta):
                text += delta
                parts = realtime.split_sentences(text, final=False)
                while sent < len(parts):
                    turns[index]["text"] = text
                    store.save_turns(session["id"], turns)
                    yield _sse("sentence", {"index": index, "part": sent, "text": parts[sent]})
                    sent += 1
        except realtime.RealtimeError as exc:
            failure = str(exc)
            log.error("Streamed voice turn failed for session %s: %s", session["id"], exc)

        if not text.strip():
            # Nothing was said: the turn never happened, and the minutes stay.
            turns.pop()
            store.save_turns(session["id"], turns)
            yield _sse("error", {"detail": "The reader could not answer just now. Your minutes "
                                          "are kept — try again in a moment."})
            return

        parts = realtime.split_sentences(text, final=True)
        turns[index]["text"] = text
        store.save_turns(session["id"], turns)
        while sent < len(parts):
            yield _sse("sentence", {"index": index, "part": sent, "text": parts[sent]})
            sent += 1
        log.info("Streamed voice turn %s (%s, %s, %s chars in %s parts, %ss left)",
                 session["id"], mode, meta.get("model") or "", len(text), len(parts), left)
        if not failure:
            # A whole answer is the one worth keeping; a partial one is not.
            chatcache.put(cache_key, text, meta.get("model") or "")
        yield _sse("done", {
            "reply": text,
            "model": meta.get("model") or realtime.VOICE_BRAIN_MODEL,
            "mode": mode,
            "index": index,
            "parts": len(parts),
            "remaining_sec": left,
            "turns": len(turns),
            "utterance": utterance,
            "speak_voice": voice,
            "partial": bool(failure),
            "cached": False,
            "elapsed_sec": round(time.time() - started, 2),
        })

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no",
                 "X-Voice": voice, "X-Turn": str(index)},
    )


def _decode_audio(payload: dict[str, Any]) -> Optional[bytes]:
    """The turn's recording from a base64 field, or None when there is none."""
    raw = payload.get("audio")
    if not isinstance(raw, str) or not raw.strip():
        return None
    if raw.startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        audio = base64.b64decode(raw, validate=False)
    except Exception:  # noqa: BLE001 - a broken recording is an empty turn
        return None
    if len(audio) > MAX_TURN_AUDIO_BYTES:
        raise HTTPException(413, "That recording is too long for one turn.")
    return audio or None


def _audio_hint(payload: dict[str, Any]) -> tuple[str, str]:
    """A filename and content type for the recording, from what the browser said."""
    kind = str(payload.get("audio_format") or "webm").strip().lower()
    table = {"webm": ("turn.webm", "audio/webm"), "ogg": ("turn.ogg", "audio/ogg"),
             "mp4": ("turn.mp4", "audio/mp4"), "m4a": ("turn.m4a", "audio/mp4"),
             "wav": ("turn.wav", "audio/wav"), "mp3": ("turn.mp3", "audio/mpeg")}
    return table.get(kind, table["webm"])


def _voice_brain_instructions(session: dict[str, Any], turns: list[dict[str, Any]],
                              question: str = "") -> str:
    """The master's prompt for this turn: which room, which chart, how much so far."""
    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    partner_chart = session.get("partner_chart")
    # The session's room — the long reading — so a spoken turn answers with the
    # same reading a typed one does.
    deep = bool(session.get("deep_mode"))
    if session.get("kind") == "demo":
        return prompts.build_demo_instructions(chart, chosen, partner_chart=partner_chart,
                                              deep=deep)
    if (session.get("extensions") or 0) > 0:
        minutes = max(1, round(reading_budget(session) / 60))
        base = prompts.build_continuation_instructions(chart, chosen, turns, minutes=minutes,
                                                       partner_chart=partner_chart, deep=deep)
        return base + "\n\n" + prompts.VOICE_SPEAKING_NOTE
    base = prompts.build_master_instructions(chart, chosen, partner_chart=partner_chart,
                                             question=question, deep=deep)
    # The spoken room gets one extra note: the words are read aloud, so write
    # speech rather than an essay (short spoken sentences, no lists, a half-beat).
    return base + "\n\n" + prompts.VOICE_SPEAKING_NOTE


@app.post("/api/consult/speak")
async def api_consult_speak(request: Request):
    """The master's turn, read aloud — exactly the text on screen.

    Nothing is taken from the request but which words to say: the words come from
    the session's own transcript, so the speech endpoint cannot be used as a free
    text-to-speech proxy, and the audio can never drift from the written record.

    ``part`` asks for one sentence of the turn by its number, which is how the
    room starts talking before the rest of the answer exists: the server does the
    cutting (``realtime.split_sentences``), so a sentence is the same sentence
    whether it is asked for first or last. Without ``part`` the whole turn is read
    as before.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")
    session = _session_for(payload, request)
    if not session:
        raise HTTPException(404, "This reading could not be found.")
    if session.get("kind") == "demo":
        # Nothing in the free preview is spoken: the room is typed, and its one
        # answer comes from the text model. Speech is refused so the preview
        # cannot spend voice credit even if a page asks for it.
        raise HTTPException(403, "The free preview is typed — there is no voice in this room.")
    if store.is_expired(session):
        raise HTTPException(410, "This reading link has expired.")
    if rate_limited(f"speak:{client_ip(request)}", limit=SPEAK_LIMIT_PER_HOUR, window_sec=3600):
        raise HTTPException(429, "Too many requests. Please wait a moment.")
    if not realtime.configured():
        raise HTTPException(503, "The reading service is not configured yet (missing API key).")

    turns = session.get("transcript") or []
    try:
        index = int(payload.get("index")) if payload.get("index") is not None else len(turns) - 1
    except (TypeError, ValueError):
        raise HTTPException(400, "Unknown turn.")
    if index < 0 or index >= len(turns):
        raise HTTPException(404, "That turn is not in this reading.")
    turn = turns[index]
    if turn.get("role") != "master":
        raise HTTPException(400, "Only the reader's own words are spoken.")
    text = str(turn.get("text") or "").strip()
    if not text:
        raise HTTPException(404, "That turn has nothing to say.")

    chosen = readers.get_reader(session.get("reader_id") or "")
    parts = realtime.split_sentences(text, final=True)
    headers = {"Cache-Control": "no-store", "X-Voice": chosen["voice"],
               "X-Turn": str(index), "X-Turn-Parts": str(len(parts))}
    if payload.get("part") is not None:
        try:
            part = int(payload.get("part"))
        except (TypeError, ValueError):
            raise HTTPException(400, "Unknown part of that turn.")
        if part < 0 or part >= len(parts):
            raise HTTPException(404, "That sentence is not in this turn.")
        text = parts[part]
        headers["X-Turn-Part"] = str(part)
    try:
        speech = await realtime.speak(text, chosen["voice"])
    except realtime.RealtimeError as exc:
        log.error("Speech failed for session %s: %s", session["id"], exc)
        raise HTTPException(503, "The reader's voice is unavailable just now.")
    headers["X-TTS-Model"] = speech["model"]
    log.info("Spoken turn %s[%s]%s (%s, %s, %s bytes)", session["id"], index,
             "" if payload.get("part") is None else f" part {payload.get('part')}",
             speech["model"], speech["voice"], speech["bytes"])
    return Response(
        content=speech["audio"],
        media_type={"mp3": "audio/mpeg", "opus": "audio/ogg", "aac": "audio/aac",
                    "flac": "audio/flac", "wav": "audio/wav",
                    "pcm": "audio/L16"}.get(speech["format"], "audio/mpeg"),
        headers=headers,
    )


@app.post("/api/consult/beat")
async def api_consult_beat(request: Request):
    """The room's heartbeat: how many seconds of the open stretch have been spoken.

    Sent every few seconds while a reading is live, so a closed tab, a locked
    screen or a lost connection does not silently eat the minutes the buyer paid
    for. The number is the room's own clock for this stretch; the total is held
    under the reading's budget, so a stray value can never add time.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")
    session = store.get(str(payload.get("session_id") or ""))
    if not session or session.get("kind") != "paid":
        raise HTTPException(404, "Unknown session.")
    try:
        used = int(payload.get("segment_sec") or 0)
    except (TypeError, ValueError):
        used = 0
    budget = reading_budget(session)
    spent = store.record_spent(session["id"], used, cap=budget)
    return JSONResponse({"spent": spent, "remaining": max(0, budget - spent)})


@app.post("/api/consult/finish")
async def api_consult_finish(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")
    session_id = str(payload.get("session_id") or "")
    session = store.get(session_id)
    if not session:
        raise HTTPException(404, "Unknown session.")
    existing_report = session.get("report_id")
    # A reading that was continued for one or more paid blocks is written up
    # again with everything that was said, under the same report link, so the
    # buyer's report and any link they shared keep working.
    if existing_report and not (session.get("extensions") or 0):
        # Finishing twice returns the same report and, if the first mail never
        # left, the same chance to send it (the stamp keeps it to one).
        await deliver_report_email(session_id, base=base_url(request))
        return JSONResponse({"report_id": existing_report,
                             "url": f"/report/{existing_report}"})

    turns = _clean_turns(payload.get("turns"))
    try:
        duration = int(payload.get("duration_sec") or 0)
    except (TypeError, ValueError):
        duration = 0
    duration = max(0, min(duration, 3600))
    # What this tab spoke. On a resumed reading the tab counts only its own
    # stretch, and the store adds it to the minutes spoken earlier.
    segment = duration
    if existing_report:
        duration = min((session.get("duration_sec") or 0) + duration, 7200)

    store.finish_session(session_id, turns, duration, segment_sec=segment)
    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    transcript = prompts.transcript_text(turns, chosen)

    report = await compose_report(chart, transcript, chosen,
                                 paid=session.get("kind") == "paid",
                                 partner_chart=session.get("partner_chart"))
    if not report:
        raise HTTPException(500, "The report could not be generated for this session.")

    report = _attach_reading(report, turns, chosen)
    report_id = store.save_report(session_id, report, report_id=existing_report)
    log.info("Report %s ready for session %s (%s turns, %ss, %s, reader %s)",
             report_id, session_id, len(turns), duration, report.get("generated_by"),
             chosen["name"])
    # The buyer paid for this report: it goes to the address the reading was
    # bought with, whether or not they stay on the page to press "email me".
    email_status = await deliver_report_email(session_id, base=base_url(request))
    return JSONResponse({"report_id": report_id, "url": f"/report/{report_id}",
                         "email": email_status})


# ---------------------------------------------------------------------------
# Readings that were left before the end
# ---------------------------------------------------------------------------

def public_base() -> str:
    """The service's own address, for links built without a request in hand."""
    return (PUBLIC_BASE_URL or os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
            or "https://k-saju-voice.onrender.com")


def talisman_site() -> str:
    """The address printed small at the foot of the talisman: host only."""
    host = urlsplit(public_base()).netloc or public_base()
    return host.replace("www.", "", 1)


def talisman_context(chart: Optional[dict[str, Any]], *, paid: bool) -> dict[str, Any]:
    """The 2027 talisman a paid reading keeps — and the locked half a free one sees.

    The free minute shows what is waiting instead of handing it over: the talisman
    is what the five paid minutes earn. The chart alone is not enough, so the gate
    is here rather than in the page.

    A free chart (the landing page's own calculator, the end of the free minute)
    still gets its half: ``preview_talisman`` carries the Day Master, the seal and
    the year, and none of the month or the line that the five minutes sell.
    """
    made = talisman.build_talisman(chart, site=talisman_site()) if (paid and chart) else None
    preview = None if paid else talisman.preview_talisman(chart, site=talisman_site())
    return {"talisman": made, "talisman_preview": preview, "paid": bool(paid and chart)}


async def compose_report(chart: dict[str, Any], transcript: str, chosen: dict[str, Any], *,
                         paid: bool = True,
                         partner_chart: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    """The written half of the set, whole: both parts, every promised section.

    The model writes it; the chart fills anything it left out (a short call, a
    silent transcript, a skipped heading), so Part 2 is complete even when the five
    minutes were not. A free minute's report is Part 1 only: the full saju summary
    and the charm are what the paid set unlocks, and they are never sent to it.

    A two-person reading carries the pair as well: the model is given both charts,
    and the calculated compatibility section is attached to the report whether or
    not the model wrote one — the engine's own reading of the two charts is always
    in the set.
    """
    if not chart:
        return None
    parts = ("reading", "saju") if paid else ("reading",)
    # The partner argument is only passed when there is a partner, so every caller
    # (and every test double) of the one-person report keeps its old signature.
    if partner_chart:
        written = await realtime.generate_report(chart, transcript, chosen,
                                                 partner_chart=partner_chart)
    else:
        written = await realtime.generate_report(chart, transcript, chosen)
    if written:
        report = prompts.complete_report(written, chart, transcript, chosen, parts=parts)
    else:
        report = prompts.complete_report({}, chart, transcript, chosen, parts=parts,
                                         generated_by="fallback")
    if report and partner_chart:
        # The paid set carries the whole pair; the free minute's report carries the
        # chemistry it just showed and names what the five minutes open.
        report["compatibility"] = compatibility_report(chart, partner_chart, full=paid)
    return report


def compatibility_report(chart: dict[str, Any], partner_chart: dict[str, Any], *,
                         full: bool = True) -> dict[str, Any]:
    """The compatibility half of a written report: calculated facts, always present.

    The template, the .md download and the mail each render this one object, so a
    two-person report says the same thing in all three places and never depends on
    the writing model having remembered to include it. ``full=False`` is the free
    minute's report: the chemistry and the one insight it already showed, with the
    months and the two-chart comparison left to the paid set.
    """
    compat = saju.build_compatibility(chart, partner_chart)
    return {
        "hook": saju.compatibility_hook(compat),
        "sections": saju.compatibility_sections(compat) if full else [],
        "months": compat["months"],
        "harmony": compat["harmony"],
        "people": compat["people"],
        "day_master": compat["day_master"],
        "day_branch": compat["day_branch"],
        "partner_chart": partner_chart,
        "paid": full,
    }


def _attach_reading(report: dict[str, Any], turns: list[dict[str, Any]],
                    chosen: dict[str, Any], *, cut_short: bool = False) -> dict[str, Any]:
    """Everything the report page and the report mail need from the session."""
    report["transcript"] = turns
    report["reader"] = {"id": chosen["id"], "name": chosen["name"], "hangul": chosen["hangul"],
                        "title": chosen["title"],
                        "avatar_url": f"/static/readers/{chosen['id']}.png"}
    if cut_short:
        # Said plainly on the page: this reading stopped before its minutes did,
        # so the report rests on the chart and the part that was heard.
        report["cut_short"] = True
    return report


async def deliver_report_email(session_id: str, *, base: str = "") -> str:
    """Mail a finished report to the address the reading was bought with.

    Safe to call from the finish request and from the sweeper at once: the stamp
    is claimed first, so exactly one caller sends and every later call is a
    no-op. A failed send releases the stamp (counted, capped) for a later sweep.
    Returns the mailer's status, in the same words `/api/report/{id}/email` uses.
    """
    if notify.mode() == "off":
        return "not configured"
    session = store.get(session_id)
    if not session or not session.get("report_id") or not session.get("report"):
        return "no report"
    # Only a report someone paid for is mailed on its own. The free minute is a
    # trailer: its report is still theirs to send from the page if they ask.
    if session.get("kind") != "paid":
        return "not paid"
    to = (session.get("email") or "").strip()
    if "@" not in to or len(to) > 120:
        return "no recipient"
    if not store.claim_report_email(session_id):
        return "already sent"
    url = f"{(base or public_base()).rstrip('/')}/report/{session['report_id']}"
    note = ("Your reading ended before its minutes did, so this report is written from"
            " your chart and the part of the conversation that was recorded."
            if (session.get("report") or {}).get("cut_short") else "")
    chart = session.get("chart") or {}
    report = session["report"]
    calendar = report_calendar.attach(report, chart) if chart else {}
    receipt = report_calendar.receipt(chart, session["report_id"], calendar) if calendar else {}
    subject, text, html = notify.report_email(chart, report, url,
                                              BRAND, note=note,
                                              talisman=talisman.build_talisman(
                                                  chart, site=talisman_site()),
                                              compatibility=report.get("compatibility"),
                                              calendar=calendar, receipt=receipt,
                                              report_id=session["report_id"])
    try:
        status = await notify.send(to, subject, text, html)
    except Exception as exc:  # the mailer must never break a finish or a sweep
        status = f"failed: {exc}"
    if status.startswith("sent"):
        store.mark_report_emailed(session_id, status)
        log.info("Report %s emailed to %s (%s)", session["report_id"], _mask_email(to), status)
        return status
    attempts = store.release_report_email(session_id, status)
    log.warning("Report %s could not be emailed to %s (%s, attempt %s)",
                session["report_id"], _mask_email(to), status, attempts)
    return status


async def write_up_abandoned_reading(session: dict[str, Any]) -> Optional[str]:
    """Write the report for a reading whose buyer did not come back.

    The chart was drawn when the reading began, and every turn the room reported
    through its beat is kept; with no words at all the report is made from the
    chart itself (the report prompt says the transcript was cut short). The
    model writes it, and the chart-grounded fallback covers a model outage, just
    as a normal finish does.
    """
    chart = session.get("chart") or {}
    if not chart:
        return None
    turns = session.get("transcript") or []
    chosen = readers.get_reader(session.get("reader_id") or "")
    transcript = prompts.transcript_text(turns, chosen)
    report = await compose_report(chart, transcript, chosen, paid=True,
                                  partner_chart=session.get("partner_chart"))
    if not report:
        return None
    _attach_reading(report, turns, chosen, cut_short=True)
    report_id = store.save_report(session["id"], report,
                                  ended_at=session.get("last_seen_at") or store.iso(store.now()))
    log.info("Report %s written for session %s left after %ss (%s turns, %s, reader %s)",
             report_id, session["id"], session.get("spent_sec") or 0, len(turns),
             report.get("generated_by"), chosen["name"])
    return report_id


# What the last sweep did, for /health.
_SWEEP: dict[str, Any] = {"last_run": "", "written": 0, "emailed": 0, "failed": 0}


async def sweep_readings() -> dict[str, int]:
    """One pass: write up the readings that went quiet, then send reports owed.

    Nothing here raises: a failure on one reading is logged and the pass moves
    on, because a broken address or a model hiccup must not stop every other
    buyer's report from going out.
    """
    since = store.report_watch_since()
    result = {"written": 0, "emailed": 0, "failed": 0}
    for candidate in store.abandoned_paid_sessions(idle_seconds=REPORT_IDLE_SECONDS,
                                                   watch_since=since,
                                                   max_age_hours=REPORT_MAX_AGE_HOURS):
        # Re-read right before writing: a finish, a resume or an earlier sweep
        # may have reached this reading since the query.
        session = store.get(candidate["id"])
        if not session or session.get("report_id") or session.get("status") != "started":
            continue
        try:
            if not await write_up_abandoned_reading(session):
                result["failed"] += 1
                continue
        except Exception as exc:  # one bad reading must not stop the pass
            result["failed"] += 1
            log.exception("Could not write up session %s: %s", candidate["id"], exc)
            continue
        result["written"] += 1
    for session in store.sessions_waiting_for_report_email(
            watch_since=since, max_age_hours=REPORT_MAX_AGE_HOURS,
            max_attempts=REPORT_EMAIL_MAX_ATTEMPTS):
        status = await deliver_report_email(session["id"])
        if status.startswith("sent"):
            result["emailed"] += 1
        elif status not in ("not configured", "no recipient", "already sent", "no report"):
            result["failed"] += 1
    _SWEEP.update(last_run=store.iso(store.now()), **result)
    if result["written"] or result["emailed"] or result["failed"]:
        log.info("Report sweep: %s written, %s emailed, %s failed",
                 result["written"], result["emailed"], result["failed"])
    return result


async def _report_sweeper() -> None:
    """The pass, every REPORT_SWEEP_SECONDS while the service is up."""
    await asyncio.sleep(min(10, REPORT_SWEEP_SECONDS))
    while True:
        try:
            await sweep_readings()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # the loop itself must keep going
            log.warning("Report sweep failed: %s", exc)
        await asyncio.sleep(REPORT_SWEEP_SECONDS)


# ---------------------------------------------------------------------------
# Report delivery
# ---------------------------------------------------------------------------

def _chart_table_markdown(chart: dict[str, Any]) -> list[str]:
    p = chart.get("pillars", {})
    dm = chart.get("day_master", {})
    lines = [
        "| Pillar | Chart | Element | Meaning |",
        "| --- | --- | --- | --- |",
    ]
    for key, label in (("year", "Year"), ("month", "Month"), ("day", "Day"), ("hour", "Hour")):
        item = p.get(key)
        if item:
            lines.append(f"| {label} | {item['hanja']} ({item['roman']}) | {item['element']} | "
                         f"{saju.OPENING_LABELS[key][1]} |")
        else:
            lines.append(f"| {label} | not known | — | birth time unknown |")
    lines += [
        "",
        f"**Day master:** {dm.get('hanja', '')} {dm.get('roman', '')} "
        f"({dm.get('yin_yang', '')} {dm.get('element', '')})",
        "",
        "**Elements:** " + ", ".join(
            f"{k} {v} ({chart.get('element_percent', {}).get(k, 0)}%)"
            for k, v in (chart.get("elements") or {}).items()
        ),
        "",
    ]
    return lines


def _ten_second_markdown(calendar: dict[str, Any]) -> list[str]:
    """The report's ten-second card as Markdown lines."""
    if not calendar or not calendar.get("months"):
        return []
    lines = ["## Your 2027 in Ten Seconds", "", calendar.get("conclusion", ""), ""]
    for turn in calendar.get("turning_points") or []:
        lines.append(f"- **{turn['label']} — {turn['date']}**: {turn['title']} · {turn['detail']}")
    lines += [f"- **Do this first**: {calendar['first_move']['line']}", ""]
    return lines


def _calendar_markdown(calendar: dict[str, Any]) -> list[str]:
    """The twelve 2027 months as a Markdown table, with the verdicts and the .ics line."""
    if not calendar or not calendar.get("months"):
        return []
    lines = ["### 2027, Month by Month — Go · Watch · Hold", "",
             "| Month | Dates | Solar term | Month pillar | Ten god | Energy | Verdict | Do | Go easy on |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for m in calendar["months"]:
        lines.append(
            f"| {m['animal']} | {m['span']} | {m['jeol']} {m['jeol_english']} | {m['hanja']} ({m['roman']}) | "
            f"{m['ten_god']} | {m['energy']}/100 | {m['verdict_label']} | {m['do']} | {m['easy_on']} |")
    lines += ["", f"Energy index rule: {calendar.get('energy_rule', '')}",
              "Add all twelve to your calendar: open the report page and press “Add to calendar (.ics)”.",
              ""]
    return lines


def _receipt_markdown(receipt: dict[str, Any]) -> list[str]:
    """The calculation receipt as Markdown lines."""
    if not receipt:
        return []
    lines = ["## Calculation Receipt (계산 영수증)", ""]
    rows = (("Receipt code", receipt.get("id")), ("Engine", receipt.get("engine")),
            ("Term source", receipt.get("terms_source")), ("Ipchun (立春)", receipt.get("ipchun")),
            ("Month terms (KST, to the minute)", "; ".join(receipt.get("month_terms") or [])),
            ("Four pillars", receipt.get("pillars")), ("Day master · season", receipt.get("day_master")),
            ("Korean lunar date", receipt.get("lunar")), ("True solar time", receipt.get("true_solar_time")),
            ("Energy index rule", receipt.get("energy_rule")), ("Determinism", receipt.get("determinism")),
            ("AI notice", receipt.get("ai_line")))
    if receipt.get("boundary_note"):
        rows = rows[:8] + (("Boundary note", receipt["boundary_note"]),) + rows[8:]
    lines += [f"- **{label}:** {value}" for label, value in rows if value]
    lines.append("")
    return lines


def report_markdown(session: dict[str, Any]) -> str:
    """The written set as one file: Part 1, Part 2, and where Part 3 is kept."""
    report = session.get("report") or {}
    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    paid = session.get("kind") == "paid"
    calendar = (report.get("calendar") or {}) if paid else {}
    if paid and chart and not calendar.get("months"):
        calendar = report_calendar.attach(report, chart)
    lines = [
        f"# {report.get('headline', 'Your saju reading')}",
        "",
        report.get("summary", ""),
        "",
    ]
    lines += _ten_second_markdown(calendar)
    parts = [part for part in (report.get("parts") or []) if part.get("sections")]
    if parts:
        lines += ["Your reading is one set of three: the five minutes written down (Part 1), the full "
                  "saju summary (Part 2), and your personal 2027 talisman (bujeok) (Part 3 — keep it from the report "
                  "page; it is drawn 9:16 for a phone lock screen).", ""]
        for part in parts:
            lines += [f"# {part.get('number', '')}. {part.get('title', '')} — {part.get('label', '')}",
                      "", part.get("lede", ""), ""]
            if part.get("key") == "saju":
                lines += _chart_table_markdown(chart)
            for section in part.get("sections") or []:
                lines += [f"## {section['heading']}", "", section["body"], ""]
                if calendar and section.get("key") == "months":
                    lines += _calendar_markdown(calendar)
        if "saju" not in {part.get("key") for part in parts}:
            lines += ["## Your Four Pillars", ""] + _chart_table_markdown(chart)
            lines += ["## Part 2 — Your Full Saju Summary", "",
                      "Your whole chart in writing — four pillars, core nature, five elements, work, "
                      "money, love and health, 2027 in full, the months to breathe and the months to "
                      "pace, ninety days of practice and a warm letter — comes with the full "
                      "five-minute reading.", ""]
        if paid:
            lines += ["# 3. Your Personal 2027 Korean Talisman (bujeok) — Part 3 of 3", "",
                      "talisman (bujeok) — the paper charm a Korean keeps for the year ahead. Yours is cut "
                      "from this chart: your day master in the red seal, the month you breathe again "
                      "beneath it, one warm line for the year, at 1080 × 1920 (9:16) for your lock "
                      "screen. Open the report page and press “Keep my talisman” to save it to your "
                      "phone.", ""]
        else:
            lines += ["# 3. Your Personal 2027 Korean Talisman (bujeok) — Part 3 of 3", "",
                      "Your charm is cut from this same chart and comes with the full five-minute "
                      "reading: your day master in the red seal, the month you breathe again beneath "
                      "it, at 1080 × 1920 (9:16) for your lock screen.", ""]
    else:
        lines += ["## Your Four Pillars", ""]
        lines += _chart_table_markdown(chart)
        for section in report.get("sections", []):
            lines += [f"## {section['heading']}", "", section["body"], ""]
    compat = report.get("compatibility") or {}
    if compat:
        hook = compat.get("hook") or {}
        lines += ["# Compatibility — the two of you", ""]
        if hook.get("day_line"):
            lines += [hook["day_line"], ""]
        if hook.get("one_line"):
            lines += [hook["one_line"], ""]
        for section in compat.get("sections") or []:
            lines += [f"## {section['heading']}", "", section["body"], ""]
    turns = session.get("transcript") or []
    if turns:
        lines += ["## Transcript", ""]
        for turn in turns:
            who = "You" if turn.get("role") == "seeker" else f"Master {chosen['name']}"
            lines.append(f"- **{who}:** {turn.get('text', '')}")
        lines.append("")
    if calendar:
        followups = report.get("followups") or prompts.default_followups(chart, calendar)
        lines += ["## Three Questions to Bring to Your Next Five Minutes", ""]
        lines += [f"{index}. {question}" for index, question in enumerate(followups, 1)]
        lines.append("")
        lines += _receipt_markdown(report_calendar.receipt(chart, session.get("report_id") or "",
                                                             calendar))
    lines += [
        "---",
        "For guidance and reflection only — not medical, legal, financial or professional advice.",
        f"Read by {chosen['name']} ({chosen['hangul']}) · {chosen['title']} · K-Saju AI reader",
        f"{BRAND} · Korean Fortune & Destiny (사주팔자) · generated {session.get('ended_at', '')}",
    ]
    return "\n".join(lines)


@app.post("/api/report/{report_id}/email")
async def report_email(request: Request, report_id: str):
    session = store.get_by_report(report_id)
    if not session or not session.get("report"):
        raise HTTPException(404, "Report not found.")
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    email = str(payload.get("email") or session.get("email") or "").strip()
    if "@" not in email or len(email) > 120:
        raise HTTPException(400, "Please enter a valid email address.")
    if notify.mode() == "off":
        return JSONResponse({"ok": False, "status": "not_configured",
                             "message": "Email delivery isn't set up on this deployment. "
                                        "Use the download button instead."}, status_code=200)
    url = f"{base_url(request)}/report/{report_id}"
    chart = session.get("chart") or {}
    report = session["report"]
    paid = session.get("kind") == "paid"
    calendar = report_calendar.attach(report, chart) if (paid and chart) else {}
    receipt = report_calendar.receipt(chart, report_id, calendar) if calendar else {}
    subject, text, html = notify.report_email(chart, report, url, BRAND,
                                              calendar=calendar, receipt=receipt,
                                              report_id=report_id)
    status = await notify.send(email, subject, text, html)
    store.set_email_status(session["id"], status)
    ok = status.startswith("sent")
    if ok and store.claim_report_email(session["id"]):
        # A buyer who mailed it themselves is not mailed it again by the sweeper.
        store.mark_report_emailed(session["id"], status)
    return JSONResponse({"ok": ok, "status": status,
                         "message": "Sent — check your inbox." if ok else f"Could not send: {status}"})


# ---------------------------------------------------------------------------
# Gumroad Ping webhook
# ---------------------------------------------------------------------------
# Gumroad posts application/x-www-form-urlencoded fields; every value is a string,
# so booleans arrive as "true" / "false". Delivery is at least once and may arrive
# out of order (a refund can land before its sale), so a sale is deduplicated on
# sale_id and a refund is remembered even when no session exists yet.
# https://gumroad.com/ping

REFUND_RESOURCES = {"refund", "dispute", "dispute_won", "cancellation"}


def parse_ping(raw: bytes, content_type: str) -> dict[str, Any]:
    """Form-encoded (Gumroad's format) or JSON (handy for curl and tests)."""
    ctype = (content_type or "").lower()
    head = raw.lstrip()[:1]
    if "json" in ctype or head in (b"{", b"["):
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return {}
    pairs = parse_qs(text, keep_blank_values=True)
    return {key: values[0] for key, values in pairs.items() if values}


def verify_gumroad_signature(raw: bytes, header: str, secret: str) -> bool:
    """X-Gumroad-Signature: t=<unix>,v1=<hex HMAC-SHA256 of "t." + raw body>."""
    if not header or not secret:
        return False
    stamps: list[str] = []
    signatures: list[str] = []
    for chunk in header.split(","):
        key, _, value = chunk.strip().partition("=")
        if key.strip() == "t" and value.strip():
            stamps.append(value.strip())
        elif key.strip() == "v1" and value.strip():
            signatures.append(value.strip())
    if not stamps or not signatures:
        return False
    stamp = stamps[0]
    if not (stamp.isascii() and stamp.isdigit()):
        return False
    if abs(time.time() - int(stamp)) > GUMROAD_MAX_SKEW_SECONDS:
        return False
    expected = hmac.new(secret.encode("utf-8"), f"{stamp}.".encode() + raw,
                        hashlib.sha256).hexdigest().encode()
    return any(hmac.compare_digest(expected, candidate.encode()) for candidate in signatures)


def gumroad_verification() -> str:
    parts = []
    if GUMROAD_SIGNATURE_SECRET:
        parts.append("signature")
    if GUMROAD_PING_SECRET:
        parts.append("url_secret")
    if GUMROAD_SELLER_ID or GUMROAD_PRODUCT_ID:
        parts.append("seller_product")
    return "+".join(parts) or "none"


async def deliver_gumroad_access(session_id: str, email: str, link: str) -> None:
    """Send the one-time link after the ping has been acknowledged."""
    status = "no recipient email"
    if email:
        retrieve_url = f"{PUBLIC_BASE_URL}/retrieve" if PUBLIC_BASE_URL else ""
        subject, text, html = notify.access_email(link, BRAND, retrieve_url)
        status = await notify.send(email, subject, text, html)
    store.set_email_status(session_id, status)
    log.info("Gumroad access link for %s → %s (%s)", session_id, email or "?", status)
    if not status.startswith("sent"):
        log.warning("Access link not delivered (%s). Link for %s: %s", status, session_id, link)


async def deliver_talisman_access(order_id: str, email: str, link: str,
                                  couple: bool = False) -> None:
    """Send the talisman page after the ping has been acknowledged."""
    status = "no recipient email"
    if email:
        retrieve_url = f"{PUBLIC_BASE_URL}/retrieve" if PUBLIC_BASE_URL else ""
        subject, text, html = notify.talisman_email(link, BRAND, retrieve_url, couple=couple)
        status = await notify.send(email, subject, text, html)
    store.set_talisman_email_status(order_id, status)
    log.info("Talisman page for %s → %s (%s)", order_id, email or "?", status)
    if not status.startswith("sent"):
        log.warning("Talisman page not delivered (%s). Link for %s: %s", status, order_id, link)


@app.post("/api/webhook/gumroad")
async def gumroad_webhook(request: Request, background: BackgroundTasks):
    raw = await request.body()

    # 1. Authenticate the request. A signed ping must verify; a resource-subscription
    #    post (refund / dispute) is not signed by Gumroad, so a URL secret is the
    #    second way in. With neither configured, seller/product pinning below is the
    #    only check — and with none of the three, the endpoint refuses everything.
    supplied_secret = (request.query_params.get("secret")
                       or request.query_params.get("token") or "")
    url_secret_ok = bool(GUMROAD_PING_SECRET) and hmac.compare_digest(
        supplied_secret.encode("utf-8"), GUMROAD_PING_SECRET.encode("utf-8"))
    signature_ok = bool(GUMROAD_SIGNATURE_SECRET) and verify_gumroad_signature(
        raw, request.headers.get("X-Gumroad-Signature", ""), GUMROAD_SIGNATURE_SECRET)

    if GUMROAD_SIGNATURE_SECRET:
        if not (signature_ok or url_secret_ok):
            log.warning("Rejected Gumroad ping: bad or missing signature from %s", client_ip(request))
            return JSONResponse({"ok": False, "error": "invalid signature"}, status_code=401)
    elif GUMROAD_PING_SECRET:
        if not url_secret_ok:
            log.warning("Rejected Gumroad ping: wrong URL secret from %s", client_ip(request))
            return JSONResponse({"ok": False, "error": "invalid secret"}, status_code=401)
    elif not (GUMROAD_SELLER_ID or GUMROAD_PRODUCT_ID):
        log.error("Gumroad ping received but no verification is configured — refusing. "
                  "Set GUMROAD_SIGNATURE_SECRET, GUMROAD_PING_SECRET or GUMROAD_SELLER_ID.")
        return JSONResponse({"ok": False, "error": "webhook not configured"}, status_code=503)

    data = parse_ping(raw, request.headers.get("content-type", ""))
    if not data:
        return JSONResponse({"ok": False, "error": "unreadable body"}, status_code=400)

    sale_id = str(data.get("sale_id") or "").strip()
    if not sale_id:
        return JSONResponse({"ok": False, "error": "missing sale_id"}, status_code=400)

    # 2. Pin the seller and product when they are configured.
    seller_id = str(data.get("seller_id") or "").strip()
    product_id = str(data.get("product_id") or "").strip()
    permalink = str(data.get("product_permalink") or data.get("permalink") or "").strip()
    params = url_parameters(data)
    couple_sale = is_couple_talisman_ping(product_id, permalink, params,
                                          short_id=str(data.get("short_product_id") or ""),
                                          product_name=str(data.get("product_name") or ""))
    talisman_sale = (not couple_sale) and is_talisman_ping(
        product_id, permalink, params,
        short_id=str(data.get("short_product_id") or ""),
        product_name=str(data.get("product_name") or ""))
    extension_sale = (not talisman_sale) and is_extension_ping(
        product_id, permalink, params,
        short_id=str(data.get("short_product_id") or ""),
        product_name=str(data.get("product_name") or ""))
    if GUMROAD_SELLER_ID and seller_id and not hmac.compare_digest(seller_id.encode("utf-8"),
                                                                  GUMROAD_SELLER_ID.encode("utf-8")):
        log.warning("Rejected Gumroad ping %s: seller %s is not ours", sale_id, seller_id[:12])
        return JSONResponse({"ok": False, "error": "unknown seller"}, status_code=403)
    if GUMROAD_PRODUCT_ID and product_id and not extension_sale and not talisman_sale \
            and not couple_sale \
            and not hmac.compare_digest(product_id.encode("utf-8"),
                                        GUMROAD_PRODUCT_ID.encode("utf-8")):
        log.warning("Rejected Gumroad ping %s: product %s is not the reading", sale_id, product_id[:12])
        return JSONResponse({"ok": False, "error": "unknown product"}, status_code=403)

    resource = str(data.get("resource_name") or "sale").strip().lower()
    refunded = str(data.get("refunded") or "").strip().lower() in TRUTHY
    disputed = str(data.get("disputed") or "").strip().lower() in TRUTHY
    test = str(data.get("test") or "").strip().lower() in TRUTHY
    log.info("Gumroad ping: sale=%s resource=%s refunded=%s disputed=%s test=%s",
             sale_id, resource, refunded, disputed, test)

    # 3. Refunds, chargebacks and cancellations take the link away.
    if refunded or disputed or resource in REFUND_RESOURCES:
        reason = "disputed" if disputed else resource
        store.remember_revocation(sale_id, reason)
        revoked = store.revoke_order(sale_id)
        extension_revoked = store.revoke_extension(sale_id)
        talisman_revoked = store.revoke_talisman(sale_id)
        log.info("Gumroad %s for %s — unused link revoked: %s, unused extension revoked: %s, "
                 "unopened talisman closed: %s",
                 reason, sale_id, revoked, extension_revoked, talisman_revoked)
        return JSONResponse({"ok": True, "revoked": revoked,
                             "extension_revoked": extension_revoked,
                             "talisman_revoked": talisman_revoked})

    if test and not GUMROAD_ALLOW_TEST:
        return JSONResponse({"ok": True, "ignored": "test"})

    if store.is_revoked(sale_id):
        log.info("Gumroad sale %s skipped — a refund arrived first", sale_id)
        return JSONResponse({"ok": True, "skipped": "refunded"})

    email = str(data.get("email") or "").strip()[:120]
    currency = str(data.get("currency") or "").strip().upper()[:8]
    amount: Optional[int] = None
    for field in ("price", "product_price"):
        try:
            amount = int(str(data.get(field) or "").strip())
            break
        except (TypeError, ValueError):
            continue

    # 4. The $7.99 couple set: two charts, two charms, one shared wish.
    #    It opens its own two-person page and never mints a reading or a single
    #    charm. The sale id keys the row, so a repeated ping is a no-op.
    chosen_wish = _gumroad_talisman_type(data, params) if (couple_sale or talisman_sale) else None
    if couple_sale:
        existing = store.get_talisman_by_order(sale_id)
        if existing:
            return JSONResponse({"ok": True, "duplicate": True, "couple": True,
                                 "order": existing["id"], "status": existing["status"]})
        order = store.create_talisman_order(sale_id=sale_id, email=email,
                                            amount_cents=amount, currency=currency,
                                            kind="couple", talisman_type=chosen_wish)
        background.add_task(_note, request, analytics.PAY_PING, "/talisman-claim")
        link = f"{base_url(request)}/talisman-claim?token={order['token']}"
        background.add_task(deliver_talisman_access, order["id"], email, link, True)
        log.info("Couple talisman order %s created from Gumroad sale %s (%s %s, wish=%s, test=%s)",
                 order["id"], sale_id, amount if amount is not None else "?", currency or "?",
                 chosen_wish or "default", test)
        return JSONResponse({"ok": True, "couple": True, "talismans": 2, "order": order["id"],
                             "status": "issued"})

    # 5. The $3.99 talisman, bought on its own: no reading, no link to one.
    #    A page of its own is handed over instead, where the buyer enters a birth
    #    date and one wish. The sale id keys the row, so a repeated ping is a no-op.
    if talisman_sale:
        existing = store.get_talisman_by_order(sale_id)
        if existing:
            return JSONResponse({"ok": True, "duplicate": True, "talisman": True,
                                 "order": existing["id"], "status": existing["status"]})
        order = store.create_talisman_order(sale_id=sale_id, email=email,
                                            amount_cents=amount, currency=currency,
                                            talisman_type=chosen_wish)
        background.add_task(_note, request, analytics.PAY_PING, "/talisman-claim")
        link = f"{base_url(request)}/talisman-claim?token={order['token']}"
        background.add_task(deliver_talisman_access, order["id"], email, link)
        log.info("Talisman order %s created from Gumroad sale %s (%s %s, wish=%s, test=%s)",
                 order["id"], sale_id, amount if amount is not None else "?", currency or "?",
                 chosen_wish or "default", test)
        return JSONResponse({"ok": True, "talisman": True, "order": order["id"],
                             "status": "issued"})

    # 6. A paid extension: five more minutes for the reading it was bought from.
    #    The sale id is the key, so a repeated ping can never add a second block.
    if extension_sale:
        existing = store.get_extension_sale(sale_id)
        if existing:
            return JSONResponse({"ok": True, "duplicate": True, "extension": True,
                                 "session": existing.get("session_id")})
        wanted = (params.get(EXTENSION_URL_PARAM) or "").strip()
        session = store.get(wanted) if wanted else None
        if session and (session["kind"] != "paid" or store.is_expired(session)):
            session = None
        if not session and email:
            session = store.latest_session_for_email(email)
            if session:
                log.info("Extension sale %s attached to session %s by email", sale_id, session["id"])
        status = store.grant_extension(sale_id, session["id"] if session else None, email,
                                       EXTEND_SECONDS, amount, currency)
        if status != "duplicate":
            background.add_task(_note, request, analytics.EXTEND_PING, "/start")
        if not session:
            log.warning("Extension sale %s (%s) matched no reading — kept for a person to link",
                        sale_id, _mask_email(email) or "no address")
            return JSONResponse({"ok": True, "extension": True, "matched": False})
        log.info("Extension %s for session %s: %ss granted from sale %s (%s)",
                 status, session["id"], EXTEND_SECONDS, sale_id,
                 amount if amount is not None else "?")
        return JSONResponse({"ok": True, "extension": True, "matched": True,
                             "session": session["id"], "status": status})

    # 7. A reading sale: one paid session, one one-time link. A charm page that
    #    the old name fallback opened for this same sale (a repeated ping, or a
    #    replay after the fix) is taken back: the sale was the reading.
    withdraw_stray_talisman(sale_id)
    if store.get_by_order(sale_id):
        return JSONResponse({"ok": True, "duplicate": True})

    session = store.create_session(kind="paid", email=email, order_id=sale_id,
                                   amount_cents=amount, currency=currency)
    background.add_task(_note, request, analytics.PAY_PING, "/checkout")
    link = f"{base_url(request)}/start?token={session['token']}"
    background.add_task(deliver_gumroad_access, session["id"], email, link)
    log.info("Paid session %s created from Gumroad sale %s (%s %s, test=%s)",
             session["id"], sale_id, amount if amount is not None else "?", currency or "?", test)
    return JSONResponse({"ok": True, "session": session["id"]})


# ---------------------------------------------------------------------------
# Lemon Squeezy webhook
# ---------------------------------------------------------------------------

def verify_lemon_signature(raw: bytes, signature: str) -> bool:
    if not WEBHOOK_SECRET:
        return False
    digest = hmac.new(WEBHOOK_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, (signature or "").strip())


@app.post("/api/webhook/lemonsqueezy")
async def lemon_webhook(request: Request, background: BackgroundTasks):
    raw = await request.body()
    signature = request.headers.get("X-Signature", "")
    if not WEBHOOK_SECRET:
        log.error("Lemon Squeezy webhook received but LEMONSQUEEZY_WEBHOOK_SECRET is not set.")
        return JSONResponse({"ok": False, "error": "webhook not configured"}, status_code=503)
    if not verify_lemon_signature(raw, signature):
        log.warning("Rejected Lemon Squeezy webhook: bad signature from %s", client_ip(request))
        return JSONResponse({"ok": False, "error": "invalid signature"}, status_code=401)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception:
        return JSONResponse({"ok": False, "error": "invalid json"}, status_code=400)

    event = str((payload.get("meta") or {}).get("event_name") or "")
    data = payload.get("data") or {}
    attrs = data.get("attributes") or {}
    order_id = str(data.get("id") or "")
    log.info("Lemon Squeezy event: %s (order %s)", event, order_id)

    if event == "order_refunded":
        if order_id and store.revoke_order(order_id):
            return JSONResponse({"ok": True, "revoked": True})
        return JSONResponse({"ok": True, "ignored": event})

    if event != "order_created":
        return JSONResponse({"ok": True, "ignored": event or "unknown"})

    if order_id and store.get_by_order(order_id):
        return JSONResponse({"ok": True, "duplicate": True})

    email = str(attrs.get("user_email") or (attrs.get("user") or {}).get("email") or "")
    total = attrs.get("total")
    try:
        amount = int(total) if total is not None else None
    except (TypeError, ValueError):
        amount = None
    session = store.create_session(
        kind="paid", email=email, order_id=order_id or None,
        amount_cents=amount, currency=str(attrs.get("currency") or ""),
    )
    background.add_task(_note, request, analytics.PAY_PING, "/checkout")
    link = f"{base_url(request)}/start?token={session['token']}"
    status = "no recipient email"
    if email:
        retrieve_url = f"{base_url(request)}/retrieve"
        subject, text, html = notify.access_email(link, BRAND, retrieve_url)
        status = await notify.send(email, subject, text, html)
        store.set_email_status(session["id"], status)
    log.info("Paid session %s created for %s (email: %s)", session["id"], email or "?", status)
    return JSONResponse({"ok": True, "session": session["id"], "email": status})


# ---------------------------------------------------------------------------
# Visit metering (anonymous)
# ---------------------------------------------------------------------------
# Two funnel steps happen in the browser and never touch this server as a page:
# pressing the Gumroad buy button on the landing page, and typing a message into
# the reading room. Instead of routing the buyer through a redirect of ours (which
# would put this service in the payment path), the page fires one fire-and-forget
# beacon. The endpoint accepts a single event name from a whitelist — nothing else
# — and answers 204 whatever happens, so a blocked beacon costs one count and
# nothing else.

@app.post("/api/track")
async def api_track(request: Request, background: BackgroundTasks):
    """One anonymous counter for a step the server cannot see."""
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    name = str(payload.get("event") or "").strip() if isinstance(payload, dict) else ""
    # A typed message is not a click: it has its own ceiling, so a long chat is
    # counted to its end and a script still cannot fill the table.
    message = name == analytics.CHAT_MESSAGE
    bucket = "track-msg" if message else "track"
    limit = analytics.MESSAGE_LIMIT_PER_HOUR if message else analytics.TRACK_LIMIT_PER_HOUR
    if rate_limited(f"{bucket}:{client_ip(request)}", limit=limit, window_sec=3600):
        return Response(status_code=204)
    route = analytics.TRACKABLE.get(name)
    if route is None:
        return Response(status_code=204)
    if name in analytics.PAGE_TOKEN_EVENTS:
        # Which page the step happened on (a short token from track.js, never
        # the address); a beacon that sends none keeps the event's own route.
        page = str(payload.get("page") or "") if isinstance(payload, dict) else ""
        if name == analytics.CHECKOUT_CLICK:
            route = analytics.checkout_route(page)
        else:
            route = analytics.page_route(page, route)
    background.add_task(_note, request, name, route)
    return Response(status_code=204)


# ---------------------------------------------------------------------------
# Health / ops
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    checkout = resolve_checkout()
    return JSONResponse({
        "status": "ok",
        "service": "k-saju-voice",
        "brand": BRAND,
        "commit": COMMIT,
        "openai_configured": realtime.configured(),
        "model": realtime.REALTIME_MODEL,
        "voice": realtime.REALTIME_VOICE,
        "voice_speed": realtime.OUTPUT_SPEED,
        # The voice room's brain: the Realtime session hears and transcribes (its
        # own answer is off), gpt-4.1 writes, the speech model says it exactly.
        "voice_brain": {
            "answer_model": realtime.VOICE_BRAIN_MODEL,
            "stt_model": realtime.TRANSCRIBE_MODEL,
            "tts_model": realtime.TTS_MODEL,
            "tts_format": realtime.TTS_FORMAT,
            "tts_speed": realtime.TTS_SPEED,
            "realtime_answers_on_its_own": False,
            # How the room's ear is tuned: the threshold that decides what counts
            # as a voice, the breath it waits for, and the noise filter.
            "vad": realtime.vad_settings(),
            "endpoints": {"turn": "/api/consult/voice-turn",
                          "stream": "/api/consult/voice-turn-stream",
                          "speak": "/api/consult/speak"},
            "sentences": {"part_min_chars": realtime.SPEECH_PART_MIN_CHARS,
                          "streamed": True},
        },
        "report_model": realtime.REPORT_MODEL,
        # One chart, one question, one answer: the temperature the master writes
        # at, and the table of answers already given (see ``chatcache``). A deploy
        # can be checked from outside for both without asking a question.
        "consistency": {
            "chat_temperature": realtime.CHAT_TEMPERATURE,
            "same_question_same_answer": True,
            "cache": chatcache.stats(),
        },
        "email": notify.mode(),
        "email_delivery": notify.status(),
        # A paid reading that goes quiet is written up and mailed by itself; this
        # is how that sweeper is behaving right now.
        "report_sweeper": {
            "interval_seconds": REPORT_SWEEP_SECONDS,
            "idle_seconds": REPORT_IDLE_SECONDS,
            "max_age_hours": REPORT_MAX_AGE_HOURS,
            "max_email_attempts": REPORT_EMAIL_MAX_ATTEMPTS,
            "watched_since": store.report_watch_since() or "",
            "last_run": _SWEEP.get("last_run", ""),
            "last_written": _SWEEP.get("written", 0),
            "last_emailed": _SWEEP.get("emailed", 0),
            "last_failed": _SWEEP.get("failed", 0),
        },
        "retrieve": {
            "path": "/retrieve",
            "gumroad_api": bool(GUMROAD_ACCESS_TOKEN),
            "lookups_per_hour": RETRIEVE_LIMIT_PER_HOUR,
            "shows_link_on_screen": notify.mode() == "off" or RETRIEVE_SHOW_ON_SCREEN,
        },
        "payment_provider": checkout["provider"] or "none",
        "checkout_configured": bool(checkout["url"]),
        "lemonsqueezy_webhook_configured": bool(WEBHOOK_SECRET),
        "gumroad": {
            "ping_path": "/api/webhook/gumroad",
            "verification": gumroad_verification(),
            "seller_pinned": bool(GUMROAD_SELLER_ID),
            "product_pinned": bool(GUMROAD_PRODUCT_ID),
            "test_pings_mint": GUMROAD_ALLOW_TEST,
        },
        # kept for older probes that read the Lemon Squeezy flag
        "webhook_configured": bool(WEBHOOK_SECRET),
        "price": PRICE_LABEL,
        "session_seconds": SESSION_SECONDS,
        "demo_seconds": DEMO_SECONDS,        "demo_daily_cap": DEMO_DAILY_CAP,
        "demo_per_ip_daily_cap": DEMO_IP_DAILY_CAP,
        "demo": {"seconds": DEMO_SECONDS,
                 "daily_cap": DEMO_DAILY_CAP,
                 "per_ip_daily_cap": DEMO_IP_DAILY_CAP,
                 "used_today": store.demo_hits_today("0.0.0.0")[0],
                 # The free preview is a typed 60-second chat: no microphone, no
                 # Realtime voice, and the minute is counted from the visitor's
                 # first question. These are what a deploy can be checked against.
                 "mode": "chat",
                 "chat_seconds": DEMO_SECONDS,
                 "unlimited_questions_within_the_minute": True,
                 "voice": False},
        "extension": {
            "price": EXTEND_PRICE_LABEL,
            "seconds": EXTEND_SECONDS,
            "checkout_configured": bool(GUMROAD_EXTENSION_URL),
            "checkout_url": GUMROAD_EXTENSION_URL or "",
            "product_id_pinned": bool(GUMROAD_EXTENSION_PRODUCT_ID),
            "link_param": EXTENSION_URL_PARAM,
            # The page left open while the buyer pays asks this, so a stuck
            # watch is visible here before a buyer has to write in about it.
            "watch": {"path": "/api/consult/extend/watch",
                      "poll_seconds": EXTEND_WATCH_SECONDS,
                      "asks_per_hour": EXTEND_WATCH_LIMIT_PER_HOUR},
        },
        # The standalone $3.99 talisman: what it is called on Gumroad and how a
        # ping is recognised as its own, so a live check can see the separation.
        "talisman": {
            "price": TALISMAN_PRICE_LABEL,
            "checkout_url": GUMROAD_TALISMAN_URL or "",
            "slug": GUMROAD_TALISMAN_SLUG,
            "short_id": GUMROAD_TALISMAN_SHORT_ID,
            "product_id_pinned": bool(GUMROAD_TALISMAN_PRODUCT_ID),
            "claim_path": "/talisman-claim",
            "purposes": [item["key"] for item in talisman.wish_type_list()],
            "couple": {
                "price": COUPLE_PRICE_LABEL,
                "checkout_url": GUMROAD_COUPLE_URL or "",
                "slug": GUMROAD_COUPLE_SLUG,
                "short_id": GUMROAD_COUPLE_SHORT_ID,
                "product_id_pinned": bool(GUMROAD_COUPLE_PRODUCT_ID),
                "talismans": 2,
                "claim_path": "/talisman-claim",
                "link_param": COUPLE_URL_PARAM,
            },
        },
        "saju": {"engine": "lunar-python solar terms (KASI-verified), korean-lunar-calendar",
                 "range": [saju.MIN_YEAR, saju.MAX_YEAR], "jasi_mode": saju.JASI_MODE,
                 "concerns": list(saju.CONCERNS),
                 "sewoon": [saju.sewoon(2027)["hanja"]]},
        "readers": readers.summary(),
        "sessions": store.stats(),
        # The owner's own free test links (`/admin/free-test?token=…`): off until
        # ADMIN_TOKEN is set on the deployment.
        "owner_test": {"path": "/admin/free-test", "configured": bool(ADMIN_TOKEN),
                       "kinds": ["paid", "demo"], "session_days": OWNER_TEST_TTL_DAYS},
        # Anonymous visit counters for today and the last week; a read failure
        # here must never fail the health check Render restarts on.
        "analytics": _analytics_or_empty(),
    })


def _analytics_or_empty() -> dict[str, Any]:
    try:
        return analytics.summary(7)
    except Exception as exc:  # noqa: BLE001
        log.warning("Analytics summary unavailable: %s", exc)
        return {"anonymous": True, "error": "unavailable"}


@app.get("/stats")
async def stats(request: Request, token: str = "", days: int = 14):
    """Day-by-day visit counters for the operator alone.

    There is deliberately no public dashboard: these are the store's numbers.
    ADMIN_TOKEN has to be set on the deployment, and the same value is required
    here (as ?token= or an X-Admin-Token header).
    """
    if not ADMIN_TOKEN:
        raise HTTPException(503, "Stats are off — set ADMIN_TOKEN to read them.")
    supplied = token or request.headers.get("x-admin-token", "")
    if not hmac.compare_digest(supplied, ADMIN_TOKEN):
        raise HTTPException(403, "Admin token required.")
    if rate_limited(f"stats:{client_ip(request)}", limit=60, window_sec=3600):
        raise HTTPException(429, "Too many requests.")
    try:
        payload = analytics.details(days)
    except Exception as exc:  # noqa: BLE001
        log.error("Stats read failed: %s", exc)
        raise HTTPException(500, "Could not read the counters.")
    payload.update({"commit": COMMIT, "today": store.now().strftime("%Y-%m-%d")})
    return JSONResponse(payload)


@app.get("/api/realtime/probe")
async def realtime_probe(request: Request):
    """Live check that model + voice + transcription work (admin use).

    Set ADMIN_TOKEN to require ?token=<value> (or an X-Admin-Token header).
    """
    if ADMIN_TOKEN:
        supplied = request.query_params.get("token") or request.headers.get("x-admin-token", "")
        if not hmac.compare_digest(supplied, ADMIN_TOKEN):
            raise HTTPException(403, "Admin token required.")
    if rate_limited(f"probe:{client_ip(request)}", limit=5, window_sec=3600):
        raise HTTPException(429, "Too many probes.")
    try:
        result = await realtime.probe_realtime()
    except Exception as exc:
        return JSONResponse({"ok": False, "error": str(exc)[:400]}, status_code=503)
    return JSONResponse(result)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")),
                reload=False, proxy_headers=True, forwarded_allow_ips="*")
