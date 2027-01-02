"""Email delivery: SMTP, an HTTPS webhook (Google Apps Script), or off.

`EMAIL_BACKEND` picks the road (read at call time, so a dashboard change takes
effect without a restart):

    auto      (default) — the webhook when it is configured, otherwise SMTP, otherwise off
    off       — never send; the caller falls back to showing the link on screen
    smtp      — SMTP only
    webhook   — the HTTPS webhook only

**Render's Free plan blocks outbound SMTP (ports 25, 465 and 587)**, so on a free
instance the SMTP road cannot deliver: use the webhook (Apps Script over 443), an
SMTP relay on an unblocked port such as 2525, or a paid instance.
"""

from __future__ import annotations

import asyncio
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from typing import Any, Iterable

import httpx

import prompts
import report_calendar

log = logging.getLogger("ksaju.mail")

# What every email about a reading ends on. The service sells consolation, not a
# verdict, so the last word is a warm one even in an automated mail.
CONSOLATION = (
    "A last word before you go. You have carried a lot on your own, and most of it without "
    "anyone thanking you for it. Whatever this reading touched, none of it was yours to blame: "
    "seasons turn, and you turn with them. Put a little of it down tonight — you have done "
    "enough for one day. When the next turning point comes, or on a hard day before it, come "
    "back and tell us how it went, and we will pick it up from where you left it."
)

# The line the whole service is built on; it signs off every reading mail.
BRAND_LINE = "Your warm friend at K-Saju — looking ahead to a brighter future."

# The difference, said once in the mail: kind saju, never fear sold for money.
KIND_LINE = ("K-Saju is 선한 사주 — kind saju. We never sell fear: no bad luck, no pressure to "
             "buy anything else. If this message is enough, that is enough.")

# The letter the report mail ends on. Not a summary — the one thing a reader
# would write on a card the person keeps.
LETTER = (
    "Dear {name},\n\n"
    "If you read nothing else again, read this one. You have been brave in a quiet way that nobody "
    "stood up and clapped for, and the tiredness you feel is not a flaw in you — it is what carrying "
    "something looks like from the inside. Whatever the chart said today, the year ahead is not a "
    "verdict on you; it is weather, and you already know how to walk in weather.\n\n"
    "So tonight: put a little of it down, eat something warm, and let someone look after you for "
    "once. You do not have to be strong in this one.\n\n"
    "When the season turns — or on a day it feels too heavy — come back and tell us how it went. "
    "There is a friend here who remembers the shape of your year.\n\n"
    "— Your warm friend at K-Saju, looking ahead to a brighter future"
)


def consolation_letter(chart: dict | None = None) -> str:
    """The letter at the end of a report mail, addressed to the person if we know them."""
    name = ""
    if isinstance(chart, dict):
        name = str((chart.get("input") or {}).get("name") or "").strip()
    return LETTER.format(name=name or "friend")


def _cfg() -> dict[str, Any]:
    """Current settings, read from the environment on every call."""
    port = os.getenv("SMTP_PORT", "465").strip() or "465"
    try:
        port_num = int(port)
    except ValueError:
        port_num = 465
    return {
        "backend": (os.getenv("EMAIL_BACKEND", "auto") or "auto").strip().lower(),
        "host": os.getenv("SMTP_HOST", "").strip(),
        "port": port_num,
        "user": os.getenv("SMTP_USER", "").strip(),
        "password": os.getenv("SMTP_PASSWORD", ""),
        "from": os.getenv("EMAIL_FROM", "").strip(),
        "webhook_url": os.getenv("EMAIL_WEBHOOK_URL", "").strip(),
        "webhook_secret": os.getenv("EMAIL_WEBHOOK_SECRET", "").strip(),
        "brand": os.getenv("BRAND_NAME", "K-Saju").strip() or "K-Saju",
    }


def _smtp_ready(cfg: dict[str, Any]) -> bool:
    return bool(cfg["host"] and cfg["user"] and cfg["password"])


def _webhook_ready(cfg: dict[str, Any]) -> bool:
    return bool(cfg["webhook_url"] and cfg["webhook_secret"])


def mode() -> str:
    """'smtp', 'webhook' or 'off' — what `send()` would use right now."""
    cfg = _cfg()
    backend = cfg["backend"]
    if backend in ("off", "none", "disabled", "0", "false", "no"):
        return "off"
    if backend == "smtp":
        return "smtp" if _smtp_ready(cfg) else "off"
    if backend in ("webhook", "https", "apps_script", "appsscript"):
        return "webhook" if _webhook_ready(cfg) else "off"
    # auto (and anything unrecognised): webhook first — it works on hosts that
    # block SMTP, which is exactly where it gets configured.
    if _webhook_ready(cfg):
        return "webhook"
    if _smtp_ready(cfg):
        return "smtp"
    return "off"


