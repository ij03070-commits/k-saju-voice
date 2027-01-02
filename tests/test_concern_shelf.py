"""The concern shelf: four questions a visitor arrives with, one tap each.

A Quora reader lands on K-Saju with "will they come back?" or "is 2027 my
year?" — not with a wish to fill in a calculator. Four cards sit above the
home form and above the two guide tools, each linking to the one-field chart
with that reading focus already selected (`?concern=…`). The value anchor stays
under the gold button, the free sample and the 60-second chat stay where they
were, and no competitor name appears in the public UI.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CARDS = [
    ("Love &amp; Ex Timing", "Will they come back? See your 2027 love window",
     "/bazi-compatibility?concern=love&amp;card=ex#guideTool"),
    ("2027 Go / Watch / Hold", "Which months to push, wait out, or protect",
     "/bazi-calculator?concern=new_year#guideTool"),
    ("Marriage &amp; Compatibility", "Read two charts side by side — free preview",
     "/bazi-compatibility?concern=love&amp;card=marriage#guideTool"),
    ("Career &amp; Wealth Turn", "Where effort pays off and where money leaks",
     "/bazi-calculator?concern=wealth#guideTool"),
]
ANCHOR = ("No $30–$60 report walls · no forced signup · no subscription — "
          "$4.99 one-time (7-day money-back guarantee)")
FORBIDDEN = ("final sale", "no refunds", "was $7.99", "launch special",
             "1분 무료 체험", "1-minute free", "guaranteed accuracy")
COMPETITORS = ("용용사주", "themyeong", "k-mudang", "kmudang")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def shelf_of(body: str) -> str:
    start = body.index('class="concern-shelf')
    return body[start:body.index("</section>", start)]


def test_both_tool_pages_carry_the_four_concern_cards(client):
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        shelf = shelf_of(body)
        assert shelf.count('class="concern-card"') == 4, path
        assert 'aria-labelledby="concernShelfTitle"' in shelf, path
        for title, line, href in CARDS:
            assert title in shelf, (path, title)
            assert line in shelf, (path, line)
            assert f'href="{href}"' in shelf, (path, href)
        # The cards carry the four concerns as data for the active outline.
        for concern in ("love", "new_year", "wealth"):
            assert f'data-concern-card="{concern}"' in shelf, (path, concern)


def test_the_home_carries_the_same_four_questions_as_focus_chips(client):
    """2027-01-02 UX funnel P1: on the home first screen the four questions are
    32–34px chips under the sample row. A chip sets the reading's focus in
    place (landing.js) — a button, never a link that unloads the page."""
    body = client.get("/").text
    assert 'class="concern-shelf' not in body
    at = body.index('class="hook-chips"')
    chips = body[at:body.index("</div>", at)]
    assert chips.count('class="hook-chip"') == 4
    for concern in ("love", "new_year", "career"):
        assert f'data-hook-concern="{concern}"' in chips
    for label in ("Love &amp; Ex", "2027 Go / Watch / Hold", "Marriage", "Career &amp; Wealth"):
        assert label in chips, label
    assert "<a " not in chips and "href=" not in chips
    form = body[body.index('id="hookForm"'):body.index("</form>", body.index('id="hookForm"'))]
    assert (form.index('id="hookCta"') < form.index('class="hook-sample-row"')
            < form.index('class="hook-chips"') < form.index('class="hook-price hook-value-anchor"'))


def test_the_shelf_sits_above_both_forms_but_not_on_plain_guides(client):
    home = client.get("/").text
    # 2027-01-02 UX funnel P1: the home's four questions are chips inside the
    # hero form (under the CTA), not the 2x2 card shelf the tool pages carry.
    assert 'class="concern-shelf' not in home
    assert home.index('class="hook-chips"') < home.index("</form>", home.index('id="hookForm"'))
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        assert body.index('class="concern-shelf') < body.index('id="guideTool"'), path
    for path in ("/2027-fire-goat-bazi", "/day-master", "/day-master/jia-wood"):
        assert "concern-shelf" not in client.get(path).text, path


def test_home_keeps_the_pair_and_the_date_order_after_the_shelf(client):
    body = client.get("/").text
    form = body[body.index('id="hookForm"'):body.index("</form>", body.index('id="hookForm"'))]
    assert form.index('id="hookDob"') < form.index('class="hook-more"')
    details = form[form.index('class="hook-more"'):form.index("</details>", form.index('class="hook-more"'))]
    assert 'class="hook-for"' in details
    assert 'id="hookPartner"' in details and 'id="hookPartnerDob"' in details
    assert 'data-hookfor="pair"' in details
    # One tap on the main screen still goes straight to the date and gold button.
    assert form.index('id="hookDob"') < form.index('id="hookCta"')


def test_the_value_anchor_sits_under_the_cta_on_home_and_both_tools(client):
    for path, cta in (("/", 'id="hookCta"'),
                      ("/bazi-calculator", 'id="chartBtn"'),
                      ("/bazi-compatibility", 'id="chartBtn"')):
        body = client.get(path).text
        text = flat(body)
        assert ANCHOR in text, path
        anchor_class = ('class="hook-price hook-value-anchor"' if path == "/"
                        else 'class="guide-tool-fine guide-value-anchor"')
        assert body.index(cta) < body.index(anchor_class), path
        assert "$4.99" in body and "7-day money-back guarantee" in text, path
        # The price anchor never comes between the date field and the button.
        first_field = 'id="hookDob"' if path == "/" else 'id="birthDate"'
        assert body.index(first_field) < body.index(cta) < body.index("No $30–$60"), path


def test_no_competitor_name_or_forbidden_copy_reaches_the_public_ui(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility",
                 "/2027-fire-goat-bazi", "/day-master/jia-wood"):
        body = client.get(path).text
        low = flat(body).lower()
        for name in COMPETITORS:
            assert name not in low, (path, name)
        for bad in FORBIDDEN:
            assert bad not in low, (path, bad)
        assert "AI saju, not medical/legal/financial advice" in flat(body) or \
            "not medical, legal, financial" in low, path


def test_the_query_concern_selects_the_focus_and_marks_the_cards():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    assert 'const QUERY_CONCERNS = ["new_year", "general", "love", "career", "wealth", "health"];' in js
    assert "function applyQueryConcern()" in js
    assert 'new URLSearchParams(window.location.search).get("concern")' in js
    assert 'chip.setAttribute("aria-pressed", String(chip.dataset.concern === concern))' in js
    assert "function syncConcernShelf(concern)" in js
    assert 'card.classList.toggle("is-active", on)' in js
    assert 'summary.textContent = "Optional — birth time, calendar, gender, birth city · focus: "' in js
    # The URL wins over a remembered concern from an earlier visit.
    init = js[js.index("function init()"):js.index("if (document.readyState")]
    assert init.index("restore();") < init.index("applyQueryConcern();")


def test_the_shelf_styles_and_mobile_grid_exist():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".concern-shelf-grid {" in css
    assert "grid-template-columns: repeat(2, minmax(0, 1fr));" in css
    assert ".concern-card.is-active {" in css
    assert ".concern-shelf-paper {" in css
    assert ".hook-value-anchor" in css and ".guide-value-anchor" in css
    # The 2x2 grid is the phone base; one row of four starts at the desktop width.
    assert "@media (min-width: 900px) {\n  .concern-shelf-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }" in css


def test_the_shelf_and_query_pages_render_and_keep_the_core_offers(client):
    for path in ("/bazi-calculator?concern=love",
                 "/bazi-compatibility?concern=love",
                 "/bazi-calculator?concern=new_year",
                 "/bazi-calculator?concern=wealth"):
        response = client.get(path)
        assert response.status_code == 200, path
        body = response.text
        assert 'class="concern-shelf' in body, path
        assert 'data-try-sample' in body or 'id="guideSampleOpen"' in body, path
        assert "7-day money-back guarantee" in flat(body), path
        assert "guaranteed accuracy" not in flat(body).lower(), path
    home = client.get("/").text
    # Existing free doors and sample stay in place beside the new shelf.
    assert 'id="trySampleBtn"' in home
    assert 'id="hookCta"' in home and 'id="heroFreeChat"' in home
    assert "Free 60-second" in flat(home)
