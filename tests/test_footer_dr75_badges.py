"""The footer's DR 75+ free-directory badges (2027-01-02, round 2).

Five more free listings open once their badge is live on the homepage:
ScrollLaunch (verifies the badge to publish a free launch), LaunchOnIt
(badge required to join a week), BotPages (badge turns the live listing
dofollow), CodeHype (free launch requires the badge) and Launchstag
(free listing goes live once the badge is on the site).

They join the same quiet ``.listed-on.listed-on-dirs`` row as the four
badges from earlier (Altern, nologin.tools, PoweredByAI, Bro Find AI),
adding a second phone line at most and staying one line on desktop.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

NEW_BADGES = {
    "scrolllaunch": (
        '<a class="listed-badge listed-badge-scrolllaunch" '
        'href="https://www.scrolllaunch.com/products/k-saju?ref=badge" target="_blank" rel="noopener">'
        '<img src="https://www.scrolllaunch.com/api/badge/k-saju?variant=launched&amp;theme=light" '
        'alt="K-Saju - Featured on ScrollLaunch" width="188" height="48"></a>'
    ),
    "launchonit": (
        '<a class="listed-badge listed-badge-launchonit" '
        'href="https://launchon.it" target="_blank" rel="noopener">'
        '<img src="https://launchon.it/api/badge?type=featured&amp;theme=light&amp;size=sm" '
        'alt="Featured on LaunchOnIt" width="122" height="36"></a>'
    ),
    "botpages": (
        '<a class="listed-badge listed-badge-botpages" '
        'href="https://botpages.net/" target="_blank" rel="noopener">'
        '<img src="https://botpages.net/badge.svg" alt="BotPages" width="74" height="20"></a>'
    ),
    "codehype": (
        '<a class="listed-badge listed-badge-codehype" '
        'href="https://www.codehype.ai/product/k-saju?utm_source=codehype_badge" target="_blank" rel="noopener noreferrer">'
        '<img src="https://www.codehype.ai/badges/k-saju.svg?variant=find-us&amp;v=20" '
        'alt="Featured on CodeHype" width="180" height="65"></a>'
    ),
    "launchstag": (
        '<a class="listed-badge listed-badge-launchstag" '
        'href="https://launchstag.com/p/k-saju" target="_blank" rel="noopener">'
        '<img src="https://launchstag.com/badge-light.svg" '
        'alt="Featured on Launchstag" width="198" height="62"></a>'
    ),
}


def _dirs_row(body: str) -> str:
    foot = body[body.index("<footer"):]
    second = foot.index('<div class="listed-on listed-on-dirs"')
    return foot[second:foot.index("</div>", second)]


def test_dr75_badges_sit_in_the_directory_row(client):
    row = _dirs_row(client.get("/").text)
    for key, badge in NEW_BADGES.items():
        assert badge in row, key


def test_earlier_badges_and_legal_survive_the_new_row(client):
    body = client.get("/").text
    row = _dirs_row(body)
    for src in (
        "https://data.altern.ai/alternbadge.png",
        "https://nologin.tools/badges/flat.svg",
        "https://poweredbyai.gumlet.io/pba-badge.gif",
        "https://brofindai.com/api/badge/k-saju-156a86.svg",
    ):
        assert src in row, src
    assert '<meta name="nologin-verified" content="ksajuvoice-com">' in body
    foot = body[body.index("<footer"):]
    assert 'class="seo-footnav"' in foot and 'class="legal-nav"' in foot


def test_new_badge_images_stay_small_on_desktop_and_phone():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    for rule in (
        ".listed-on.listed-on-dirs a.listed-badge-scrolllaunch img { height: 24px; }",
        ".listed-on.listed-on-dirs a.listed-badge-launchonit img { height: 22px; }",
        ".listed-on.listed-on-dirs a.listed-badge-botpages img { height: 20px; }",
        ".listed-on.listed-on-dirs a.listed-badge-codehype img { height: 24px; }",
        ".listed-on.listed-on-dirs a.listed-badge-launchstag img { height: 24px; }",
    ):
        assert rule in css, rule
    mobile = css[css.index("@media (max-width: 480px) {"):]
    for rule in (
        ".listed-on.listed-on-dirs a.listed-badge-scrolllaunch img { height: 17px; }",
        ".listed-on.listed-on-dirs a.listed-badge-launchonit img { height: 16px; }",
        ".listed-on.listed-on-dirs a.listed-badge-botpages img { height: 16px; }",
        ".listed-on.listed-on-dirs a.listed-badge-codehype img { height: 16px; }",
        ".listed-on.listed-on-dirs a.listed-badge-launchstag img { height: 16px; }",
    ):
        assert rule in mobile, rule