def status() -> dict[str, Any]:
    """Non-secret summary for /health and the startup log."""
    cfg = _cfg()
    return {
        "backend": cfg["backend"],
        "mode": mode(),
        "smtp_configured": _smtp_ready(cfg),
        "smtp_host": cfg["host"] or "",
        "smtp_port": cfg["port"],
        "webhook_configured": _webhook_ready(cfg),
        "hint": "" if mode() != "off" else
                "set EMAIL_WEBHOOK_URL + EMAIL_WEBHOOK_SECRET (works on Render Free) "
                "or SMTP_HOST/SMTP_USER/SMTP_PASSWORD (needs a paid instance)",
    }


def _smtp_send(cfg: dict[str, Any], to: str, subject: str, text: str, html: str) -> None:
    _, from_addr = parseaddr(cfg["from"] or cfg["user"])
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((cfg["brand"], from_addr or cfg["user"]))
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    if cfg["port"] == 465:
        with smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=25,
                              context=ssl.create_default_context()) as server:
            server.login(cfg["user"], cfg["password"])
            server.send_message(msg)
    else:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=25) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.login(cfg["user"], cfg["password"])
            server.send_message(msg)


async def send(to: str, subject: str, text: str, html: str) -> str:
    """Send an email and return a short human-readable status."""
    if not to:
        return "no recipient"
    cfg = _cfg()
    kind = mode()
    if kind == "off":
        log.warning("Email not configured — message '%s' was not sent.", subject)
        return "not configured"
    if kind == "webhook":
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                resp = await client.post(cfg["webhook_url"], json={
                    "secret": cfg["webhook_secret"], "to": to,
                    "subject": subject, "text": text, "html": html,
                })
            if resp.status_code >= 400:
                raise RuntimeError(f"webhook {resp.status_code}: {resp.text[:160]}")
            return "sent (webhook)"
        except Exception as exc:
            log.error("Email webhook failed: %s", exc)
            return f"failed: {exc}"
    try:
        await asyncio.to_thread(_smtp_send, cfg, to, subject, text, html)
        return "sent"
    except Exception as exc:
        log.error("SMTP send failed: %s", exc)
        return f"failed: {exc}"


def _shell(brand: str, eyebrow: str, heading: str, intro: str, body_html: str,
           footer: str) -> str:
    return f"""<!doctype html><html><body style="margin:0;padding:24px;background:#0f1220;
font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:#f3ead6">
<div style="max-width:560px;margin:0 auto;background:#151a2b;border:1px solid #2a3150;border-radius:14px;padding:28px">
  <div style="letter-spacing:.28em;font-size:11px;color:#e8c88a">{eyebrow}</div>
  <h1 style="font-family:Georgia,serif;font-weight:500;font-size:26px;margin:14px 0 10px">{heading}</h1>
  <p style="color:#c8cbd9;line-height:1.6;font-size:15px">{intro}</p>
  {body_html}
  <p style="color:#6f7590;font-size:11px;margin-top:22px">{footer}</p>
</div></body></html>"""


def access_email(link: str, brand: str = "", retrieve_url: str = "") -> tuple[str, str, str]:
    """The one-time reading link, sent right after payment."""
    brand = brand or _cfg()["brand"]
    subject = f"Your {brand} reading is ready"
    lost = (f"\nKeep this email. If you lose the link, open {retrieve_url} and enter the "
            f"email address you paid with.\n" if retrieve_url else "")
    text = (
        f"Thank you for your {brand} reading.\n\n"
        f"Open your private session here (the link works once):\n{link}\n\n"
        "You will enter your birth date, time and place, then speak with Master Haneul "
        "for five minutes. A written report follows.\n"
        f"{lost}\n"
        "For guidance and reflection only — not medical, legal or financial advice.\n"
    )
    lost_html = (f'<p style="color:#8a90a8;font-size:12px;line-height:1.6">Lost the link? Go to '
                 f'<a href="{retrieve_url}" style="color:#e8c88a">{retrieve_url}</a> and enter the '
                 f'email address you paid with.</p>' if retrieve_url else "")
    html = f"""<!doctype html><html><body style="margin:0;padding:24px;background:#0f1220;
font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:#f3ead6">
<div style="max-width:560px;margin:0 auto;background:#151a2b;border:1px solid #2a3150;border-radius:14px;padding:28px">
  <div style="letter-spacing:.28em;font-size:11px;color:#e8c88a">K·SAJU · KOREAN FORTUNE &amp; DESTINY</div>
  <h1 style="font-family:Georgia,serif;font-weight:500;font-size:26px;margin:14px 0 10px">
    Your reading is ready</h1>
  <p style="color:#c8cbd9;line-height:1.6;font-size:15px">
    Thank you. Your five-minute voice reading with Master Haneul is waiting — enter your birth
    details, then speak. A written report follows the call.</p>
  <p style="margin:26px 0">
    <a href="{link}" style="display:inline-block;background:#e8c88a;color:#141728;text-decoration:none;
    padding:13px 22px;border-radius:999px;font-weight:600">Begin my reading</a></p>
  <p style="color:#8a90a8;font-size:12px;line-height:1.6">This link works once. If the button does
  not open, paste this address into your browser:<br>{link}</p>
  {lost_html}
  <p style="color:#6f7590;font-size:11px;margin-top:22px">For guidance and reflection only. Not
  medical, legal, financial or professional advice.</p>
</div></body></html>"""
    return subject, text, html


