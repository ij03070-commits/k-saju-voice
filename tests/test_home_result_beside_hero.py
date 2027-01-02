"""The home hero's own answer opens beside the hero (2026-12-30 23:30 cycle).

On the home page the one #chartResult box sits ~19,000px down the page inside
the chart section (after report-sample, talisman-preview, readers and the
reader offer). A date submitted on the first screen's hero form used to be
answered with a smooth scroll to that box — the visitor landed in the middle
of a 35,000px page, far from the form just pressed.

The fix moves the same box (same id, same Hanji reading card, same script
bindings — the node itself, so no id is ever duplicated) up to just after the
hero form's message line (#hookMsg) when the hero form answers, and marks it
.cr-near-hero. jumpToResult() then scrolls only a short way. The chart form
further down still owns the box: its own submit calls restoreResultHome()
first, putting the box back under itself before drawing.

These tests pin the wiring, the placement target, the restore, the single
node / single id rule and that the box moved inside the hero form carries no
submit control (every button in it is type="button").
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _landing_js() -> str:
    return (ROOT / "static" / "landing.js").read_text(encoding="utf-8")


def _styles() -> str:
    return (ROOT / "static" / "styles.css").read_text(encoding="utf-8")


def _fn(js: str, name: str) -> str:
    """The body of one function declaration, up to the next top-level ``  }``."""
    start = js.index(f"  function {name}(")
    end = js.index("\n  }\n", start) + len("\n  }\n")
    return js[start:end]


# ---------------------------------------------------------------------------
# 1) The static page: the box still belongs to the chart section; the hero
#    form carries the message line the box is placed after.
# ---------------------------------------------------------------------------

def test_home_still_ships_one_result_box_below_the_chart_form(client):
    body = client.get("/").text
    assert body.count('id="chartResult"') == 1
    assert body.count('id="chartReading"') == 1
    # The static order is the chart form's: the box sits right under #chartForm.
    assert body.index('id="chartForm"') < body.index('id="chartResult"')
    assert body.index('id="chartResult"') < body.index('id="chartReading"') < body.index(
        'id="chartPillars"')


def test_hero_form_carries_the_message_line_the_box_is_placed_after(client):
    body = client.get("/").text
    form = body[body.index('id="hookForm"'):body.index("</form>", body.index('id="hookForm"'))]
    assert 'id="hookMsg"' in form
    assert form.index('id="hookCta"') < form.index('id="hookMsg"')


def test_every_button_the_moved_box_carries_is_type_button(client):
    """Moved inside #hookForm, a button without type="button" would submit the
    hero form. Everything the result box holds is a plain button or a link."""
    body = client.get("/").text
    box = body[body.index('id="chartResult"'):body.index('<section class="kstrip"')]
    assert '<input' not in box and '<select' not in box and '<form' not in box
    assert 'type="submit"' not in box
    for tag in re.findall(r"<button\b[^>]*>", box):
        assert 'type="button"' in tag, tag


# ---------------------------------------------------------------------------
# 2) The script: remember -> place (hero only) -> restore (chart form)
# ---------------------------------------------------------------------------

def test_landing_js_remembers_where_the_box_lives_before_anything_moves():
    js = _landing_js()
    assert "const resultHome = { parent: null, next: null };" in js
    remember = _fn(js, "rememberResultHome")
    assert 'const result = $("#chartResult");' in remember
    assert "if (!result || resultHome.parent) return;" in remember
    assert "resultHome.parent = result.parentNode;" in remember
    assert "resultHome.next = result.nextSibling;" in remember
    boot = js[js.index("  setupSampleTry();"):]
    assert boot.index("rememberResultHome();") < boot.index("preloadSample();")


def test_place_result_puts_the_same_node_right_after_the_hero_message():
    place = _fn(_landing_js(), "placeResultBesideHero")
    assert '$("#chartResult")' in place
    assert '$("#hookMsg")' in place
    assert "if (!result || !msg || !resultHome.parent) return;" in place
    assert "if (result.previousSibling !== msg) {" in place
    assert "msg.parentNode.insertBefore(result, msg.nextSibling);" in place
    assert 'result.classList.add("cr-near-hero");' in place
    # The same element is moved: nothing is cloned or re-created.
    assert "cloneNode" not in place and "innerHTML" not in place


def test_only_the_hero_submit_marks_the_answer_as_beside_the_hero():
    js = _landing_js()
    # The hero form's submit hands showOwnChart the nearHero flag...
    hook_call = ("showOwnChart(birth, partner ? hookPartnerState(partner) : null, msg,\n"
                 "                   function () { if (cta) cta.disabled = false; }, true);")
    assert hook_call in js
    # ...and the chart form's own submit does not.
    chart_call = "showOwnChart(birth, partner, msg, function () { button.disabled = false; });"
    assert chart_call in js
    assert js.count("showOwnChart(") == 3  # one definition + two call sites
    show = js[js.index("  async function showOwnChart(birth, partner, msg, done, nearHero) {"):]
    show = show[:show.index("\n  }\n")]
    assert "if (nearHero) placeResultBesideHero();" in show
    # Placed before render(), so the card is drawn where the visitor already is.
    assert show.index("if (nearHero) placeResultBesideHero();") < show.index("render(data);")


def test_the_chart_form_takes_the_box_back_before_it_draws():
    js = _landing_js()
    submit = js[js.index("  function submit(event) {"):js.index("  /* The gold button's first job")]
    assert "restoreResultHome();" in submit
    assert submit.index("restoreResultHome();") < submit.index("showOwnChart(birth, partner, msg,")
    restore = _fn(js, "restoreResultHome")
    assert 'result.classList.remove("cr-near-hero");' in restore
    assert "resultHome.parent.insertBefore(result, resultHome.next);" in restore
    # It only moves the box back when it is away from home.
    assert "result.parentNode !== resultHome.parent" in restore


def test_jump_to_result_is_unchanged_and_still_scrolls_short():
    js = _landing_js()
    jump = _fn(js, "jumpToResult")
    assert 'const result = $("#chartResult");' in jump
    assert 'result.classList.add("show");' in jump
    assert "let y = result.getBoundingClientRect().top + window.scrollY - 10;" in jump
    assert 'window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });' in jump
    # The short-phone nudge (01-01) only adds to y when the top door block
    # would end below the fold; on 390x844 and wider y is unchanged.


# ---------------------------------------------------------------------------
# 3) The style: spacing only, for the box while it sits in the hero form
# ---------------------------------------------------------------------------

def test_the_near_hero_box_gets_spacing_rules_only():
    css = _styles()
    assert ".hook-form > .chart-result.cr-near-hero { margin-top: 2px; }" in css
    assert ".hook-form > .chart-result.cr-near-hero .chart-reading { margin-bottom: 16px; }" in css
    # The compact-phone block's display:none list stays exactly the duplicated
    # sentences (a new display:none there would hide copy). 2027-01-02 adds two
    # decorative-only steps back: the closing kicker on every phone (<=430px)
    # and the “often non-refundable” clause on the 360px phone, both to make
    # room for the $19–$25 price anchor above the $4.99 door — the offer copy
    # itself is not hidden.
    i = css.index("@media (max-width: 400px) and (max-height: 720px)")
    block = re.sub(r"/\*.*?\*/", "", css[i:], flags=re.S)
    hidden = re.findall(r"([^{}]+)\{[^{}]*display:\s*none", block)
    assert [h.strip() for h in hidden] == [
        ".hook .hook-lang .lang-full, .seo-lang .lang-full",
        ".seo-tool-page .optional-fields summary .opt-full",
        ".cr-elbar, .cr-tag, .cr-badge",
        ".cr-closing-kicker",
        ".cr-elbar, .cr-tag, .cr-badge",
        ".cr-topfree",
        ".guide-anchor-nr",
    ], hidden
