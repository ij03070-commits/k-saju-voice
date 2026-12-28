"""The guide pages a BaZi search opens.

Fourteen pages, one job: a visitor who typed "bazi calculator", "bazi
compatibility" or "2027 fire goat" into Google lands on the answer they asked
for — in English, free, with the chart one press away — instead of on a front
door written for someone who already knows the service. These tests pin the
things that make the pages worth indexing and safe to publish:

* every page is served at its own address, with one title, one description, a
  canonical URL and exactly one H1;
* the sitemap names all fourteen, so a crawler does not have to find them;
* the numbers a page prints are the engine's numbers (a day master's 2027 ten
  god, a month's solar-term date), so a guide can never disagree with the chart;
* the house rules hold: no "1-minute free" promise, no link that spends a free
  demo minute, and not one word of the owner's own life;
* the 2027 lock stays shut: the pages describe the year, never a person's own
  month.
"""

from __future__ import annotations

import json
import re

import pytest

import saju

DAY_SLUGS = ["jia-wood", "yi-wood", "bing-fire", "ding-fire", "wu-earth",
             "ji-earth", "geng-metal", "xin-metal", "ren-water", "gui-water"]
HUB_PATHS = ["/bazi-calculator", "/bazi-compatibility", "/2027-fire-goat-bazi", "/day-master"]
ALL_PATHS = HUB_PATHS + [f"/day-master/{slug}" for slug in DAY_SLUGS]

# Nothing of the owner's own life may reach a public page.
PERSONAL = ["이광현", "광현", "leegwanghyeon", "5247-2592", "김인정", "승찬", "하윤",
            "가평", "Gapyeong", "가일리", "SK브로드밴드", "SK Broadband", "ij0307",
            "어비계곡", "꿈동산", "eobi", "1973-03-15"]


def page_body(client, path: str) -> str:
    response = client.get(path)
    assert response.status_code == 200, path
    return response.text


def meta(body: str, name: str) -> str:
    match = re.search(rf'<meta name="{name}" content="(.*?)">', body)
    assert match, name
    return match.group(1)


def jsonld(body: str) -> dict:
    block = re.search(r'<script type="application/ld\+json">(.*?)</script>', body, re.S)
    assert block, "no structured data"
    return json.loads(block.group(1))


# ---------------------------------------------------------------------------
# Served, titled, canonical
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ALL_PATHS)
def test_every_guide_is_a_page_of_its_own(client, path):
    body = page_body(client, path)
    title = re.search(r"<title>(.*?)</title>", body, re.S).group(1).strip()
    assert len(title) <= 90, (path, len(title))
    description = meta(body, "description")
    assert 80 <= len(description) <= 170, (path, len(description))
    assert f'<link rel="canonical" href="http://testserver{path}">' in body \
        or f'<link rel="canonical" href="https://example.test{path}">' in body, path
    assert body.count("<h1") == 1, path
    # The words a search brought them for are on the page, not only in the title.
    assert "BaZi" in body or "bazi" in body, path
    # The free chart is always one press away, and the price is the real one.
    # (Guide pages open the one-field /bazi-calculator; the tool pages keep
    # the full home-page chart card as their "prefer the full page" offer.)
    assert ('href="/bazi-calculator"' in body or 'href="/#chart"' in body
            or 'href="/?mode=couple#chart"' in body), path
    assert "$4.99" in body, path


def test_the_calculator_page_says_what_the_brief_asked_it_to_say(client):
    body = client.get("/bazi-calculator").text
    assert ("Free BaZi Calculator (Four Pillars of Destiny) — Aligned with the "
            "KASI Almanac") in body
    # The almanac is aligned with, not certified by us: KASI has verified nothing.
    assert "Verified by" not in body and "KASI-verified" not in body
    for word in ("Four Pillars", "Ten Gods", "10-year luck", "KASI", "English"):
        assert word in body, word


def test_the_2027_page_answers_the_year_question(client):
    body = client.get("/2027-fire-goat-bazi").text
    assert "2027 Fire Goat (丁未) BaZi Forecast — Month-by-Month Turning Points" in body
    assert "4 February 2027" in body          # when the saju year turns
    assert "丁未" in body and "丙午" in body  # this year and the one before it


def test_an_unknown_day_master_is_a_404(client):
    assert client.get("/day-master/not-a-stem").status_code == 404
    # A trailing slash is the hub, by redirect, rather than a guide named "".
    assert client.get("/day-master/", follow_redirects=False).status_code == 307


# ---------------------------------------------------------------------------
# The sitemap walks all fourteen
# ---------------------------------------------------------------------------

def test_the_sitemap_lists_every_guide_page(client, app_module):
    from xml.etree import ElementTree

    root = ElementTree.fromstring(client.get("/sitemap.xml").text)
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    entries = {url.find(f"{ns}loc").text: url for url in root.findall(f"{ns}url")}
    for path in ALL_PATHS:
        loc = f"{app_module.SITE_URL}{path}"
        assert loc in entries, path
        priority = entries[loc].find(f"{ns}priority").text
        assert priority in ("0.6", "0.8", "0.9"), (path, priority)
    # The hubs outrank the single day-master guides: they are the doors.
    def priority(path: str) -> str:
        return entries[f"{app_module.SITE_URL}{path}"].find(f"{ns}priority").text
    assert priority("/bazi-calculator") > priority("/day-master/jia-wood")


