"""The paid five minutes: a master's reading, Korean warmth, and no fear for sale.

The founder listened to the reading and said it did not sound like a master. The
cause was a prompt of nearly eight thousand words whose first line described a
light "Seoul friend in her late twenties" — so the model answered like one. The
reading is now a short set of rules plus the calculated chart, and these tests
pin what must survive that compression: the master's four moves, the Korean
register, the plain-English rule, the close, and every guardrail.

They also pin the words that are not allowed: `prescription` reads as medical
advice, so the paid reading, the free minute and the pages that sell it say
`move` instead.
"""

from __future__ import annotations

from pathlib import Path

import prompts
import saju

REPO = Path(__file__).resolve().parent.parent

GUARDRAILS = (
    "Say once, early and casually, that you are an AI K-Saju reader",
    "not a licensed",
    "Never say the reading is \"accurate\", \"guaranteed\"",
    "no prediction of death",
    "self-harm",
    "emergency services",
    "under 18",
)


def chart_of(payload, concern: str = "general"):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


def flat(text: str) -> str:
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# What the founder heard: a light friend, not a master
# ---------------------------------------------------------------------------

def test_the_light_seoul_friend_and_the_old_images_are_gone():
    """The line that made every answer thin is gone from every prompt and persona."""
    every = flat("\n\n".join([
        prompts.MASTER_INSTRUCTIONS, prompts.DEMO_NOTE, prompts.build_greeting_instruction(),
        prompts.build_demo_opening(), prompts.build_report_system(),
    ]))
    for old in ("easygoing Seoul friend", "late twenties", "hanok courtyard",
                "a chart is a map, not a verdict", "the last train"):
        assert old not in every, old
    import readers as reader_registry
    for reader in reader_registry.READERS:
        persona = reader["persona_prompt"]
        assert "easygoing" not in persona and "hanok courtyard" not in persona, reader["id"]
        # One or two lines: a tone and a field, never a page of manner.
        assert len(persona) < 260, reader["id"]


def test_the_paid_reading_speaks_plainly_not_a_four_part_report(birth_payload):
    """The owner read a gpt-4o answer and said: "I have no idea what this means."

    The cause was a forced checklist - 원국, 작용, 시기, 한 수 in every turn - which
    turned a conversation into a compressed report. The reading now asks for the
    one or two facts that answer the question, in whole sentences a person would
    say out loud.
    """
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    # The four-part checklist and its headings are gone.
    assert "# Every turn: 원국, 작용, 시기, 한 수" not in text
    for move in ("원국", "작용", "시기", "한 수"):
        assert move not in text, move
    # Two or three whole sentences, then the floor goes back to them: the long
    # reading's own length line, which every room carries now.
    assert "180 to 350 English words" in text
    assert "three to six paragraphs of flowing prose" in text
    # The evidence comes from the chart, the timing from the calculated months.
    assert "what they are made of, what is short, what the next stretch does to it" in text
    assert "Never invent or move one" in text and "a month brings weather, never an event" in text
    # One move, never a list: in the long reading that move is the first answer's.
    assert "one move for this week" in text
    # And it is not a tour of the pillars.
    assert "The chart is the evidence, not the itinerary" in text