def retrieve_email(links: Iterable[tuple[str, str]], brand: str = "",
                   masked_email: str = "") -> tuple[str, str, str]:
    """A `/retrieve` request: the link(s) for the paying address, sent to that address."""
    brand = brand or _cfg()["brand"]
    rows = [(label, url) for label, url in links if url]
    subject = f"Your {brand} link"
    lines = [f"You asked {brand} to resend the link for your purchase"
             + (f" ({masked_email})" if masked_email else "") + ".", ""]
    for label, url in rows:
        lines += [f"{label}: {url}"]
    lines += ["", "A reading link works once. If it has already been used, this email will say so "
                  "when you open it.", ""]
    body = "".join(
        f'<p style="margin:0 0 6px;color:#8a90a8;font-size:12px">{label}</p>'
        f'<p style="margin:0 0 16px;word-break:break-all"><a href="{url}" style="color:#e8c88a">'
        f'{url}</a></p>'
        for label, url in rows
    )
    intro = ("You asked us to resend the link for your purchase"
             + (f" ({masked_email})" if masked_email else "") + ".")
    return subject, "\n".join(lines), _shell(brand, "K·SAJU · KOREAN FORTUNE & DESTINY",
                                             "Your link", intro, body,
                                             "For guidance and reflection only.")


def talisman_email(link: str, brand: str = "", retrieve_url: str = "",
                   couple: bool = False) -> tuple[str, str, str]:
    """The private page where a $3.99 (or $7.99 couple) buyer makes their charm.

    There is no reading to start and nothing to spend: the link opens the page
    where the buyer enters a birth date and one wish, and the 2027 부적 is drawn
    from that chart on the spot, ready to save to a phone. The couple set asks for
    two sets of details and hands over two charms sealed with one shared wish.
    The link keeps working, so the mail says to keep it.
    """
    brand = brand or _cfg()["brand"]
    if couple:
        return _couple_talisman_email(link, brand, retrieve_url)
    subject = f"Your 2027 {brand} talisman — one step left"
    lost = (f"\nKeep this email. If you lose the page, open {retrieve_url} and enter the "
            f"email address you paid with.\n" if retrieve_url else "")
    text = (
        f"Thank you for your {brand} talisman.\n\n"
        f"Open your private page and enter your birth date, birth time (or \"unknown\"), "
        f"gender and the one wish you want carried into 2027:\n{link}\n\n"
        "Your talisman (bujeok) is drawn from that chart — your day master in the red seal, the "
        "2027 month you breathe again beneath it, one warm line for the year — and your one-page "
        "2027 summary sits beside it. Save the PNG (1080 x 1920, cut 9:16) to your lock screen.\n"
        "Nothing on it identifies you: no birth date, no hour, no name.\n"
        "Only yours — one sheet, one chart, and no second copy of it anywhere — made to turn "
        "2027's heavy weather aside and draw clear luck your way.\n"
        f"{lost}\n"
        "For guidance and reflection only — not medical, legal or financial advice.\n"
    )
    lost_html = (f'<p style="color:#8a90a8;font-size:12px;line-height:1.6">Lost the page? Go to '
                 f'<a href="{retrieve_url}" style="color:#e8c88a">{retrieve_url}</a> and enter the '
                 f'email address you paid with.</p>' if retrieve_url else "")
    body = f"""<p style="margin:26px 0">
    <a href="{link}" style="display:inline-block;background:#e8c88a;color:#141728;text-decoration:none;
    padding:13px 22px;border-radius:999px;font-weight:600">Make my 2027 talisman</a></p>
  <p style="color:#c8cbd9;line-height:1.7;font-size:14px">On the page: your birth date, birth time
  (or "unknown"), gender and the one wish you want carried into 2027. Your 부적 is drawn from that
  chart — your day master in the red seal, the 2027 month you breathe again beneath it, one warm line
  for the year — with a one-page 2027 summary beside it. Save the PNG (1080 x 1920, cut 9:16) to your
  lock screen. Nothing on it identifies you: no birth date, no hour, no name.<br>
  Only yours — one sheet, one chart, and no second copy of it anywhere — made to turn 2027's heavy
  weather aside and draw clear luck your way.</p>
  <p style="color:#8a90a8;font-size:12px;line-height:1.6">This page keeps working — keep this email.
  If the button does not open, paste this address into your browser:<br>{link}</p>
  {lost_html}"""
    html = _shell(brand, "K·SAJU · KOREAN FORTUNE & DESTINY",
                  "One step left for your talisman",
                  "Thank you — your 2027 talisman (bujeok) is made from your own chart, and it takes one minute to ask "
                  "for it.", body, "For guidance and reflection only. Not medical, legal or financial advice.")
    return subject, text, html


