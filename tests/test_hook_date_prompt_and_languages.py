"""The first screen's empty-date reply, the silent free doors, and 日本語 · 繁體中文.

2026-12-25, from the live home (390x844) and its funnel:

- Tapping the gold button without a date did focus the field, but the only
  reply was `.hero-active .hook-form .form-msg { color: #f0d9ab }` — a cream
  line at 1.24:1 on the paper, all but invisible; the button also changed
  colour, so a visitor saw nothing telling them what was missing.
- The quiet free-chat doors (`#heroFreeChat`, `#mbFree`) called
  `event.preventDefault()` and then returned without a word when no date was
  typed: a tap with no answer at all.
- A date-less `/demo` or `/demo-room` hit (counted as `demo_no_date`) was
  redirected to `/?from=demo#chart` — the lower calculator — although the
  comment and the test say the first screen's date field. It now lands on
  `#hook`, the hero form the gold button belongs to.
- Japanese and Traditional Chinese join the "In your language" list on the
  hero, the guide pages and the checkout guide, keeping the hero line on three
  lines at 390px.
"""

from __future__ import annotations

import pytest

LANGS = "English, Español, Português, Français, Türkçe, Bahasa Indonesia, 日本語, 繁體中文"


def test_the_hero_error_line_is_readable_ink_on_the_paper(client):
    css = client.get("/static/styles.css").text
    # The old night-theme cream and salmon are gone; the bad line is cinnabar,
    # bold, and wins over the neutral hook-form message colour.
    assert "#ff9b83" not in css and "#f0d9ab" not in css
    assert ".hero-active .form-msg.bad { color: var(--bad); }" in css
    assert ".hero-active .hook-form .form-msg { color: var(--muted); }" in css
    assert ".hero-active .hook-form .form-msg.bad { color: var(--bad); font-weight: 600; }" in css
    # The field the message is about is marked in the same ink.
    assert '.hero-active .date-input input[aria-invalid="true"]' in css
    assert "background: #fff8f4;" in css


def test_the_empty_date_button_marks_the_field_and_says_what_to_do(client):
    js = client.get("/static/landing.js").text
    assert "function askForDateAt(text, field, msg)" in js
    prefill = js[js.index("function prefillCheckRoom()"):]
    prefill = prefill[:prefill.index("\n  function ", 10)]
    assert 'askForDateAt("Pick your birth date to see your free 2027 chart.", field, msg);' in prefill
    assert 'askForDateAt("Please use a birth year between 1900 and 2050.", field, msg);' in prefill
    # The empty submit opens the one-tap date sheet (year / month / day) and
    # continues the same door once a date is picked.
    ask = js[js.index("function askForDateAt("):]
    ask = ask[:ask.index("\n  function ", 10)]
    assert "dateSheet.open({" in ask and 'mode: "chart"' in ask
    assert "form.requestSubmit()" in ask
    assert 'msg.className = "form-msg";' in ask
    # Typing the date (or picking it from the calendar) clears the mark.
    hook = js[js.index("function setupHook()"):]
    assert 'field.removeAttribute("aria-invalid");' in hook
    assert 'if (field.value) field.removeAttribute("aria-invalid");' in hook


def test_no_free_chat_door_answers_a_tap_with_silence(client):
    js = client.get("/static/landing.js").text
    door = js[js.index("function setupDemoBirthCarry()"):]
    door = door[:door.index("\n  function ", 10)]
    assert 'askForDate("Pick your birth date to open your free 60-second chat.");' in door
    free = js[js.index("function openFreeFromPage(event)"):]
    free = free[:free.index("\n  function ", 10)]
    # With a date it opens the room; without one it opens the date sheet.
    assert "openRoomFrom(birth, pairDob" in free
    assert "openRoomFrom(formState(), partnerFormState());" in free
    assert 'askForDate("Pick your birth date to open your free 60-second chat.");' in free
    # It never returns early on a missing date without saying anything.
    assert "  function askForDate(text)" in js
    assert "dateSheet.open({" in js[js.index("  function askForDate(text)"):]


def test_a_date_less_demo_hit_lands_on_the_first_screen_form(client):
    response = client.get("/demo", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/?from=demo#hook"
    page = client.get(response.headers["location"]).text
    assert 'id="hook"' in page and 'id="hookDob"' in page
    # The anchor is the hero form's own id, not the lower calculator's.
    assert 'class="hook" id="hook"' in page


@pytest.mark.parametrize("path", ["/", "/bazi-calculator", "/bazi-compatibility"])
def test_the_language_line_names_japanese_and_traditional_chinese(client, path):
    body = client.get(path).text
    assert "In your language" in body
    assert LANGS in body
    # The old list stays intact so earlier copy checks still hold.
    assert "English, Español, Português, Français, Türkçe, Bahasa Indonesia" in body


def test_the_checkout_guide_names_japanese_and_traditional_chinese():
    import pathlib
    text = (pathlib.Path(__file__).resolve().parents[1] / "templates" / "_checkout_guide.html").read_text(encoding="utf-8")
    assert "<b>In your language.</b>" in text
    assert f"{LANGS} and more:" in text
