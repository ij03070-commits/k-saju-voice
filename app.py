"""
K-Fortune · K-Saju English AI voice reading service
===================================================

A fully unattended, browser-based Korean saju (Four Pillars) reading:

  landing page ─▶ free chart preview ─▶ Gumroad checkout (or Lemon Squeezy)
                                           │  Ping webhook (signed / pinned seller)
                                           ▼
                          one-time private link (/start?token=...)
                                           │
                     chart calculated ─▶ OpenAI Realtime (WebRTC, English voice)
                                           │
                                   written report (/report/<id>)

Run locally:  uvicorn app:app --reload --port 8000
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

import httpx  # noqa: E402
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import (HTMLResponse, JSONResponse, PlainTextResponse,  # noqa: E402
                               RedirectResponse)
from fastapi.staticfiles import StaticFiles  # noqa: E402
from fastapi.templating import Jinja2Templates  # noqa: E402
from jinja2 import ChoiceLoader, FileSystemLoader  # noqa: E402

import notify  # noqa: E402
import prompts  # noqa: E402
import readers  # noqa: E402
import realtime  # noqa: E402
import saju  # noqa: E402
import store  # noqa: E402

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
)
log = logging.getLogger("ksaju")

BRAND = os.getenv("BRAND_NAME", "K-Fortune")
PRICE_LABEL = os.getenv("PRICE_LABEL", "$7.99")
# The only address the service publishes; never a personal one.
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "kfortune.voice@gmail.com").strip() or "kfortune.voice@gmail.com"
SESSION_SECONDS = int(os.getenv("SESSION_SECONDS", "300"))
DEMO_SECONDS = int(os.getenv("DEMO_SECONDS", "60"))
CHECKOUT_URL = os.getenv("LEMONSQUEEZY_CHECKOUT_URL", "").strip()
WEBHOOK_SECRET = os.getenv("LEMONSQUEEZY_WEBHOOK_SECRET", "").strip()

# --- payments -------------------------------------------------------------
# Gumroad is the primary rail; the Lemon Squeezy path is kept for compatibility.
# PAYMENT_PROVIDER pins which checkout the landing page points at (gumroad |
# lemonsqueezy); when it is unset the Gumroad URL wins if it is configured.
PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "").strip().lower()
GENERIC_CHECKOUT_URL = os.getenv("CHECKOUT_URL", "").strip()
GUMROAD_CHECKOUT_URL = os.getenv("GUMROAD_CHECKOUT_URL", "").strip()
GUMROAD_SELLER_ID = os.getenv("GUMROAD_SELLER_ID", "").strip()
GUMROAD_PRODUCT_ID = os.getenv("GUMROAD_PRODUCT_ID", "").strip()
# Ping signing (X-Gumroad-Signature: t=…,v1=…) — off by default on Gumroad.
GUMROAD_SIGNATURE_SECRET = os.getenv("GUMROAD_SIGNATURE_SECRET", "").strip()
# Alternative when signing is off: a shared secret appended to the ping URL.
GUMROAD_PING_SECRET = os.getenv("GUMROAD_PING_SECRET", "").strip()
# Gumroad sends test=true for its “Send test ping” button and for the seller's
# own test purchases. Off by default so neither mints a paid link.
GUMROAD_ALLOW_TEST = os.getenv("GUMROAD_ALLOW_TEST", "0").strip().lower() in ("1", "true", "yes", "on")
GUMROAD_MAX_SKEW_SECONDS = int(os.getenv("GUMROAD_MAX_SKEW_SECONDS", "300"))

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

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
COMMIT = (os.getenv("RENDER_GIT_COMMIT") or os.getenv("GIT_COMMIT") or "")[:7]
# Free demo: a 60-second taste, capped for the whole day and per network so a
# stranger cannot spend the OpenAI budget by circling back to /demo. 0 = no cap.
# DEMO_DAILY_LIMIT is the older name and is still read for existing deployments.
DEMO_DAILY_CAP = int(os.getenv("DEMO_DAILY_CAP") or os.getenv("DEMO_DAILY_LIMIT") or "20")
DEMO_IP_DAILY_CAP = int(os.getenv("DEMO_IP_DAILY_CAP") or "2")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "").strip()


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


def direct_checkout(url: str) -> str:
    """The Gumroad link that opens the card form in one step.

    Gumroad shows a product page before the checkout; ``?wanted=true`` skips it
    and puts the buyer straight into the payment step. Other providers (and an
    empty link) are returned unchanged, and an existing wanted=true is kept.
    """
    target = (url or "").strip()
    if not target or "gumroad.com" not in target:
        return target
    parts = urlsplit(target)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    wanted = {key.lower(): value for key, value in pairs}.get("wanted", "")
    if wanted.lower() != "true":
        pairs = [(key, value) for key, value in pairs if key.lower() != "wanted"]
        pairs.append(("wanted", "true"))
    return urlunsplit((parts.scheme, parts.netloc, parts.path,
                       urlencode(pairs), parts.fragment))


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
    log.info("=" * 70)
    log.info("%s · K-Saju voice service", BRAND)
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
    log.info("=" * 70)
    yield


app = FastAPI(title=f"{BRAND} — K-Saju voice reading", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def landing(request: Request):
    checkout = resolve_checkout()
    return templates.TemplateResponse(request, "landing.html", {
        "brand": BRAND,
        "price": PRICE_LABEL,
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
        "brand": BRAND, "price": PRICE_LABEL, "commit": COMMIT,
        "contact_email": CONTACT_EMAIL,
    })


@app.get("/thanks", response_class=HTMLResponse)
async def thanks(request: Request, sale_id: str = ""):
    """Landing spot for the Gumroad product's “Redirect URL after purchase”.

    The Ping webhook creates the session; this page hands the buyer their link and
    makes sure they keep it: a link that is not emailed exists nowhere else, and
    the buyer who closes this tab would otherwise have bought nothing. The link is
    shown only while it has not gone out by email (no mail backend configured, or
    the send has not finished) — never as a bare credential for anyone who knows a
    sale id.
    """
    sale_id = sale_id.strip()
    session = store.get_by_order(sale_id) if sale_id else None
    base = base_url(request)
    if session and session.get("report_id"):
        return RedirectResponse(f"/report/{session['report_id']}", status_code=303)

    context = {"brand": BRAND, "state": "preparing", "masked": "", "link": "",
               "retrieve_url": f"{base}/retrieve"}
    if session and session["status"] == "issued" and not store.is_expired(session):
        masked = _mask_email(session.get("email") or "")
        sent = (session.get("email_status") or "").startswith("sent")
        context["masked"] = masked
        if sent:
            context["state"] = "emailed"
        elif masked:
            context["state"] = "show"
            context["link"] = f"{base}/start?token={session['token']}"
        else:
            context["state"] = "no_email"
    return templates.TemplateResponse(request, "thanks.html", context)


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
        if GUMROAD_PRODUCT_ID and str(sale.get("product_id") or "") not in ("", GUMROAD_PRODUCT_ID):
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


def session_from_gumroad_sale(sale: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Recreate the paid session from a Gumroad sale record (idempotent on sale id)."""
    sale_id = str(sale.get("id") or sale.get("sale_id") or "").strip()
    if not sale_id:
        return None
    existing = store.get_by_order(sale_id)
    if existing:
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
    log.info("Paid session %s recreated from Gumroad sale %s for /retrieve", session["id"], sale_id)
    return session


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
    if not sessions and GUMROAD_ACCESS_TOKEN:
        lookup, sale = await gumroad_find_sale(email)
        context["api"] = lookup
        if lookup == "found" and sale:
            recovered = session_from_gumroad_sale(sale)
            if recovered:
                sessions = [recovered]

    rows = retrieval_rows(sessions, base_url(request))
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


