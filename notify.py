"""Email delivery: SMTP, an HTTPS webhook (Google Apps Script), or off."""

from __future__ import annotations

import asyncio
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

import httpx

log = logging.getLogger("ksaju.mail")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "") or SMTP_USER
EMAIL_WEBHOOK_URL = os.getenv("EMAIL_WEBHOOK_URL", "")
EMAIL_WEBHOOK_SECRET = os.getenv("EMAIL_WEBHOOK_SECRET", "")
BRAND = os.getenv("BRAND_NAME", "K-Fortune")


def mode() -> str:
    if EMAIL_WEBHOOK_URL and EMAIL_WEBHOOK_SECRET:
        return "webhook"
    if SMTP_HOST and SMTP_USER and SMTP_PASSWORD:
        return "smtp"
    return "off"


def _smtp_send(to: str, subject: str, text: str, html: str) -> None:
    _, from_addr = parseaddr(EMAIL_FROM or SMTP_USER)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((BRAND, from_addr or SMTP_USER))
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    if SMTP_PORT == 465:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=25,
                              context=ssl.create_default_context()) as server:
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=25) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)


async def send(to: str, subject: str, text: str, html: str) -> str:
    """Send an email and return a short human-readable status."""
    if not to:
        return "no recipient"
    kind = mode()
    if kind == "off":
        log.warning("Email not configured — message '%s' was not sent.", subject)
        return "not configured"
    if kind == "webhook":
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                resp = await client.post(EMAIL_WEBHOOK_URL, json={
                    "secret": EMAIL_WEBHOOK_SECRET, "to": to,
                    "subject": subject, "text": text, "html": html,
                })
            if resp.status_code >= 400:
                raise RuntimeError(f"webhook {resp.status_code}: {resp.text[:160]}")
            return "sent (webhook)"
        except Exception as exc:
            log.error("Email webhook failed: %s", exc)
            return f"failed: {exc}"
    try:
        await asyncio.to_thread(_smtp_send, to, subject, text, html)
        return "sent"
    except Exception as exc:
        log.error("SMTP send failed: %s", exc)
        return f"failed: {exc}"


def access_email(link: str, brand: str = BRAND) -> tuple[str, str, str]:
    subject = f"Your {brand} saju reading is ready"
    text = (
        f"Thank you for your {brand} reading.\n\n"
        f"Open your private session here (the link works once):\n{link}\n\n"
        "You will enter your birth date, time and place, then speak with Master Haneul "
        "for five minutes. A written report follows.\n\n"
        "For guidance and reflection only — not medical, legal or financial advice.\n"
    )
    html = f"""<!doctype html><html><body style="margin:0;padding:24px;background:#0f1220;
font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:#f3ead6">
<div style="max-width:560px;margin:0 auto;background:#151a2b;border:1px solid #2a3150;border-radius:14px;padding:28px">
  <div style="letter-spacing:.28em;font-size:11px;color:#e8c88a">K-FORTUNE · KOREAN SAJU</div>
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
  <p style="color:#6f7590;font-size:11px;margin-top:22px">For guidance and reflection only. Not
  medical, legal, financial or professional advice.</p>
</div></body></html>"""
    return subject, text, html


def report_email(chart: dict, report: dict, url: str, brand: str = BRAND) -> tuple[str, str, str]:
    subject = f"Your {brand} saju report — {report.get('headline', 'Four Pillars reading')}"
    lines = [report.get("headline", ""), "", report.get("summary", ""), ""]
    for section in report.get("sections", []):
        lines += [section["heading"].upper(), section["body"], ""]
    lines += [f"Full report: {url}", "",
              "For guidance and reflection only — not medical, legal or financial advice."]
    text = "\n".join(lines)
    body = "".join(
        f'<h2 style="font-family:Georgia,serif;font-weight:500;font-size:18px;color:#e8c88a;'
        f'margin:24px 0 8px">{section["heading"]}</h2>'
        f'<p style="color:#d5d8e4;line-height:1.7;font-size:15px;margin:0">{section["body"]}</p>'
        for section in report.get("sections", [])
    )
    html = f"""<!doctype html><html><body style="margin:0;padding:24px;background:#0f1220;
font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif">
<div style="max-width:600px;margin:0 auto;background:#151a2b;border:1px solid #2a3150;border-radius:14px;padding:30px">
  <div style="letter-spacing:.28em;font-size:11px;color:#e8c88a">K-FORTUNE · KOREAN SAJU</div>
  <h1 style="font-family:Georgia,serif;font-weight:500;font-size:26px;color:#f3ead6;margin:14px 0 8px">
    {report.get('headline','')}</h1>
  <p style="color:#c8cbd9;line-height:1.6;font-size:15px">{report.get('summary','')}</p>
  {body}
  <p style="margin:28px 0 0"><a href="{url}" style="color:#e8c88a">Open the full report with your
  chart and transcript →</a></p>
  <p style="color:#6f7590;font-size:11px;margin-top:24px">For guidance and reflection only. Not
  medical, legal, financial or professional advice.</p>
</div></body></html>"""
    return subject, text, html
