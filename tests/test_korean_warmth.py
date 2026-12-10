"""The paid five minutes: Korean warmth, an open hit, and a line worth repeating.

The user's brief for this reading was three things at once — it has to land on the
person ("that is exactly it"), it has to sound Korean and warm rather than like a
horoscope, and it has to leave them wanting to pass it on without ever being sold
to. These tests pin the wording the model is actually given, so a later edit
cannot quietly turn the reading back into event predictions, a Western analysis,
or a pitch with a blessing taped to the end.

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
    "say once and casually that you are an AI K-Saju reader",
    "Not a licensed",
    "Never say the reading is \"accurate\", \"guaranteed\"",
    "No guarantees about the future",
    "Never predict death",
    "self-harm",
    "under 18",
)


def chart_of(payload, concern: str = "general"):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


def flat(text: str) -> str:
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# 정 and 한: the reading sounds like a Korean reader, not a horoscope column
# ---------------------------------------------------------------------------

def test_the_paid_reading_is_read_in_the_korean_register(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# 정 and 한 — the room you are reading in" in text
    assert "정 (jeong)" in text and "한 (han)" in text
    # The years someone carried quietly are what a Korean reading honours.
    assert "Know the years they carried quietly" in text
    assert "the one everybody leans on" in text
    # Balance, not fate: steady an over-full energy, open a shut one.
    assert "기운을 눌러주거나 틔워주는" in text
    # A knot is not a fault and never grounds for cutting someone off.
    assert "인연의 결" in text
    assert "never tell them to cut someone off" in text
    # One Korean word spoken aloud, glossed in the same breath.
    assert "At most one Korean word spoken aloud" in text
    assert "gloss it in the same breath, and never repeat it" in text


def test_the_old_comfort_is_never_a_warning_or_a_sale(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "액땜" in text
    assert "never as a warning about what is coming" in text
    assert "never as a reason to spend money, make a decision or do a ritual" in text
    # Warmth may not become a sales lever either.
    assert "Warmth and expectations must never be used to sell" in text


# ---------------------------------------------------------------------------
# The open hit: precise about the inside, silent about the outside
# ---------------------------------------------------------------------------

def test_the_reading_is_a_mirror_not_a_map(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# The mirror, not the map" in text
    assert "The chart gives the inner weather; they supply the story" in text
    # The one thing it may never do is claim the event.
    assert "Never name the event, the person, the amount, the diagnosis or the outcome" in text
    # Two ways it shows up, then ask which one is theirs.
    assert "there are two ways this shows up — which is yours?" in text
    # Give their own words back, sharper, without adding a fact.
    assert "Use their words, then hand them back a sharper version" in text
    assert "Never add a fact they did not give you" in text
    # The test every sentence has to pass before it is spoken.
    assert "could they nod before they could argue?" in text
    # Vague is not the goal; precise about the feeling is.
    assert "Being open is not being vague" in text
    # And the calculated dates stay the exception that may be said plainly.
    assert "those were calculated, so say them plainly" in text


def test_how_did_you_know_is_answered_without_magic(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "\"How did you know?\"" in text
    assert "without a claim of magic" in text
    assert "tell me if I am reading it wrong" in text


def test_the_five_minutes_have_a_mirror_beat_and_a_close_beat(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    head, shape = text.split("# The shape of the five minutes", 1)
    assert "2. The mirror" in shape
    assert "5. Close: lift the weight first" in shape
    # The opening still pays the month off first, but never as an event.
    assert "what it will ask of them on the inside" in shape
    assert "never an event" in shape


# ---------------------------------------------------------------------------
# The close: a line they will repeat, and no referral ask
# ---------------------------------------------------------------------------

def test_the_close_leaves_a_line_worth_repeating(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# The close — leave them with a line they will repeat" in text
    assert "short enough to text to a friend" in text
    assert "the one who carries it quietly" in text
    # The blessing is two short sentences and not a prediction.
    assert "A blessing is not a flourish and not a prediction" in text
    # The ending is not a second pitch.
    assert "the ending is not a pitch" in text
    # A partner's chart is offered once, if they ask — never pushed.
    assert "궁합" in text
    assert "one sentence, no price, no pressure" in text


def test_the_reader_may_not_ask_for_a_share(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "Never ask them to share, review, rate or refer" in text
    assert "never mention a discount, a friend's code" in text
    # Recognition is not a lever either.
    assert "Recognition is not a lever either" in text


def test_an_ending_cut_by_the_clock_still_lands_on_the_blessing(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "let the relief and the blessing be the last thing they hear" in text


# ---------------------------------------------------------------------------
# 위안: the reading has to console, not only hit
# ---------------------------------------------------------------------------

def test_the_paid_reading_has_to_leave_them_lighter(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# 위안 — leave them lighter than you found them" in text
    # Being right is not the first duty of the five minutes.
    assert "the first duty of these five minutes is not to be right" in text
    assert "A reading that is accurate and leaves them heavier has failed" in text
    # The weight they carried alone is named without being asked for.
    assert "you have carried this on your own for a long time" in text
    # A hard month is named with the breath on the other side of it, in the same breath.
    assert "you will breathe again on the other side of it" in text
    assert "It is the season turning, and seasons turn" in text
    # No turn may end on the heavy part.
    assert "Do not end a turn on the heavy part" in text
    # The fault is taken away, and rest is allowed.
    assert "you were not late — you were carrying something" in text
    assert "you do not have to be strong in this one. Not this month" in text
    # Comfort is not flattery and not a promise.
    assert "Comfort is not flattery" in text
    assert "never promises an outcome" in text
    # The measure of the five minutes is relief.
    assert "The last thing they should feel is relief, not information" in text
    assert "I feel like I can breathe again" in text


def test_the_reader_is_on_their_side_and_leaves_the_door_warm(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    # A person in their corner, said out loud.
    assert "Be on their side out loud, like a person and not a service" in text
    assert "you are not carrying this on your own any more" in text
    assert "I am not alone with this" in text
    # Sincerity, not a brand voice.
    assert "Plain sincerity beats a clever line every time" in text
    assert "no slogans, no motivational quotes" in text
    # The door is left open for the month that is theirs — as company, not an offer.
    assert "Leave the door warm without selling the room" in text
    assert "they can come back and tell you how it went" in text
    assert "Say it as company, never as an offer" in text
    assert "no \"book now\", no package" in text
    assert "knowing where to come back to, and wanting to" in text


def test_the_close_lifts_the_weight_before_it_hands_the_line(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    close = text.split("# The close — leave them with a line they will repeat", 1)[1]
    assert close.index("Lift first") < close.index("Name the pattern in their own words")
    assert "you can put this down now — you have been carrying it long enough" in close
    shape = text.split("# The shape of the five minutes", 1)[1].split("# The close", 1)[0]
    assert "5. Close: lift the weight first" in shape
    assert "They should leave lighter than they came" in shape


def test_a_continuation_that_ends_the_reading_lifts_the_weight_too(birth_payload):
    note = flat(prompts.build_continuation_instructions(chart_of(birth_payload)))
    assert "the relief that lifts the weight" in note


def test_a_continuation_closes_the_way_the_reading_closes(birth_payload):
    note = flat(prompts.build_continuation_instructions(chart_of(birth_payload)))
    assert "close the way the reading closes" in note
    assert "the one line they will repeat, the blessing" in note
    assert "without a pitch" in note


# ---------------------------------------------------------------------------
# The material the hit is built from
# ---------------------------------------------------------------------------

def test_the_paid_reading_carries_the_hits_and_the_two_years_behind(birth_payload):
    """The paid five minutes was leaner than the free minute it follows."""
    chart = chart_of(birth_payload)
    text = prompts.build_master_instructions(chart)
    assert "THE TWO YEARS JUST BEHIND" in text
    assert saju.recent_pressure_line(chart) in text
    assert "THE QUICK HITS" in text
    for hit in saju.inner_patterns(chart):
        assert hit["line"] in text
    # Handed over once, not twice, when the free minute's own note is added.
    demo = prompts.build_demo_instructions(chart)
    assert demo.count("## THE TWO YEARS JUST BEHIND") == 1
    assert demo.count("## THE QUICK HITS") == 1
    assert demo.count("FREE ONE-MINUTE PREVIEW") == 1


def test_the_greeting_opens_with_a_warm_door_and_no_event(birth_payload):
    chart = chart_of(birth_payload)
    opening = prompts.build_greeting_instruction(None, chart)
    assert "what would you like to know?" in opening
    assert "answer only what they ask" in opening
    # Nothing is promised about what will happen, and no medical register creeps in.
    assert "prescription" not in opening
    assert "event that will happen" not in opening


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
# One identity: "Your warm friend, looking ahead to a brighter future"
# ---------------------------------------------------------------------------

def test_the_reader_knows_who_they_are_to_the_seeker():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "Your warm friend, looking ahead to a brighter future" in text
    assert "not a fortune teller who frightens people into listening" in text
    assert "the warm friend who happens to read charts" in text
    # The brighter direction is never sold as certainty.
    assert "\"Brighter\" never means \"certain\"" in text
    assert "Fear is never the takeaway" in text
    assert "the year ahead has more room in it than it feels like tonight" in text


def test_the_blessing_faces_them_at_a_brighter_direction(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "that the road ahead has a door in it" in text
    assert "a brighter direction than the one they arrived with" in text


def test_the_report_email_ends_on_the_warm_word_and_the_brand_line():
    import notify

    _, text, html = notify.report_email(
        {}, {"headline": "Quiet steel", "summary": "A chart of quiet steel", "sections": []},
        "https://k-saju-voice.onrender.com/report/abc", "K-Fortune")
    assert notify.CONSOLATION in text and notify.CONSOLATION in html
    assert notify.BRAND_LINE in text and notify.BRAND_LINE in html
    # The consolation comes before the link, and the legal line stays in the mail.
    assert text.index(notify.CONSOLATION) < text.index("Full report:")
    assert "not medical, legal or financial advice" in text
    assert "seasons turn, and you turn with them" in text


def test_the_pages_carry_the_same_warm_identity(client):
    body = flat(client.get("/").text)
    assert "Your warm friend, looking ahead to a brighter future" in body
    assert "You should leave lighter than you came" in body
    # The hope hook and the free-minute promise are untouched.
    assert "You have been carrying a lot" in body and "The first minute is free" in body
    # The old money-driven hook is gone.
    assert "When does your luck" not in body and "2027 Warning" not in body
    report_page = (REPO / "templates/report.html").read_text(encoding="utf-8")
    assert "A last word before you go" in report_page
    assert "looking ahead to a brighter future" in report_page


# ---------------------------------------------------------------------------
# The free minute carries the same concept from its first sentence
# ---------------------------------------------------------------------------

def test_the_free_minute_opens_like_a_friend(birth_payload):
    text = flat(prompts.build_demo_instructions(chart_of(birth_payload)))
    assert "Step 1 — seconds 0 to 20: warm first, then the nerve" in text
    assert "a warm friend, never a fortune teller opening with a fault" in text
    assert "as something they have carried, not something wrong with them" in text
    assert "the feeling that someone is finally on their side" in text
    # The harder month is never a threat: the good one is on the other side of it.
    assert "Say the harder month without a shred of fear" in text
    assert "is where you breathe again" in text
    # The close leaves them steadied, never warned — and without a fixed comfort formula.
    assert "No fixed comfort line" in text


def test_a_turn_is_the_master_s_reading_of_this_chart(birth_payload):
    """The pattern the owner asked for: the chart's evidence and its timing, then the
    one move — and never a reassurance line glued onto the end of every answer."""
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# Answer what they ask — and only what they ask" in text
    # The old per-turn formula is gone, lock, stock and closing line.
    assert "The turn has exactly two pieces" not in text
    assert "don't worry, you are okay" not in text
    assert "this is a season, not a verdict" not in text
    assert "Never end a turn with a formula" in text
    # In its place: the master's four moves, in order.
    assert "# The master's reading — 원국, 시기, 한 수" in text
    for move in ("원국", "작용", "시기", "한 수"):
        assert move in text, move
    assert "Name the character, name the element, name the date, give the one move" in text
    assert "Never volunteer an extra reading" in text


def test_the_free_minute_opening_and_cues_speak_the_same_way(birth_payload):
    opening = prompts.build_demo_opening()
    assert "glad they came" in opening
    cues = prompts.demo_cues(chart_of(birth_payload))
    assert "no fear in it at all" in cues["step2"]
    assert "No fixed comfort line" in cues["step3"]


# ---------------------------------------------------------------------------
# 선한 사주 — the difference: no fear is ever sold
# ---------------------------------------------------------------------------

def test_the_reader_will_not_sell_fear(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# 선한 사주 — the difference you are here to make" in text
    assert "Most fortune telling sells a little fear and then sells the cure for it" in text
    assert "Never sell the problem" in text
    assert "No \"bad luck\", no \"dangerous month\"" in text
    assert "Never make money the next step to peace" in text
    assert "If these five minutes are enough, that is a good outcome" in text
    # The measure: would they send a friend here on their worst day?
    assert "would they send a friend here on that friend's worst day?" in text


def test_the_report_mail_says_what_kind_of_service_this_is():
    import notify

    _, text, _ = notify.report_email({}, {"headline": "h", "summary": "s", "sections": []},
                                     "https://k-saju-voice.onrender.com/report/x", "K-Fortune")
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
        "https://k-saju-voice.onrender.com/report/x", "K-Fortune")
    assert "Dear Mina," in text and "Dear Mina," in html
    assert "the tiredness you feel is not a flaw in you" in text
    assert "the year ahead is not a verdict on you; it is weather" in text
    assert "You do not have to be strong in this one." in text
    assert "come back and tell us how it went" in text
    # The letter is the last thing before the link, and a nameless buyer is still addressed.
    assert text.index("Dear Mina,") < text.index("Full report:")
    _, nameless, _ = notify.report_email({}, {"headline": "h", "summary": "s", "sections": []},
                                         "https://x/report/y", "K-Fortune")
    assert "Dear friend," in nameless


def test_the_reader_ends_on_a_line_worth_keeping(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "The very last thing you say is a message, not a summary" in text
    assert "whatever this year does, you are not doing it alone" in text