@app.get("/demo")
async def demo(request: Request, reader: str = ""):
    ip = client_ip(request)
    if rate_limited(f"demo:{ip}", limit=5, window_sec=3600):
        raise HTTPException(429, "Too many demo sessions from this network. Please try again later.")

    # Two caps keep /demo from becoming a free faucet for the OpenAI voice API:
    # a whole-service daily ceiling, and a small per-network one so a single
    # visitor cannot walk off with the day's supply. Neither opens a session.
    used_today, used_from_ip = store.demo_hits_today(ip)
    book_label = f"Book a {minutes_label(SESSION_SECONDS)}-minute reading · {PRICE_LABEL}"
    if DEMO_DAILY_CAP and used_today >= DEMO_DAILY_CAP:
        log.info("Demo blocked for %s: daily cap of %s reached", ip, DEMO_DAILY_CAP)
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "Today's free demo quota is full",
            "body": ("Today's free demo quota is full — you can still preview your full Four Pillars "
                     f"chart for free on the home page or book a {minutes_label(SESSION_SECONDS)}-minute "
                     f"reading for {PRICE_LABEL}."),
            "cta_href": "/#chart", "cta_label": "Preview my chart for free",
            "cta2_href": direct_checkout(resolve_checkout()["url"]) or "/#pricing", "cta2_label": book_label,
        }, status_code=429)
    if DEMO_IP_DAILY_CAP and used_from_ip >= DEMO_IP_DAILY_CAP:
        log.info("Demo blocked for %s: %s per-network demos already used", ip, used_from_ip)
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "You've used today's free demo",
            "body": ("This connection has already had today's free demo. You can still preview your "
                     f"full Four Pillars chart for free on the home page, or book a "
                     f"{minutes_label(SESSION_SECONDS)}-minute reading for {PRICE_LABEL}."),
            "cta_href": "/#chart", "cta_label": "Preview my chart for free",
            "cta2_href": direct_checkout(resolve_checkout()["url"]) or "/#pricing", "cta2_label": book_label,
        }, status_code=429)

    session = store.create_session(kind="demo", ttl=timedelta(hours=1))
    store.record_demo_hit(ip)
    log.info("Demo session %s issued to %s (%s/%s today, %s/%s from this network)",
             session["id"], ip, used_today + 1, DEMO_DAILY_CAP or "∞",
             used_from_ip + 1, DEMO_IP_DAILY_CAP or "∞")
    chosen_id = reader.strip().lower()
    suffix = f"&reader={chosen_id}" if readers.is_known(chosen_id) else ""
    return RedirectResponse(f"/start?token={session['token']}{suffix}", status_code=303)