# ---------------------------------------------------------------------------
# The numbers are the engine's numbers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("slug", DAY_SLUGS)
def test_each_day_master_page_names_the_ten_god_the_engine_calculates(client, slug):
    master = next(m for m in __import__("seo_pages").DAY_MASTERS if m["slug"] == slug)
    body = client.get(f"/day-master/{slug}").text
    year_god, year_korean = saju.ten_god(master["stem"], "丁")
    branch_god, branch_korean = saju.ten_god(master["stem"], "己")
    assert year_god in body and year_korean in body, slug
    assert branch_god in body and branch_korean in body, slug
    assert saju.TEN_GOD_HANJA[year_korean] in body, slug
    assert saju.TEN_GOD_HANJA[branch_korean] in body, slug


def test_the_2027_page_prints_the_months_the_engine_places(client):
    body = client.get("/2027-fire-goat-bazi").text
    months = saju.sewoon_months(2027)
    assert len(months) == 12
    for month in months:
        assert month["hanja"] in body, month["hanja"]
        assert month["animal"] in body, month["hanja"]
    # The exact day each month opens, as the engine places it.
    assert f"{int(months[0]['starts'][8:])} Feb" in body
    assert "丁未" in body


def test_the_hub_names_all_ten_and_each_guide_names_its_nine_siblings(client):
    hub = client.get("/day-master").text
    for slug in DAY_SLUGS:
        assert f'href="/day-master/{slug}"' in hub, slug
    for slug in DAY_SLUGS:
        body = client.get(f"/day-master/{slug}").text
        for other in DAY_SLUGS:
            if other == slug:
                continue
            assert f'href="/day-master/{other}"' in body, (slug, other)
        assert 'href="/day-master"' in body       # back to the hub
        assert 'href="/bazi-calculator"' in body  # and to the free chart page


# ---------------------------------------------------------------------------
# House rules
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ALL_PATHS)
def test_no_guide_offers_a_free_minute_or_the_demo_room(client, path):
    body = client.get(path).text.lower()
    for phrase in ("1-minute", "1 minute", "1-min", "one-minute", "one minute",
                   "free minute", "free trial", "/demo"):
        assert phrase not in body, (path, phrase)


@pytest.mark.parametrize("path", ALL_PATHS)
def test_no_guide_carries_the_owners_own_life(client, path):
    body = client.get(path).text
    hits = [word for word in PERSONAL if word.lower() in body.lower()]
    assert not hits, (path, hits)


@pytest.mark.parametrize("path", ALL_PATHS)
def test_every_guide_carries_valid_structured_data(client, path):
    graph = jsonld(client.get(path).text)["@graph"]
    kinds = {node["@type"] for node in graph}
    assert "WebPage" in kinds and "BreadcrumbList" in kinds, path
    assert "FAQPage" in kinds, path
    for node in graph:
        if node["@type"] == "FAQPage":
            assert len(node["mainEntity"]) >= 3, path
            for question in node["mainEntity"]:
                assert question["name"] and question["acceptedAnswer"]["text"], path


@pytest.mark.parametrize("path", ALL_PATHS)
def test_every_guide_carries_the_in_your_language_line(client, path):
    """A visitor from a Quora or search answer sees the multilingual reading first."""
    body = page_body(client, path)
    assert 'class="seo-lang"' in body, path
    assert "In your language" in body, path
    assert "English, Español, Português, Français, Türkçe, Bahasa Indonesia" in body, path
    # The line sits under the guide's lead, before the chart tool on the two tool pages.
    if 'class="guide-tool"' in body:
        assert body.index('class="seo-lang"') < body.index('class="guide-tool"'), path


@pytest.mark.parametrize("path", ALL_PATHS)
def test_no_guide_says_the_reading_is_english_only(client, path):
    """The site copy says 'in your language', never 'read in English' alone."""
    body = page_body(client, path)
    for old in ("Free, in English", "out loud, in English", "read aloud in English",
                "read in English", "in English, no signup", "in English.</p>",
                "in plain English"):
        assert old not in body, (path, old)
    # "in English" survives only in the multilingual list (English, Español, ...):
    # the guide's own line and the checkout guide's "In your language" item.
    rest = re.sub(r'<p class="seo-lang">.*?</p>', "", body, flags=re.S)
    rest = re.sub(r'<li class="cg-item">.*?</li>', "", rest, flags=re.S)
    assert not re.search(r"\bin English\b", rest, re.I), path


@pytest.mark.parametrize("path", ALL_PATHS)
def test_the_guides_keep_the_personal_2027_month_sealed(client, path):
    """The year is public; the month a person breathes in is what is sold."""
    body = client.get(path).text
    assert "sealed" in body or "open" in body, path
    # No page hands out a personal month window or a date range as "yours".
    assert not re.search(r"your (best|worst|lucky) month", body, re.I), path


def test_the_landing_page_points_a_crawler_at_the_guides(client):
    home = client.get("/").text
    assert 'href="/bazi-calculator"' in home
    assert 'href="/day-master"' in home
    # The first screen is untouched by the guides: still one H1, now the verdict.
    assert "Your 2027 has two turning-point months" in home


def test_the_compatibility_page_sends_the_couple_to_the_pair_chart(client):
    body = client.get("/bazi-compatibility").text
    assert 'href="/?mode=couple#chart"' in body
    # The landing page answers that link by choosing the pair before a date is typed.
    script = client.get("/static/landing.js").text
    assert 'get("mode") === "couple"' in script
