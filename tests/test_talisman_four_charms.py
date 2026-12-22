"""One wish, one charm — now five of them (緣·財·成·安·福).

The charm was one picture with a different seal in the corner; a buyer choosing
"wealth" and a buyer choosing "love" were handed the same painting. These tests
hold the fix: each wish has its own painting — its own silhouette, its own
sigil — they are offered side by side on the landing page, and all of them still
come from the same chart: the day master's seal and the month do not move. The
set grew from four to five when 福 (만사형통) was added (2026-12-12), so the
counts below follow ``talisman.WISH_TYPE_ORDER`` rather than a number.
"""

from __future__ import annotations

import json
from pathlib import Path

import saju
import talisman

REPO = Path(__file__).resolve().parent.parent
SCRIPT = (REPO / "static" / "talisman.js").read_text(encoding="utf-8")
LANDING = (REPO / "templates" / "landing.html").read_text(encoding="utf-8")


def test_the_sample_set_is_one_chart_cut_for_every_wish():
    made = talisman.sample_talisman_set("example.test")
    assert [charm["wish_type"] for charm in made] == list(talisman.WISH_TYPE_ORDER)
    # The same person under all of them: one day master, one element, one month.
    assert len({charm["glyph"] for charm in made}) == 1
    assert len({charm["element_key"] for charm in made}) == 1
    assert len({charm["breath"] for charm in made}) == 1
    # And one wish per charm, each its own character and its own painting.
    assert [charm["wish_hanja"] for charm in made] == ["緣", "財", "成", "安", "福"]
    assert len({charm["wish_title"] for charm in made}) == len(talisman.WISH_TYPE_ORDER)
    assert [charm["wish_art"] for charm in made] == [
        talisman.WISH_ART[key] for key in talisman.WISH_TYPE_ORDER]
    assert len({charm["wish_art"] for charm in made}) == len(talisman.WISH_TYPE_ORDER)


def test_every_wish_carries_its_own_character_into_the_seal():
    chart = saju.build_chart(saju.BirthInput.from_dict(dict(talisman.SAMPLE_BIRTH)))
    for key, spec in talisman.WISH_TYPES.items():
        charm = talisman.build_talisman(chart, wish_for=key)
        assert charm["wish_type"] == key
        assert charm["wish_hanja"] == spec["hanja"]
        assert charm["wish_title"] == spec["title"]
        assert charm["wish_intent"] == spec["intent"]


def test_each_charm_is_signed_with_the_address_it_was_made_for():
    for charm in talisman.sample_talisman_set("example.test"):
        assert charm["site"] == "example.test"
        assert charm["glyph"] and charm["breath"] and charm["line"]


def test_the_landing_page_lays_every_wish_side_by_side(client):
    page = client.get("/").text
    assert 'id="talismanWishesJson"' in page
    for index in range(len(talisman.WISH_TYPE_ORDER)):
        assert f'data-talisman="talismanWishesJson" data-talisman-index="{index}"' in page
    raw = page.split('id="talismanWishesJson">', 1)[1].split("</script>", 1)[0]
    payload = json.loads(raw)
    assert [charm["wish_type"] for charm in payload] == list(talisman.WISH_TYPE_ORDER)
    # Prices sit on the charm they buy, and the pair is offered beside the single.
    assert "Single ·" in page and "Couple set ·" in page
    # Still nothing to keep from the front page.
    assert "data-talisman-save" not in page and "data-talisman-share" not in page


def test_the_paintings_are_real_sheets_on_disk():
    """Not a filter over one picture: one painting, one file, one name each."""
    assert set(talisman.WISH_ART) == set(talisman.WISH_TYPE_ORDER)
    for wish, path in talisman.WISH_ART.items():
        paper = REPO / path.lstrip("/")
        assert paper.is_file(), paper
        assert paper.stat().st_size > 100_000, paper
        assert path.split("/")[-1] in SCRIPT, wish
    # And they are not copies of each other.
    blobs = {(REPO / path.lstrip("/")).read_bytes() for path in talisman.WISH_ART.values()}
    assert len(blobs) == len(talisman.WISH_ART)


def test_the_script_draws_the_painting_its_wish_names():
    """The painting is laid first, then the seals, then the small print."""
    assert "var WISH_ART = {" in SCRIPT
    assert "function paintWish(" in SCRIPT
    for wish in talisman.WISH_TYPE_ORDER:
        assert f'{wish}: "/static/' in SCRIPT, wish
    draw_block = SCRIPT.split("function draw(ctx, talisman)", 1)[1].split("\n  }", 1)[0]
    assert draw_block.index("paintWish(") < draw_block.index("seal(")
    assert draw_block.index("seal(") < draw_block.index("smallPrint(")
    # The element is the aura over the painting, not a different picture.
    assert "var ELEMENT_TINT = {" in SCRIPT
    for element in ("wood", "fire", "earth", "metal", "water"):
        assert f"{element}:" in SCRIPT.split("var ELEMENT_TINT = {", 1)[1].split("};", 1)[0]


def test_the_sheet_is_mounted_with_a_framed_cartouche():
    """The upgraded sheet: vignette, foil frame and a framed reading cartouche."""
    assert "function frameSheet(ctx, data)" in SCRIPT
    assert "cartoucheTop" in SCRIPT and "cartoucheBottom" in SCRIPT
    draw_block = SCRIPT.split("function draw(ctx, talisman)", 1)[1].split("\n  }", 1)[0]
    assert draw_block.index("paintWish(") < draw_block.index("frameSheet(")
    assert draw_block.index("frameSheet(") < draw_block.index("seal(")
    # The reading sits in the cartouche, and the month is set much larger than
    # the small print so a phone screen can read it.
    assert "serif(62, false, 600)" in SCRIPT


def test_the_landing_copy_still_promises_four_charms():
    assert "Four wishes, four charms" in LANDING
    assert "talisman_wishes" in LANDING


def test_the_four_are_still_safe_to_pass_on():
    """A charm a stranger sees: no name, no date, no hour, four times over."""
    for charm in talisman.sample_talisman_set("example.test"):
        packed = json.dumps(charm, ensure_ascii=False)
        assert "1990" not in packed and "05-05" not in packed
        assert "birth" not in packed.lower()