def _couple_talisman_email(link: str, brand: str, retrieve_url: str) -> tuple[str, str, str]:
    """The couple set's mail: two charts, two charms, one shared wish."""
    subject = f"Your two 2027 {brand} talismans — one step left"
    lost = (f"\nKeep this email. If you lose the page, open {retrieve_url} and enter the "
            f"email address you paid with.\n" if retrieve_url else "")
    text = (
        f"Thank you for the {brand} couple talisman set — two charms for the two of you.\n\n"
        f"Open your private page and enter both birth dates (and birth times, or \"unknown\"), "
        f"the calendar each one is written in, and the one wish you want carried into 2027 "
        f"for the two of you:\n{link}\n\n"
        "Two talismans (bujeok) are drawn from those two charts — one for each of you, each with its "
        "own day master in the red seal, the 2027 month you both breathe again written beneath "
        "it, and the same wish character pressed into both. Save each PNG (1080 x 1920, cut 9:16) "
        "to a lock screen.\n"
        "Nothing on either picture identifies you: no birth date, no hour, no name.\n"
        f"{lost}\n"
        "For guidance and reflection only — not medical, legal or financial advice.\n"
    )
    lost_html = (f'<p style="color:#8a90a8;font-size:12px;line-height:1.6">Lost the page? Go to '
                 f'<a href="{retrieve_url}" style="color:#e8c88a">{retrieve_url}</a> and enter the '
                 f'email address you paid with.</p>' if retrieve_url else "")
    body = f"""<p style="margin:26px 0">
    <a href="{link}" style="display:inline-block;background:#e8c88a;color:#141728;text-decoration:none;
    padding:13px 22px;border-radius:999px;font-weight:600">Make our two talismans</a></p>
  <p style="color:#c8cbd9;line-height:1.7;font-size:14px">On the page: both birth dates, the
  calendar each one is written in, the birth times (or \"unknown\"), and the one wish you want
  carried into 2027 for the two of you. Two talismans (bujeok) are drawn from those two charts — one for each
  of you, each with its own day master in the red seal, the 2027 month you both breathe again
  written beneath it, and the same wish character pressed into both. Save each PNG
  (1080 x 1920, cut 9:16) to a lock screen.<br>
  Nothing on either picture identifies you: no birth date, no hour, no name.</p>
  <p style="color:#8a90a8;font-size:12px;line-height:1.6">This page keeps working — keep this email.
  If the button does not open, paste this address into your browser:<br>{link}</p>
  {lost_html}"""
    html = _shell(brand, "K·SAJU · KOREAN FORTUNE & DESTINY",
                  "One step left for your two talismans",
                  "Thank you — two charms will be cut from your two charts, and it takes a minute to "
                  "ask for them.", body,
                  "For guidance and reflection only. Not medical, legal or financial advice.")
    return subject, text, html


def _talisman_lines(talisman: dict | None) -> list[str]:
    """The charm, said in the mail the way it is drawn on the sheet."""
    made = talisman or {}
    glyph = made.get("glyph") or ""
    roman = made.get("roman") or ""
    breath = made.get("breath") or ""
    dates = made.get("breath_dates") or ""
    line = made.get("line") or ""
    said = []
    if glyph:
        said.append(f"Your day master {glyph} {roman} is pressed into its red seal, and the month "
                    f"you breathe again is written beneath it"
                    + (f": {breath}, {dates}." if breath and dates else "."))
    else:
        said.append("Your day master is pressed into its red seal, and the month you breathe again "
                    "is written beneath it.")
    if line:
        said.append(line)
    said.append("It is drawn at 1080 x 1920, cut 9:16 for a phone lock screen, made for this chart "
                "alone, and nothing on it identifies you.")
    return said


def _verdict_colour(verdict: str) -> str:
    return {"go": "#3f8f5f", "watch": "#c9a86a", "hold": "#a05a4c"}.get(verdict, "#c9a86a")


def _mail_section_html(body: str) -> str:
    """One section body as mail HTML: the four scan labels become small gold lines."""
    para_style = 'color:#d5d8e4;line-height:1.7;font-size:15px;margin:0 0 10px'

    def paras(text: str) -> str:
        return "".join(f'<p style="{para_style}">{part}</p>'
                       for part in str(text).split("\n\n") if part.strip())

    blocks = prompts.scan_blocks(body)
    if not any(block["key"] for block in blocks):
        return paras(body)
    out = []
    for block in blocks:
        if block["key"]:
            out.append(
                f'<div style="margin:12px 0 0"><div style="letter-spacing:.14em;font-size:10.5px;'
                f'font-weight:700;color:#c9a86a">{block["label"]}</div>{paras(block["text"])}</div>')
        else:
            out.append(paras(block["text"]))
    return "".join(out)


