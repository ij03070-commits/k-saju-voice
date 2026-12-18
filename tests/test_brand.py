"""One name for the service, on every screen and in every mail.

The mark is `K·SAJU` and the name in prose is `K-Saju`, with the subtitle
*Korean Fortune & Destiny* where there is room for it. The old `K-Fortune`
spelling reached the header of every page, the footer of the report, the mail
letterhead and the charm's own label, so a visitor met two names for one
service.

What must NOT change with the name are the addresses registered under it: the
Render host, the Gmail mailbox and the social handles were created as
`kfortune.*` and are printed in links that already live out in the world.
Renaming those is a migration of its own, not a label change — so this file
pins both halves: the new name on the pages, the old addresses untouched.
"""

from __future__ import annotations

from pathlib import Path

import notify


def flat(text: str) -> str:
    return " ".join(text.split())


PAGES = ("/", "/terms", "/privacy", "/retrieve", "/start?token=not-a-real-token")


def test_no_page_shows_the_old_name(client):
    for path in PAGES:
        body = client.get(path).text
        assert "K-Fortune" not in body, path
        assert "K-FORTUNE" not in body, path
        assert "K·FORTUNE" not in body, path


def test_the_pages_carry_the_wordmark_the_name_and_the_subtitle(client):
    home = flat(client.get("/").text)
    assert "K·SAJU" in home
    assert "K-Saju" in home
    assert "Korean Fortune & Destiny" in home or "Korean Fortune &amp; Destiny" in home
    # The title is the first thing a search result shows: one name, no duplicate,
    # and the words an English speaker actually types when they look for it.
    title = home[home.index("<title>"):home.index("</title>")]
    assert title.startswith("<title>K-Saju — "), title
    assert "K-Saju — K-Saju" not in title
    for word in ("Saju", "BaZi", "Four Pillars", "2027", "Free"):
        assert word in title, word
    assert "Authentic K-Saju, and a warm friend" not in home
    # The brand is the name now, so a template that appends "K-Saju" to it
    # would print the name twice in one line.
    assert "K-Saju · K-Saju" not in home and "K-Saju — 2027 Fire Goat (丁未) K-Saju" not in home

    for path in ("/terms", "/privacy", "/retrieve"):
        body = client.get(path).text
        assert "K·SAJU" in body, path
        assert "Korean Fortune &" in body, path


def test_the_search_metadata_names_what_english_readers_search_for(client):
    """BaZi and Four Pillars are the words the visitors arrive with; the page says them."""
    home = client.get("/").text
    description = next(line for line in home.splitlines()
                       if '<meta name="description"' in line)
    for word in ("BaZi", "Four Pillars", "2027", "Free", "Korean Saju"):
        assert word in description, word
    # And the same words are visible: under the first screen, and in the FAQ.
    assert "Korean Saju" in home and "(BaZi" in home
    assert "Is Korean Saju the same as BaZi (Four Pillars)?" in home
    # The structured data is on the page and is valid JSON.
    import json
    import re
    block = re.search(r'<script type="application/ld\+json">(.*?)</script>', home, re.S)
    assert block is not None
    graph = json.loads(block.group(1))["@graph"]
    assert {node["@type"] for node in graph} == {"WebSite", "FAQPage"}


def test_the_pages_still_send_people_to_the_registered_addresses(client):
    """The registered address is the custom domain — the onrender host is a 301 now.

    The page named the Render host until the domain was connected (2026-12-13);
    since then the canonical, the structured data and every share card carry
    https://ksajuvoice.com/, and the old host only ever answers with a redirect.
    """
    home = client.get("/").text
    assert 'rel="canonical" href="https://ksajuvoice.com/"' in home
    assert "k-saju-voice.onrender.com" not in home
    # The mailbox and the handles are the accounts created under the old name.
    assert "kfortune.voice@gmail.com" in home or "kfortune_voice" in home


def test_every_mail_is_signed_with_the_new_name():
    subject, text, html = notify.access_email(
        "https://example.test/start?token=abc", "", "https://example.test/retrieve")
    assert subject == "Your K-Saju reading is ready"
    assert "K-Saju" in text
    for body in (text, html):
        assert "K-Fortune" not in body and "K·FORTUNE" not in body and "K-FORTUNE" not in body
    # The letterhead: the wordmark and the subtitle, on every mail.
    assert "K·SAJU · KOREAN FORTUNE" in html

    subject, text, html = notify.retrieve_email(
        [("Open your reading", "https://example.test/start?token=abc")], "", "bu***@example.com")
    assert "K-Saju" in subject and "K·SAJU" in html and "K-FORTUNE" not in html

    subject, text, html = notify.report_email(
        {}, {"headline": "Quiet steel", "summary": "A chart of quiet steel", "sections": []},
        "https://example.test/report/abc", "")
    assert "K-Saju" in subject and notify.BRAND_LINE in text and notify.BRAND_LINE in html
    assert "K-Fortune" not in text + html


def test_the_charm_is_labelled_with_the_new_name(birth_payload):
    import saju
    import talisman

    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload)))
    charm = talisman.build_talisman(chart)
    assert charm["eyebrow"] == "K·SAJU"


def test_the_charm_saves_under_the_new_name():
    """The file name on the bought charm is read by the buyer, in their camera roll."""
    script = (Path(__file__).resolve().parent.parent / "static/talisman.js").read_text(encoding="utf-8")
    assert '"k-saju-" + year' in script
    assert "k-fortune-" not in script