def test_the_reading_is_warm_without_naming_korean_ideas_at_the_person(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# Warmth" in text
    assert "Honour what they carried" in text
    # The years someone carried quietly are what a reading honours.
    assert "you have been the one everybody leans on" in text
    # A hard month is named with the breath after it, in the same breath.
    assert "never end on the heavy part" in text
    assert "the breath comes after it, in the same breath" in text
    # Comfort is once, earned, and never a formula.
    assert "Comfort is not a formula" in text
    assert "once, where this chart earned it" in text
    # The Korean register is how the reading treats them, not a word to say at them.
    for term in ("정, the regard", "한, the weight carried quietly"):
        assert term not in text, term
    assert "한 수" not in text


def test_the_reader_is_told_the_plain_english_rule(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# The chart is your private note" in text
    assert "cold steel" in text                       # the worked example
    assert "turns at once into a picture and a feeling" in text
    assert "Could they nod before they could argue?" in text
    assert "tell me if I am reading it wrong" in text  # "how did you know?"
    # The chart block hands over the image to build on.
    assert "## Day image" in text
    assert "Like cold steel" in text


def test_the_close_lifts_the_weight_and_is_never_a_pitch(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    close = text.split("# The close", 1)[1]
    assert close.index("Lift the weight first") < close.index("name the pattern")
    assert "one line short enough to text a friend" in close
    assert "two-sentence blessing" in close
    # The report line is said once, plainly, with no price and no second offer.
    assert "the written report is on screen" in close
    assert "price" not in close.lower() and "discount" not in close.lower()
    # If the clock takes the ending, the blessing is the last word.
    assert "the blessing is the last thing they hear" in close


def test_the_reader_will_not_sell_fear_or_ask_for_a_share(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "Never sell fear" in text
    assert "no dangerous month" in text and "no countdown" in text and "no upsell" in text
    assert "no hint that stopping is unsafe" in text
    assert "this is enough, that is a good outcome" in text
    # Recognition is never a lever, and the reader never asks to be passed on.
    assert "never ask them to share, review or pay" in text


def test_the_guardrails_survive_the_compression(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    for line in GUARDRAILS:
        assert line in text, line
    assert "No medical, legal, financial or mental-health advice" in text
    assert "guidance for reflection" in text
    assert "never ask for an address, ID, card or password" in text
    # The free minute keeps its own, shorter guard.
    demo = flat(prompts.build_demo_instructions(chart_of(birth_payload)))
    assert "never a forecast" in demo


def test_the_prompt_is_short_enough_for_the_model_to_hold(birth_payload):
    """7,700 words buried the chart; the whole prompt now fits under 7,600 chars.

    The plain-spoken rules, the example of a good answer, the ban on repeating
    the last answer, and the proof rule (one keyword and one number from the
    chart in every answer, which the founder asked for after hearing an answer
    with neither) each added a few hundred characters. The ceiling moved with
    them — still about a fifth of the length that made the model answer like a
    drone, and the chart itself is still the largest block in it.
    """
    for concern in ("love", "career", "wealth", "health", "new_year", "general"):
        chart = chart_of(birth_payload, concern=concern)
        paid = prompts.build_master_instructions(chart)
        demo = prompts.build_demo_instructions(chart)
        assert len(paid) <= prompts.PROMPT_CHAR_CEILING, (concern, len(paid))
        assert len(demo) <= prompts.PROMPT_CHAR_CEILING, (concern, len(demo))
    # The chart itself is still a block the answer is read from: about a fifth of
    # the prompt (5,600 of 27,600 characters on 2026-12-18; 5,630 of 28,900 on
    # 2026-12-25, after the language rule added its 900). The rule sections
    # together are longer than it now, so this is a floor, not a description — what
    # it forbids is a prompt that grows until the chart is a footnote.
    chart = chart_of(birth_payload)
    paid = prompts.build_master_instructions(chart)
    assert len(saju.prompt_context(chart)) > len(paid) * 0.19


# ---------------------------------------------------------------------------
# The written report keeps its own voice
# ---------------------------------------------------------------------------

def test_the_report_is_written_the_way_the_reader_spoke():
    system = flat(prompts.build_report_system())
    assert "warmth before analysis" in system
    assert "no event, person, amount, diagnosis or outcome invented anywhere" in system
    assert "a blessing rather than on an offer or a promise" in system
    # The written report consoles as well.
    assert "Console as well as describe" in system
    assert "it is the season turning and not their fault" in system
    assert "finish lighter than they started" in system
    # The law still stands in the written report.
    assert "licensed professional opinion" in system
    assert "Never claim accuracy" in system


def test_the_paid_continuation_closes_the_way_the_reading_closes(birth_payload):
    note = flat(prompts.build_continuation_instructions(chart_of(birth_payload)))
    assert "the relief that lifts the weight" in note
    assert "close the way the reading closes" in note
    assert "the one line they will repeat, the blessing" in note
    assert "without a pitch" in note


# ---------------------------------------------------------------------------
# The word itself
# ---------------------------------------------------------------------------

def test_no_screen_or_prompt_calls_it_a_prescription():
    """`prescription` reads as medical advice; the service says `move`."""
    files = [REPO / "prompts.py", *(REPO / "templates").rglob("*.")]
    files = [path for path in files if path.is_file()]
    for path in files:
        assert "prescription" not in path.read_text(encoding="utf-8").lower(), path
    for name in ("static/consult.js", "static/landing.js"):
        text = (REPO / name).read_text(encoding="utf-8")
        assert "prescription" not in text.lower(), name
    # README may name the word when it explains why it was dropped.


def test_the_five_minute_copy_sells_the_move(birth_payload):
    """The paid opening hands the floor over; the upsell copy still sells the move."""
    opening = flat(prompts.build_greeting_instruction(None, chart_of(birth_payload)))
    assert "what would you like to know?" in opening
    consult = (REPO / "templates/consult.html").read_text(encoding="utf-8")
    flat_consult = flat(consult)
    assert "the exact move for the month that asks the most" in flat_consult.lower()
    assert "the move, the two date windows" in flat_consult


# ---------------------------------------------------------------------------
# The pages and the mails
# ---------------------------------------------------------------------------

def test_the_report_email_ends_on_the_warm_word_and_the_brand_line():
    import notify

    _, text, html = notify.report_email(
        {}, {"headline": "Quiet steel", "summary": "A chart of quiet steel", "sections": []},
        "https://k-saju-voice.onrender.com/report/abc", "K-Saju")
    assert notify.CONSOLATION in text and notify.CONSOLATION in html
    assert notify.BRAND_LINE in text and notify.BRAND_LINE in html
    # The consolation comes before the link, and the legal line stays in the mail.
    assert text.index(notify.CONSOLATION) < text.index("Full report:")
    assert "not medical, legal or financial advice" in text
    assert "seasons turn, and you turn with them" in text


def test_the_pages_carry_the_same_warm_identity(client):
    """The warmth is now kept where it is read in full — the report and the mail —
    while the first screen opens on the verdict instead of the letter."""
    body = client.get("/").text
    hook = " ".join(body[body.index('id="hook"'):body.index('class="hook-aside"')].split())
    assert "Your 2027 has two turning-point months" in hook
    assert "You should leave lighter than you came" not in hook
    assert "Your warm friend, looking ahead to a brighter future" not in hook
    # The old money-driven hook is gone, and so is the fear it sold.
    assert "When does your luck" not in body and "2027 Warning" not in body
    report_page = (REPO / "templates/report.html").read_text(encoding="utf-8")
    assert "A last word before you go" in report_page
    assert "looking ahead to a brighter future" in report_page


def test_the_report_mail_says_what_kind_of_service_this_is():
    import notify

    _, text, _ = notify.report_email({}, {"headline": "h", "summary": "s", "sections": []},
                                     "https://k-saju-voice.onrender.com/report/x", "K-Saju")
    assert notify.KIND_LINE in text
    assert "kind saju" in text and "never sell fear" in text


def test_the_landing_says_the_difference_out_loud(client):
    body = flat(client.get("/").text)
    assert "We do not sell fear here" in body
    assert "선한 사주 · kind saju" in body
    assert "No threats, ever" in body
    assert "A place to come back to" in body


def test_the_report_mail_ends_on_a_letter_to_the_person():
    import notify

    _, text, html = notify.report_email(
        {"input": {"name": "Mina"}},
        {"headline": "h", "summary": "s", "sections": []},
        "https://k-saju-voice.onrender.com/report/x", "K-Saju")
    assert "Dear Mina," in text and "Dear Mina," in html
    assert "the tiredness you feel is not a flaw in you" in text
    assert "the year ahead is not a verdict on you; it is weather" in text
    assert "You do not have to be strong in this one." in text
    assert "come back and tell us how it went" in text
    # The letter is the last thing before the link, and a nameless buyer is still addressed.
    assert text.index("Dear Mina,") < text.index("Full report:")
    _, nameless, _ = notify.report_email({}, {"headline": "h", "summary": "s", "sections": []},
                                         "https://x/report/y", "K-Saju")
    assert "Dear friend," in nameless