def _mail_calendar_html(calendar: dict) -> str:
    """The twelve months as mail HTML: energy bars, the table, the .ics line."""
    months = calendar.get("months") or []
    if not months:
        return ""
    cells = []
    for m in months:
        height = max(4, int(round(int(m["energy"]) * 56 / 100)))
        colour = _verdict_colour(m["verdict"])
        cells.append(
            f'<td align="center" valign="bottom" style="width:8.3%;padding:0 2px">'
            f'<div style="font-size:9px;color:#9aa0b4">{m["energy"]}</div>'
            f'<div style="height:{height}px;background:{colour};border-radius:3px 3px 0 0;'
            f'margin:0 auto;width:68%"></div>'
            f'<div style="font-size:9px;color:#c8cbd9;margin-top:3px">{m["animal"][:3]}</div></td>')
    bars = ('<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
            'style="margin:10px 0 4px"><tr>' + "".join(cells) + "</tr></table>")
    rows = []
    for m in months:
        colour = _verdict_colour(m["verdict"])
        rows.append(
            f'<tr><td style="padding:7px 6px;border-top:1px solid #2a3150;color:#e8c88a;'
            f'font-size:12px;vertical-align:top">{m["animal"]} {m["hanja"]}<br>'
            f'<span style="color:#9aa0b4;font-size:10px">{m["jeol_english"]}</span></td>'
            f'<td style="padding:7px 6px;border-top:1px solid #2a3150;color:#c8cbd9;'
            f'font-size:11.5px;vertical-align:top">{m["span"]}</td>'
            f'<td style="padding:7px 6px;border-top:1px solid #2a3150;color:#e6e8ef;'
            f'font-size:12px;text-align:center;vertical-align:top"><b>{m["energy"]}</b></td>'
            f'<td style="padding:7px 6px;border-top:1px solid #2a3150;text-align:center;'
            f'vertical-align:top"><span style="display:inline-block;padding:2px 7px;border-radius:999px;'
            f'background:{colour};color:#14161c;font-size:10.5px;font-weight:700">{m["verdict_label"]}</span></td>'
            f'<td style="padding:7px 6px;border-top:1px solid #2a3150;color:#d5d8e4;'
            f'font-size:11.5px;line-height:1.5;vertical-align:top">{m["do"]}</td>'
            f'<td style="padding:7px 6px;border-top:1px solid #2a3150;color:#d5d8e4;'
            f'font-size:11.5px;line-height:1.5;vertical-align:top">{m["easy_on"]}</td></tr>')
    table = ('<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
             'style="border-collapse:collapse;margin-top:8px">'
             '<tr><th align="left" style="padding:4px 6px;font-size:9.5px;letter-spacing:.12em;'
             'color:#c9a86a;font-weight:700">MONTH</th>'
             '<th align="left" style="padding:4px 6px;font-size:9.5px;letter-spacing:.12em;'
             'color:#c9a86a;font-weight:700">DATES</th>'
             '<th style="padding:4px 6px;font-size:9.5px;letter-spacing:.12em;color:#c9a86a;'
             'font-weight:700">ENERGY</th>'
             '<th style="padding:4px 6px;font-size:9.5px;letter-spacing:.12em;color:#c9a86a;'
             'font-weight:700">VERDICT</th>'
             '<th align="left" style="padding:4px 6px;font-size:9.5px;letter-spacing:.12em;'
             'color:#c9a86a;font-weight:700">DO</th>'
             '<th align="left" style="padding:4px 6px;font-size:9.5px;letter-spacing:.12em;'
             'color:#c9a86a;font-weight:700">GO EASY ON</th></tr>'
             + "".join(rows) + '</table>')
    return (f'<div style="margin:30px 0 0;padding-top:16px;border-top:1px solid #2a3150">'
            f'<div style="letter-spacing:.22em;font-size:10.5px;color:#c9a86a;font-weight:700">'
            f'2027, MONTH BY MONTH · GO · WATCH · HOLD</div>'
            f'<p style="color:#c8cbd9;line-height:1.6;font-size:13.5px;margin:6px 0 0">'
            f'Every solar month from Ipchun to Ipchun: a calculated 0–100 energy index, a verdict, '
            f'one line to do and one to go easy on.</p>{bars}{table}'
            f'<p style="color:#9aa0b4;line-height:1.6;font-size:11.5px;margin:10px 0 0">'
            f'{calendar.get("energy_rule", "")}</p></div>')