@app.get("/start", response_class=HTMLResponse)
async def start_page(request: Request, token: str = "", reader: str = ""):
    session = store.get_by_token(token.strip()) if token else None
    if not session:
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "This link isn't valid",
            "body": "The link may have been copied incompletely. If you bought a reading, enter the "
                    "email address you paid with at /retrieve and we will give you the link again.",
            "cta_href": "/retrieve", "cta_label": "Find my link",
        }, status_code=404)
    if session.get("report_id"):
        return RedirectResponse(f"/report/{session['report_id']}", status_code=303)
    if store.is_expired(session):
        return templates.TemplateResponse(request, "message.html", {
            "brand": BRAND, "title": "This link has expired",
            "body": "Private links stay valid for a limited time. If you bought a reading and never "
                    "used it, enter the email address you paid with at /retrieve.",
            "cta_href": "/retrieve", "cta_label": "Find my link",
        }, status_code=410)
    if session["status"] != "issued":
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
    return templates.TemplateResponse(request, "consult.html", {
        "brand": BRAND,
        "token": session["token"],
        "kind": session["kind"],
        "session_minutes": minutes_label(minutes),
        "max_seconds": minutes,
        "price": PRICE_LABEL,
        "reader": readers.public_card(readers.get_reader(chosen_id)),
        "reader_pinned": pinned,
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
    return templates.TemplateResponse(request, "report.html", {
        "brand": BRAND,
        "report": session["report"],
        "chart": chart,
        "transcript": session.get("transcript") or [],
        "report_id": report_id,
        "reader": readers.public_card(readers.get_reader(session.get("reader_id") or "")),
        "email": session.get("email") or "",
        "email_status": session.get("email_status") or "",
        "created": (session.get("ended_at") or session.get("created_at") or "")[:16].replace("T", " "),
        "summary_lines": saju.chart_summary_lines(chart) if chart else [],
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
# API: chart preview
# ---------------------------------------------------------------------------

async def _chart_preview(request: Request) -> JSONResponse:
    """Calculate a K-Saju chart from birth details — pure saju.py maths, no OpenAI call."""
    if rate_limited(f"chart:{client_ip(request)}", limit=60, window_sec=3600):
        raise HTTPException(429, "Too many chart requests. Please try again in a little while.")
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON body.")
    try:
        birth = saju.BirthInput.from_dict(payload.get("birth") or payload)
        chart = saju.build_chart(birth)
    except saju.SajuError as exc:
        raise HTTPException(400, str(exc))
    return JSONResponse({
        "chart": chart,
        "summary": saju.chart_summary_lines(chart),
        "concern_label": saju.CONCERN_LABEL.get(chart["input"]["concern"], ""),
    })


@app.post("/api/chart-preview")
async def api_chart_preview(request: Request):
    """The landing page's free chart: visitors get four pillars, day master and element
    balance with no sign-up, no email and no payment. Costs nothing to serve."""
    return await _chart_preview(request)


@app.post("/api/chart")
async def api_chart(request: Request):
    """Same calculation under its original name, kept for older pages and clients."""
    return await _chart_preview(request)


# ---------------------------------------------------------------------------
# API: consultation lifecycle
# ---------------------------------------------------------------------------

@app.post("/api/consult/start")
async def api_consult_start(request: Request):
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

    name = str(payload.get("name") or "")[:60].strip()
    email = str(payload.get("email") or "")[:120].strip()
    max_seconds = DEMO_SECONDS if session["kind"] == "demo" else SESSION_SECONDS

    # Which of the ten AI readers gives this reading, and therefore which Realtime
    # voice the browser will hear. The chosen id travels from the reader cards on
    # the landing page (and the /demo link) into this request.
    reader_id = str(payload.get("reader_id") or session.get("reader_id") or "").strip().lower()
    chosen = readers.get_reader(reader_id)

    instructions = prompts.build_master_instructions(chart, chosen)
    try:
        secret = await realtime.create_client_secret(instructions, max_seconds,
                                                     voice=chosen["voice"])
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
    log.info("Session %s started (%s, %ss, %s, reader %s/%s)", claimed["id"], session["kind"],
             max_seconds, chart["four_pillars"], chosen["name"], chosen["voice"])
    return JSONResponse({
        "session_id": claimed["id"],
        "client_secret": secret["client_secret"],
        "model": secret["model"],
        "voice": secret["voice"],
        "max_seconds": max_seconds,
        "chart": chart,
        "reader": readers.public_card(chosen),
        "opening": prompts.build_greeting_instruction(chosen),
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
    if session.get("report_id"):
        return JSONResponse({"report_id": session["report_id"],
                             "url": f"/report/{session['report_id']}"})

    turns = _clean_turns(payload.get("turns"))
    try:
        duration = int(payload.get("duration_sec") or 0)
    except (TypeError, ValueError):
        duration = 0
    duration = max(0, min(duration, 3600))

    store.finish_session(session_id, turns, duration)
    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    transcript = prompts.transcript_text(turns, chosen)

    report: Optional[dict[str, Any]] = None
    if chart:
        report = await realtime.generate_report(chart, transcript, chosen)
    if not report and chart:
        report = prompts.fallback_report(chart, transcript, chosen)
    if not report:
        raise HTTPException(500, "The report could not be generated for this session.")

    report["transcript"] = turns
    report["reader"] = {"id": chosen["id"], "name": chosen["name"], "hangul": chosen["hangul"],
                       "title": chosen["title"],
                       "avatar_url": f"/static/readers/{chosen['id']}.png"}
    report_id = store.save_report(session_id, report)
    log.info("Report %s ready for session %s (%s turns, %ss, %s, reader %s)",
             report_id, session_id, len(turns), duration, report.get("generated_by"),
             chosen["name"])
    return JSONResponse({"report_id": report_id, "url": f"/report/{report_id}"})


# ---------------------------------------------------------------------------
# Report delivery
# ---------------------------------------------------------------------------

def report_markdown(session: dict[str, Any]) -> str:
    report = session.get("report") or {}
    chart = session.get("chart") or {}
    chosen = readers.get_reader(session.get("reader_id") or "")
    p = chart.get("pillars", {})
    dm = chart.get("day_master", {})
    lines = [
        f"# {report.get('headline', 'Your saju reading')}",
        "",
        report.get("summary", ""),
        "",
        "## Your Four Pillars",
        "",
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
    for section in report.get("sections", []):
        lines += [f"## {section['heading']}", "", section["body"], ""]
    turns = session.get("transcript") or []
    if turns:
        lines += ["## Transcript", ""]
        for turn in turns:
            who = "You" if turn.get("role") == "seeker" else f"Master {chosen['name']}"
            lines.append(f"- **{who}:** {turn.get('text', '')}")
        lines.append("")
    lines += [
        "---",
        "For guidance and reflection only — not medical, legal, financial or professional advice.",
        f"Read by {chosen['name']} ({chosen['hangul']}) · {chosen['title']} · K-Saju AI reader",
        f"{BRAND} · Korean Saju (사주팔자) · generated {session.get('ended_at', '')}",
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
    subject, text, html = notify.report_email(session.get("chart") or {}, session["report"], url, BRAND)
    status = await notify.send(email, subject, text, html)
    store.set_email_status(session["id"], status)
    ok = status.startswith("sent")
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
    if GUMROAD_SELLER_ID and seller_id and not hmac.compare_digest(seller_id.encode("utf-8"),
                                                                  GUMROAD_SELLER_ID.encode("utf-8")):
        log.warning("Rejected Gumroad ping %s: seller %s is not ours", sale_id, seller_id[:12])
        return JSONResponse({"ok": False, "error": "unknown seller"}, status_code=403)
    if GUMROAD_PRODUCT_ID and product_id and not hmac.compare_digest(product_id.encode("utf-8"),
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
        log.info("Gumroad %s for %s — unused link revoked: %s", reason, sale_id, revoked)
        return JSONResponse({"ok": True, "revoked": revoked})

    if test and not GUMROAD_ALLOW_TEST:
        return JSONResponse({"ok": True, "ignored": "test"})

    if store.is_revoked(sale_id):
        log.info("Gumroad sale %s skipped — a refund arrived first", sale_id)
        return JSONResponse({"ok": True, "skipped": "refunded"})

    if store.get_by_order(sale_id):
        return JSONResponse({"ok": True, "duplicate": True})

    # 4. A real sale: one paid session, one one-time link.
    email = str(data.get("email") or "").strip()[:120]
    currency = str(data.get("currency") or "").strip().upper()[:8]
    amount: Optional[int] = None
    for field in ("price", "product_price"):
        try:
            amount = int(str(data.get(field) or "").strip())
            break
        except (TypeError, ValueError):
            continue
    session = store.create_session(kind="paid", email=email, order_id=sale_id,
                                   amount_cents=amount, currency=currency)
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
async def lemon_webhook(request: Request):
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
        "report_model": realtime.REPORT_MODEL,
        "email": notify.mode(),
        "email_delivery": notify.status(),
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
        "demo_seconds": DEMO_SECONDS,
        "demo_daily_cap": DEMO_DAILY_CAP,
        "demo_per_ip_daily_cap": DEMO_IP_DAILY_CAP,
        "demo": {"seconds": DEMO_SECONDS,
                 "daily_cap": DEMO_DAILY_CAP,
                 "per_ip_daily_cap": DEMO_IP_DAILY_CAP,
                 "used_today": store.demo_hits_today("0.0.0.0")[0]},
        "saju": {"engine": "lunar-python solar terms (KASI-verified), korean-lunar-calendar",
                 "range": [saju.MIN_YEAR, saju.MAX_YEAR], "jasi_mode": saju.JASI_MODE,
                 "concerns": list(saju.CONCERNS),
                 "sewoon": [saju.sewoon(2027)["hanja"]]},
        "readers": readers.summary(),
        "sessions": store.stats(),
    })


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
