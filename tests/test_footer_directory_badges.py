"""The footer's quiet free-directory badge row (2027-01-02).

Two registries open their free listing when their own badge is live on the
homepage: Altern (small embed, links to the listing page) and nologin.tools
(flat.svg badge + meta tag, which moves the submission to the priority lane).
The row sits under the existing "Featured on / Partner" line, keeps every
existing badge and link untouched, and stays one line at 390px.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ALTERN_BADGE = (
    '<a class="listed-badge listed-badge-altern" '
    'href="https://altern.ai/ai/k-saju" target="_blank" rel="noopener">'
    '<img src="https://data.altern.ai/alternbadge.png" alt="Featured on Altern" '
    'width="150" height="32"></a>'
)
NOLOGIN_BADGE = (
    '<a class="listed-badge listed-badge-nologin" '
    'href="https://nologin.tools/tool/ksajuvoice-com" target="_blank" rel="noopener" '
    'title="Verified by NoLoginTools.org">'
    '<img src="https://nologin.tools/badges/flat.svg" alt="NoLogin Verified" '
    'width="118" height="20"></a>'
)
POWEREDBYAI_BADGE = (
    '<a class="listed-badge listed-badge-poweredbyai" '
    'href="https://poweredbyai.app?ref=embed&amp;utm_source=badge&amp;utm_medium=embed&amp;utm_campaign=k-saju-854eeab1" '
    'target="_blank" rel="noopener">'
    '<img src="https://poweredbyai.gumlet.io/pba-badge.gif" alt="Featured on Poweredbyai.app" '
    'width="250"></a>'
)
BROFINDAI_BADGE = (
    '<a class="listed-badge listed-badge-brofindai" '
    'href="https://brofindai.com/tools/k-saju-156a86" target="_blank" rel="noopener">'
    '<img src="https://brofindai.com/api/badge/k-saju-156a86.svg" alt="K-Saju on Bro Find AI" '
    'width="250" height="54"></a>'
)


def test_footer_carries_the_altern_and_nologin_badges(client):
    body = client.get("/").text
    foot = body[body.index("<footer"):]
    assert ALTERN_BADGE in foot
    assert NOLOGIN_BADGE in foot
    assert POWEREDBYAI_BADGE in foot
    assert BROFINDAI_BADGE in foot
    # nologin.tools also reads the meta tag from the raw HTML (no JS).
    assert '<meta name="nologin-verified" content="ksajuvoice-com">' in body


def test_badge_row_is_its_own_listed_on_line_after_the_featured_line(client):
    body = client.get("/").text
    foot = body[body.index("<footer"):]
    first = foot.index('<div class="listed-on">')
    second = foot.index('<div class="listed-on listed-on-dirs"')
    assert first < second
    row = foot[second:foot.index("</div>", second)]
    assert ">Listed on</span>" in row
    assert "altern.ai/ai/k-saju" in row and "nologin.tools/tool/ksajuvoice-com" in row
    assert "poweredbyai.gumlet.io/pba-badge.gif" in row
    assert "brofindai.com/api/badge/k-saju-156a86.svg" in row


def test_existing_footer_badges_links_and_legal_are_untouched(client):
    body = client.get("/").text
    foot = body[body.index("<footer"):]
    for href in (
        "https://neeed.directory/products/k-fortune?utm_source=k-fortune",
        "https://showmebest.ai",
        "https://openlaunch.co",
        "https://fazier.com",
        "https://twelve.tools",
        "https://whatsthebigdata.com/ai-tools/",
        "https://dokeyai.com",
        "https://aitooltrek.com",
        "https://realisticai.io",
    ):
        assert href in foot, href
    assert '<span class="listed-on-label">Featured on</span>' in foot
    assert '<span class="listed-on-label">Partner</span>' in foot
    assert 'class="seo-footnav"' in foot
    assert "Privacy Policy" in foot and 'href="/terms"' in foot and 'class="legal-nav"' in foot


def test_badge_row_styles_keep_the_badges_small_and_the_row_borderless():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".listed-on.listed-on-dirs { margin-top: 10px; padding-top: 0; border-top: 0;" in css
    assert ".listed-on.listed-on-dirs a.listed-badge-altern img { height: 30px; }" in css
    assert ".listed-on.listed-on-dirs a.listed-badge-nologin img { height: 20px; }" in css
    assert ".listed-on.listed-on-dirs a.listed-badge-poweredbyai img { height: 26px; }" in css
    assert ".listed-on.listed-on-dirs a.listed-badge-brofindai img { height: 24px; }" in css
    # on a 390px phone the four badges stay on one line: the label hides, images shrink, gaps tighten
    assert "@media (max-width: 480px) {" in css
    assert ".listed-on.listed-on-dirs { gap: 6px 9px; }" in css
    assert ".listed-on.listed-on-dirs .listed-on-label { display: none; }" in css


def test_no_old_launch_special_price_language_next_to_the_badges(client):
    body = client.get("/").text
    foot = body[body.index("<footer"):]
    assert "Launch Special" not in foot
    assert "was $7.99" not in foot