def _mail_receipt_html(receipt: dict) -> str:
    if not receipt:
        return ""
    keys = (("Receipt code", receipt.get("id")), ("Engine", receipt.get("engine")),
            ("Ipchun (立春)", receipt.get("ipchun")),
            ("Month terms (KST, to the minute)", "; ".join(receipt.get("month_terms") or [])),
            ("Four pillars", receipt.get("pillars")),
            ("Day master · season", receipt.get("day_master")),
            ("Korean lunar date", receipt.get("lunar")),
            ("True solar time", receipt.get("true_solar_time")))
    rows = "".join(f'<p style="margin:0 0 6px;color:#b9bdcb;font-size:11.5px;line-height:1.5">'
                    f'<b style="color:#c9a86a">{label}:</b> {value}</p>'
                    for label, value in keys if value)
    return (f'<div style="margin:26px 0 0;padding-top:14px;border-top:1px solid #2a3150">'
            f'<div style="letter-spacing:.22em;font-size:10.5px;color:#c9a86a;font-weight:700">'
            f'CALCULATION RECEIPT (계산 영수증)</div>'
            f'<p style="color:#9aa0b4;font-size:12px;line-height:1.5;margin:6px 0 10px">'
            f'{receipt.get("determinism", "")}</p>{rows}'
            f'<p style="margin:0 0 6px;color:#8f94a8;font-size:11px;line-height:1.5">'
            f'{receipt.get("energy_rule", "")}</p>'
            f'<p style="margin:0;color:#8f94a8;font-size:11px;line-height:1.5">'
            f'{receipt.get("ai_line", "")}</p></div>')


def report_email(chart: dict, report: dict, url: str, brand: str = "",
                 note: str = "", talisman: dict | None = None,
                 compatibility: dict | None = None,
                 calendar: dict | None = None, receipt: dict | None = None,
                 report_id: str = "") -> tuple[str, str, str]:
    """The written set in one mail: Part 1, Part 2, and the charm that is Part 3.

    A two-person reading adds its calculated compatibility section, between the
    written parts and the charm, so the pair is in the mail and not only on the page.
    A paid set also carries the ten-second card, the twelve calculated 2027 months with
    their energy index and .ics link, three follow-up questions and the calculation
    receipt — the same objects the report page renders.
    """
    brand = brand or _cfg()["brand"]
    subject = f"Your {brand} report — {report.get('headline', 'Four Pillars reading')}"
    parts = [part for part in (report.get("parts") or []) if part.get("sections")]
    compat = compatibility or report.get("compatibility") or {}
    charm_lines = _talisman_lines(talisman)
    paid_like = any(part.get("key") == "saju" for part in parts)
    if calendar is None and paid_like and chart:
        calendar = report_calendar.attach(report, chart)
    if not (calendar and calendar.get("months")):
        calendar = None
    if receipt is None and calendar:
        rid = report_id or (str(url or "").rstrip("/").rsplit("/", 1)[-1])
        receipt = report_calendar.receipt(chart, rid, calendar)
    followups = ((report.get("followups") or prompts.default_followups(chart, calendar))
                 if calendar else [])
    lines = [report.get("headline", ""), "", report.get("summary", ""), ""]
    if note:
        lines += [note, ""]
    if calendar:
        lines += ["YOUR 2027 IN TEN SECONDS", calendar.get("conclusion", "")]
        for turn in calendar.get("turning_points") or []:
            lines += [f"- {turn['label']} - {turn['date']}: {turn['title']} · {turn['detail']}"]
        lines += [f"- Do this first: {calendar['first_move']['line']}", ""]
    if parts:
        lines += ["Your reading is one set of three, and all of it is here: the five minutes written "
                  "down (Part 1), the full saju summary (Part 2), and your personal 2027 talisman "
                  "(bujeok) (Part 3).", ""]
    if parts:
        for part in parts:
            lines += [f"PART {part.get('number', '')} OF 3 - {str(part.get('title', '')).upper()}",
                      part.get("lede", ""), ""]
            for section in part.get("sections") or []:
                lines += [section["heading"].upper(), section["body"], ""]
    else:
        for section in report.get("sections", []):
            lines += [section["heading"].upper(), section["body"], ""]
    if calendar:
        lines += ["2027, MONTH BY MONTH - GO / WATCH / HOLD",
                  "| Month | Dates | Pillar | Ten god | Energy | Verdict | Do | Go easy on |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for m in calendar["months"]:
            lines.append(f"| {m['animal']} | {m['span']} | {m['hanja']} {m['jeol_english']} | "
                         f"{m['ten_god']} | {m['energy']}/100 | {m['verdict_label']} | {m['do']} | "
                         f"{m['easy_on']} |")
        lines += [f"Energy index: {calendar.get('energy_rule', '')}",
                  f"Add all twelve to your calendar (.ics): {url}.ics", ""]
    if followups:
        lines += ["THREE QUESTIONS TO BRING TO YOUR NEXT FIVE MINUTES"]
        lines += [f"{index}. {question}" for index, question in enumerate(followups, 1)]
        lines.append("")
    if compat:
        hook = compat.get("hook") or {}
        lines += ["COMPATIBILITY - THE TWO OF YOU", hook.get("day_line", ""),
                  hook.get("one_line", ""), ""]
        for section in compat.get("sections") or []:
            lines += [section["heading"].upper(), section["body"], ""]
    lines += ["PART 3 OF 3 - YOUR PERSONAL 2027 KOREAN TALISMAN (BUJEOK)", *charm_lines, "",
              f"Open the report page to keep it on your phone: {url}#talisman", ""]
    if receipt:
        lines += ["CALCULATION RECEIPT (계산 영수증)", receipt.get("determinism", ""),
                  f"Receipt code: {receipt.get('id', '')} · Engine: {receipt.get('engine', '')}",
                  f"Ipchun (立春): {receipt.get('ipchun', '')}",
                  f"Month terms (KST, to the minute): {'; '.join(receipt.get('month_terms') or [])}",
                  f"Four pillars: {receipt.get('pillars', '')}",
                  f"Day master · season: {receipt.get('day_master', '')}",
                  f"Korean lunar date: {receipt.get('lunar', '')}",
                  f"True solar time: {receipt.get('true_solar_time', '')}",
                  f"Energy index rule: {receipt.get('energy_rule', '')}",
                  receipt.get("ai_line", ""), ""]
    lines += [CONSOLATION, "", BRAND_LINE, KIND_LINE, "", consolation_letter(chart), "",
              f"Full report: {url}", "",
              "For guidance and reflection only — not medical, legal or financial advice."]
    text = "\n".join(lines)

    def part_html(part: dict) -> str:
        heads = "".join(
            f'<h2 style="font-family:Georgia,serif;font-weight:500;font-size:18px;color:#e8c88a;'
            f'margin:22px 0 8px">{section["heading"]}</h2>' + _mail_section_html(section["body"])
            for section in part.get("sections") or []
        )
        return (f'<div style="margin:30px 0 0;padding-top:16px;border-top:1px solid #2a3150">'
                f'<div style="letter-spacing:.22em;font-size:10.5px;color:#c9a86a;font-weight:700">'
                f'PART {part.get("number", "")} OF 3</div>'
                f'<h1 style="font-family:Georgia,serif;font-weight:500;font-size:23px;'
                f'margin:6px 0 6px">{part.get("title", "")}</h1>'
                f'<p style="color:#9aa0b4;line-height:1.6;font-size:13.5px;margin:0 0 4px">'
                f'{part.get("lede", "")}</p>{heads}</div>')

    body = ""
    if note:
        body += (f'<p style="color:#b9bdcb;line-height:1.6;font-size:14px;margin:0 0 10px;'
                 f'border-left:2px solid #e8c88a;padding-left:12px">{note}</p>')
    if calendar:
        turns = "".join(
            f'<div style="margin:0 0 8px"><div style="font-size:10px;letter-spacing:.14em;'
            f'color:#c9a86a;font-weight:700">{turn["label"].upper()} · {turn["date"]}</div>'
            f'<div style="color:#e6e8ef;font-size:13.5px;line-height:1.5">{turn["title"]} — '
            f'<span style="color:#b9bdcb">{turn["detail"]}</span></div></div>'
            for turn in calendar.get("turning_points") or [])
        badge = _verdict_colour(calendar.get("year_verdict", "watch"))
        body += (f'<div style="margin:18px 0 0;padding:16px;border:1px solid #6b5527;border-radius:12px;'
                 f'background:#1b1a17">'
                 f'<div style="letter-spacing:.2em;font-size:10.5px;color:#c9a86a;font-weight:700">'
                 f'YOUR 2027 IN TEN SECONDS</div>'
                 f'<p style="color:#f0ead9;font-family:Georgia,serif;font-size:16.5px;line-height:1.55;'
                 f'margin:8px 0 12px">{calendar.get("conclusion", "")} '
                 f'<span style="display:inline-block;padding:2px 8px;border-radius:999px;background:{badge};'
                 f'color:#14161c;font-size:11px;font-weight:700;vertical-align:middle">'
                 f'{calendar.get("year_verdict_label", "")} {calendar.get("year_score", "")}/100</span></p>'
                 f'{turns}'
                 f'<p style="color:#e6e8ef;line-height:1.6;font-size:13.5px;margin:8px 0 0">'
                 f'<b style="color:#c9a86a">Do this first:</b> {calendar["first_move"]["line"]}</p>'
                 f'</div>')
    if parts:
        body += ('<p style="color:#c8cbd9;line-height:1.6;font-size:14px">Your reading is one set of '
                 'three, and all of it is here: the five minutes written down, the full saju summary, '
                 'and your personal 2027 talisman (bujeok).</p>')
        body += "".join(part_html(part) for part in parts)
    else:
        body += "".join(
            f'<h2 style="font-family:Georgia,serif;font-weight:500;font-size:18px;color:#e8c88a;'
            f'margin:24px 0 8px">{section["heading"]}</h2>'
            f'<p style="color:#d5d8e4;line-height:1.7;font-size:15px;margin:0">{section["body"]}</p>'
            for section in report.get("sections", [])
        )
    if calendar:
        body += _mail_calendar_html(calendar)
    if followups:
        items = "".join(
            f'<li style="margin:0 0 8px;color:#e6e8ef;line-height:1.55;font-size:14px">{question}</li>'
            for question in followups)
        body += (f'<div style="margin:26px 0 0;padding:16px;border:1px solid #2a3150;border-radius:12px;'
                 f'background:#14161c">'
                 f'<div style="letter-spacing:.18em;font-size:10.5px;color:#c9a86a;font-weight:700">'
                 f'THREE QUESTIONS TO BRING TO YOUR NEXT FIVE MINUTES</div>'
                 f'<ol style="margin:10px 0 0;padding-left:20px">{items}</ol>'
                 f'<p style="color:#9aa0b4;font-size:12px;line-height:1.5;margin:6px 0 0">'
                 f'Ask them in your live five minutes, or come back for five more: '
                 f'<a href="{url}" style="color:#e8c88a">{url}</a></p></div>')
    charm = "".join(f'<p style="color:#e6e8ef;line-height:1.7;font-size:14px;margin:0 0 8px">{para}</p>'
                    for para in charm_lines)
    if compat:
        hook = compat.get("hook") or {}
        compat_html = "".join(
            f'<h2 style="font-family:Georgia,serif;font-weight:500;font-size:18px;color:#e8c88a;'
            f'margin:20px 0 8px">{section["heading"]}</h2>' + _mail_section_html(section["body"])
            for section in compat.get("sections") or []
        )
        body += (f'<div style="margin:30px 0 0;padding-top:16px;border-top:1px solid #2a3150">'
                 f'<div style="letter-spacing:.22em;font-size:10.5px;color:#c9a86a;font-weight:700">'
                 f'COMPATIBILITY</div>'
                 f'<h1 style="font-family:Georgia,serif;font-weight:500;font-size:23px;margin:6px 0 6px">'
                 f'The two of you</h1>'
                 f'<p style="color:#d5d8e4;line-height:1.7;font-size:15px;margin:0 0 10px">'
                 f'{hook.get("day_line", "")}</p>'
                 f'<p style="color:#d5d8e4;line-height:1.7;font-size:15px;margin:0 0 10px">'
                 f'{hook.get("one_line", "")}</p>{compat_html}</div>')
    body += (f'<div style="margin:30px 0 0;padding:18px;border:1px solid #6b5527;border-radius:12px;'
             f'background:linear-gradient(180deg,#201a11,#151a2b)">'
             f'<div style="letter-spacing:.22em;font-size:10.5px;color:#c9a86a;font-weight:700">'
             f'PART 3 OF 3</div>'
             f'<h1 style="font-family:Georgia,serif;font-weight:500;font-size:23px;margin:6px 0 8px">'
             f'Your Personal 2027 Korean Talisman (bujeok)</h1>{charm}'
             f'<p style="margin:14px 0 0"><a href="{url}#talisman" style="display:inline-block;'
             f'background:#e8c88a;color:#141728;text-decoration:none;padding:11px 18px;'
             f'border-radius:999px;font-weight:600;font-size:14px">Open my talisman and save it</a></p>'
             f'</div>')
    # The report is consolation before it is information: the email ends on the
    # warm word, not on the link.
    body += (f'<p style="margin:26px 0 0;padding:14px 16px;border-left:2px solid #e8c88a;'
             f'background:#191b22;color:#e6e8ef;line-height:1.7;font-size:15px">'
             f'{CONSOLATION}</p>')
    body += (f'<p style="margin:10px 0 0;color:#e8c88a;font-family:Georgia,serif;font-size:14px">'
             f'{BRAND_LINE}</p>')
    body += (f'<p style="margin:10px 0 0;color:#9aa0b4;line-height:1.6;font-size:13px">{KIND_LINE}</p>')
    letter = "".join(f'<p style="margin:0 0 10px">{para}</p>' if para.strip()
                     else "" for para in consolation_letter(chart).split("\n\n"))
    body += (f'<div style="margin:26px 0 0;padding:18px;border:1px solid #2a2d38;border-radius:12px;'
             f'background:#14161c;color:#e6e8ef;line-height:1.75;font-size:15px">{letter}</div>')
    if receipt:
        body += _mail_receipt_html(receipt)
    body += (f'<p style="margin:28px 0 0"><a href="{url}" style="color:#e8c88a">'
             f'Open the full report with your chart and transcript →</a></p>')
    html = _shell(brand, "K·SAJU · KOREAN FORTUNE & DESTINY", report.get("headline", ""),
                  report.get("summary", ""), body,
                  "For guidance and reflection only. Not medical, legal, financial or "
                  "professional advice.")
    return subject, text, html
