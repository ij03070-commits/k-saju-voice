"""The pages a search for BaZi should land on.

A visitor who types "bazi calculator" or "2027 fire goat" into Google has not
heard of K-Saju. These pages meet them with the thing they asked for — a real
Four Pillars chart, the ten day masters, the twelve months of 丁未 — and only
then offer the five minutes. So the writing here is a guide first and a pitch
second, and every number it prints (a ten god, a month's start, a branch) is
calculated by ``saju.py`` rather than typed by hand: the same engine the free
chart and the paid reading run on, so a page can never disagree with the chart
it sends people to.

The day master pages read the 2027 year stem (丁) and the year branch's main
hidden stem (己) against each of the ten stems through ``saju.ten_god``. The
2027 month table is ``saju.sewoon_months(2027)`` — the jeol boundaries the
chart itself uses. Nothing on these pages names a month for a *person*: which
2027 month presses or opens is the one thing the free chart seals, and it stays
sealed here.
"""

from __future__ import annotations

import json
from typing import Any

import saju

# ---------------------------------------------------------------------------
# Shared copy
# ---------------------------------------------------------------------------

FREE_CTA = "/#chart"
PAID_CTA = "/#pricing"
COUPLE_CTA = "/?mode=couple#chart"
# Where a guide page's chart buttons go: the one-field tool page. The guide
# reader has a date in hand; the home page's chart card (/#chart) asks seven
# questions 17,000px down a 1.6MB page, while /bazi-calculator is one date
# (everything else folded) with the one-tap sample right under it, and the
# same free reading card, 60-second chat and $4.99 doors.
CHART_TOOL_CTA = "/bazi-calculator"
# A guide's topbar "Start a 60-second free chat": the home hero in its
# free-chat mode (from=demo), which asks for one date and opens the typed
# 60-second room straight away — the label's promise, not another chart card.
FREE_CHAT_ENTRY = "/?from=demo#hook"


def _ten_god(day_stem: str, other_stem: str) -> dict[str, str]:
    english, korean = saju.ten_god(day_stem, other_stem)
    return {
        "english": english,
        "korean": korean,
        "hanja": saju.TEN_GOD_HANJA.get(korean, ""),
        "meaning": saju.TEN_GOD_MEANING.get(korean, ""),
    }


def _monogram(stem: str) -> str:
    return f"{stem}"


# ---------------------------------------------------------------------------
# The ten day masters
# ---------------------------------------------------------------------------
# Each entry is the tradition's picture of the stem, said plainly and without
# a promise: how the type tends to move, love, work — and what the Fire Goat
# year adds, read through the ten god the engine computes.

DAY_MASTERS: list[dict[str, Any]] = [
    {
        "slug": "jia-wood",
        "stem": "甲",
        "korean": "갑",
        "roman": "Jia",
        "pinyin": "Jiǎ",
        "element": "Wood",
        "polarity": "Yang",
        "image": "the tall tree",
        "one_line": "Yang Wood — the tall tree: upright, visible from a distance, slow to bend.",
        "nature": (
            "<p>A Jia day master is the tall tree in the middle of the field: straight, "
            "patient, and impossible to miss. People with this stem tend to be principled "
            "and dependable, the ones others lean on before anyone asks. Growth is their "
            "instinct — a project started, a standard held, a family carried — and they "
            "would rather be useful for thirty years than brilliant for one season.</p>"
            "<p>The shadow is stiffness. A tree that will not bend in a storm loses branches, "
            "and Jia people can hold a position long after the position has stopped serving "
            "them. They also find it genuinely hard to ask for help: the tree does not "
            "imagine needing the gardener.</p>"
        ),
        "love": (
            "Jia loves like shelter — steady, protective, a little formal. They show love by "
            "building something: a home, a plan, a reliable Monday. They are not the type to "
            "guess what you want; tell them plainly and they will move a mountain. What they "
            "need back is respect for their independence and a partner who does not test "
            "their loyalty with games."
        ),
        "work": (
            "At work Jia is the backbone: leading, holding a quality line, starting something "
            "that has to last. They are slower in a fast pivot and better at the long build. "
            "Paired with a flexible colleague — often a Yi or Gui chart — they get both the "
            "trunk and the reach."
        ),
        "year_note": (
            "丁 is the Hurting Officer to a Jia day master, and 2027 is a year that asks Jia "
            "to speak. Output years reward the thing you have been quietly good at: teaching "
            "it, publishing it, saying the sentence you usually swallow. 未 carries 己, the "
            "Direct Wealth stem, underneath — the ground the tree stands in. The tradition "
            "reads 未 as the storehouse of Wood, so what a Jia chart plants in 2027 is kept "
            "rather than spent."
        ),
        "year_caution": (
            "傷官 sharpens the tongue along with the mind. In a year like this the argument "
            "you win can cost more than the point it proves."
        ),
    },
    {
        "slug": "yi-wood",
        "stem": "乙",
        "korean": "을",
        "roman": "Yi",
        "pinyin": "Yǐ",
        "element": "Wood",
        "polarity": "Yin",
        "image": "the vine and the flower",
        "one_line": "Yin Wood — the vine and the flower: flexible, graceful, hard to uproot.",
        "nature": (
            "<p>A Yi day master is the vine rather than the tree: it does not win by standing "
            "straight, it wins by finding the way through. Yi people tend to be graceful, "
            "perceptive and quietly persistent — the ones who adapt to a room in a minute and "
            "are still there when the weather changes. Their strength looks like softness "
            "until you try to remove them.</p>"
            "<p>The shadow is over-accommodation. A vine that bends to every trellis can lose "
            "track of which shape was its own, and Yi people sometimes agree their way into a "
            "life they did not choose.</p>"
        ),
        "love": (
            "Yi loves by adjusting — reading the room, remembering the small thing, making the "
            "evening easier. They want to be chosen, not managed, and they wilt faster under "
            "criticism than under distance. Say the appreciative sentence out loud; they will "
            "hear it for a week."
        ),
        "work": (
            "At work Yi is the diplomat and the connector: negotiation, partnership, design, "
            "anything that needs taste and timing. They are at their best beside a clear "
            "structure — the trellis matters — and at their worst in a role that rewards only "
            "bluntness."
        ),
        "year_note": (
            "丁 is the Eating God to a Yi day master: easy output, craft, comfort, the pleasure "
            "of doing a thing well and feeding people with it. 未's 己 is the Indirect Wealth "
            "stem — money and opportunity arriving through contacts and movement rather than "
            "a single salary line. 2027 tends to reward a Yi chart that shows its work in "
            "public: the dish, the design, the small business with a face."
        ),
        "year_caution": (
            "食神 is generous with comfort; a year of easy enjoyment can quietly postpone the "
            "harder thing. Choose one thing to finish before the autumn."
        ),
    },
    {
        "slug": "bing-fire",
        "stem": "丙",
        "korean": "병",
        "roman": "Bing",
        "pinyin": "Bǐng",
        "element": "Fire",
        "polarity": "Yang",
        "image": "the sun",
        "one_line": "Yang Fire — the sun: warm, open, impossible to keep indoors.",
        "nature": (
            "<p>A Bing day master is the sun: it does not choose whom to warm. Bing people tend "
            "to be open, generous and expressive, the ones who fill a room and mean it. They "
            "are direct to the point of transparency — what you see is the whole weather — and "
            "they would rather be seen doing something than admired for nothing.</p>"
            "<p>The shadow is that the sun also sets. Bing can burn hot on a new thing and "
            "lose interest once the light moves on, and their need to be seen can make a quiet "
            "partner feel invisible.</p>"
        ),
        "love": (
            "Bing loves in daylight: they declare it, celebrate it, and expect you to enjoy "
            "being adored in public. They are loyal and warm, but they need a partner who does "
            "not ask them to dim. The hard moment is not conflict — it is being taken for "
            "granted."
        ),
        "work": (
            "At work Bing is the front of the room: launch, pitch, host, inspire. They are "
            "excellent at starting and visible momentum, and they need a finisher beside them "
            "for the long maintenance."
        ),
        "year_note": (
            "丁 is the Rob Wealth stem to a Bing day master: a second fire in the sky, which "
            "the tradition reads as peers, shared resources and friendly rivalry. 2027 tends "
            "to put Bing people in company — partnerships, teams, a circle where money and "
            "credit move between friends. 未's 己 is the Hurting Officer: expression with an "
            "edge, the wish to change the terms of a role rather than merely fill it."
        ),
        "year_caution": (
            "劫財 is generous with other people's money as well as its own. In a shared year, "
            "write the split down before the friendship needs it."
        ),
    },
    {
        "slug": "ding-fire",
        "stem": "丁",
        "korean": "정",
        "roman": "Ding",
        "pinyin": "Dīng",
        "element": "Fire",
        "polarity": "Yin",
        "image": "the lamp and the candle",
        "one_line": "Yin Fire — the lamp: a small warm light kept for one room.",
        "nature": (
            "<p>A Ding day master is the lamp, not the sun. It does not light the whole field; "
            "it lights the table where someone is reading. Ding people tend to be attentive, "
            "intuitive and refined — they notice the mood before the words, remember what you "
            "said last winter, and warm one room completely.</p>"
            "<p>The shadow is that a lamp worries about wind. Ding can hold warmth inside "
            "until it becomes anxiety, and indifference hurts them more than argument does.</p>"
        ),
        "love": (
            "Ding loves in the small hours — the remembered detail, the tea already made, the "
            "text that arrives at the right minute. They are devoted and private, and they "
            "need to be noticed without having to ask twice. A partner who values quiet "
            "attention over grand gestures will feel rich with a Ding."
        ),
        "work": (
            "At work Ding is the specialist and the closer: the careful craft, the client who "
            "trusts one person, the light that makes a room usable. They do their best work "
            "with a little autonomy and a great deal of appreciation."
        ),
        "year_note": (
            "2027's year stem is 丁 — the same as this day master — so a Ding chart meets a "
            "Friend stem (比肩) all year: peers, colleagues, the self standing beside itself. "
            "The tradition reads it as a year of company and self-reliance at once: you are "
            "surrounded, and you are still the one holding the lamp. 未's 己 is the Eating God "
            "to Ding — craft, food, comfort, the enjoyment of doing a thing well."
        ),
        "year_caution": (
            "Two flames close together compete for the same air. Let a peer be a peer rather "
            "than a rival, and the year gets warmer instead of smokier."
        ),
    },
    {
        "slug": "wu-earth",
        "stem": "戊",
        "korean": "무",
        "roman": "Wu",
        "pinyin": "Wù",
        "element": "Earth",
        "polarity": "Yang",
        "image": "the mountain",
        "one_line": "Yang Earth — the mountain: steady, protective, slow to move.",
        "nature": (
            "<p>A Wu day master is the mountain: it does not hurry, and it does not disappear. "
            "Wu people tend to be reliable, grounded and protective, the ones a family or a "
            "team organises itself around. They keep commitments long past the point where "
            "others would renegotiate, and their calm is not indifference — it is mass.</p>"
            "<p>The shadow is immovability. A mountain can be the last to notice that the road "
            "moved, and Wu people sometimes carry a burden for years because putting it down "
            "would mean admitting it was heavy.</p>"
        ),
        "love": (
            "Wu loves like a wall around you: they show up, they stay, they fix the thing "
            "before you mention it. Words are not their language; presence is. They need a "
            "partner who reads reliability as romance."
        ),
        "work": (
            "At work Wu is the operator and the trustee: operations, property, a department "
            "that must not wobble. They are excellent at holding a system together and can be "
            "slow in a market that rewards quick reinvention."
        ),
        "year_note": (
            "丁 is the Direct Resource stem to a Wu day master: support, mentors, credentials, "
            "a season that rewards preparation. 2027 tends to be a year for study, paperwork "
            "finished, a qualification, or a senior person who opens a door. 未's 己 is the "
            "Rob Wealth stem — peers and shared resources under the mountain's feet, and the "
            "question of who carries what."
        ),
        "year_caution": (
            "正印 is generous with preparation and stingy with action. A plan that is still "
            "being perfected in December was the risk all along."
        ),
    },
    {
        "slug": "ji-earth",
        "stem": "己",
        "korean": "기",
        "roman": "Ji",
        "pinyin": "Jǐ",
        "element": "Earth",
        "polarity": "Yin",
        "image": "the garden soil",
        "one_line": "Yin Earth — the garden soil: patient, fertile, attentive to what grows.",
        "nature": (
            "<p>A Ji day master is the soil of a garden: unglamorous and absolutely necessary. "
            "Ji people tend to be practical, nurturing and detail-aware — they keep the "
            "household running, remember the appointment, and grow other people's ideas "
            "better than most people grow their own.</p>"
            "<p>The shadow is over-giving. Soil that is asked to grow everything eventually "
            "needs fallow time, and Ji people often notice their own exhaustion last.</p>"
        ),
        "love": (
            "Ji loves by tending: your mother's birthday remembered, the fridge stocked, the "
            "small crisis quietly absorbed. They want steadiness and reciprocity; a partner "
            "who only takes will be fed for a long time before Ji says a word about it."
        ),
        "work": (
            "At work Ji is the person who makes the process work: coordination, care, "
            "hospitality, the unglamorous middle of a project. They are trusted with detail "
            "and should be trusted with more credit."
        ),
        "year_note": (
            "丁 is the Indirect Resource stem to a Ji day master: intuition, unconventional "
            "learning, paperwork, and the need for rest between efforts. 未 is 己's own "
            "branch — the year doubles this day master's element, which the tradition reads as "
            "a year of peers, equals and the question of whose garden you are tending. 2027 "
            "tends to reward a Ji chart that protects its own soil."
        ),
        "year_caution": (
            "偏印 can turn insight into circling. Give the intuition a deadline and it becomes "
            "work; leave it open and it becomes worry."
        ),
    },
    {
        "slug": "geng-metal",
        "stem": "庚",
        "korean": "경",
        "roman": "Geng",
        "pinyin": "Gēng",
        "element": "Metal",
        "polarity": "Yang",
        "image": "the blade",
        "one_line": "Yang Metal — the blade: direct, decisive, allergic to vagueness.",
        "nature": (
            "<p>A Geng day master is raw metal before it becomes anything: heavy, honest, and "
            "capable of a very clean edge. Geng people tend to be decisive, loyal and "
            "justice-minded. They say the true thing at the table, they defend the person who "
            "is not in the room, and they would rather be disliked than vague.</p>"
            "<p>The shadow is bluntness. A blade does not intend to cut, but it does, and Geng "
            "people can mistake a strong opinion for a fact.</p>"
        ),
        "love": (
            "Geng loves like a promise: plain, kept, defended. They are not flowery and they do "
            "not play games; they show up and they mean it. What they need is honesty — a "
            "partner who says the thing directly rather than signalling it."
        ),
        "work": (
            "At work Geng is the decider: crisis, restructuring, a decision that has been "
            "avoided for months. They are excellent where clarity is the scarce resource and "
            "less comfortable where tact is."
        ),
        "year_note": (
            "丁 is the Direct Officer stem to a Geng day master — the fire that tempers the "
            "blade. 2027 tends to bring structure, duty, reputation and being trusted with "
            "responsibility: a title, a rule to uphold, a standard someone expects you to "
            "meet. 未's 己 is the Direct Resource: the support and credentials that make the "
            "appointment stick."
        ),
        "year_caution": (
            "正官 is a good master and a demanding one. An obligation accepted this year can "
            "define the next several — read the terms, not just the honour."
        ),
    },
    {
        "slug": "xin-metal",
        "stem": "辛",
        "korean": "신",
        "roman": "Xin",
        "pinyin": "Xīn",
        "element": "Metal",
        "polarity": "Yin",
        "image": "the jewel",
        "one_line": "Yin Metal — the jewel: precise, discerning, made by pressure and polish.",
        "nature": (
            "<p>A Xin day master is the finished jewel: small, exact, and aware of every flaw "
            "in its own setting. Xin people tend to be discerning, elegant and precise. They "
            "notice the crooked frame, the wrong word, the cheap finish — and they care, "
            "because quality is how they say respect.</p>"
            "<p>The shadow is comparison. A jewel can spend its life measuring itself against "
            "the next case, and Xin people can turn that eye on themselves more harshly than "
            "they ever turn it on anyone else.</p>"
        ),
        "love": (
            "Xin loves with taste: the exact gift, the exact sentence, the evening planned to "
            "the minute. They are sensitive to being handled carelessly and will go quiet "
            "rather than complain. Precision is affection; notice it."
        ),
        "work": (
            "At work Xin is the craftsperson and the editor: the detail that makes a thing "
            "premium, the review that catches what everyone missed. They should be paid for "
            "taste, not only for hours."
        ),
        "year_note": (
            "丁 is the Seven Killings stem to a Xin day master — pressure with a purpose. The "
            "tradition's picture is the jewel in the fire: heat that polishes rather than "
            "breaks when it is paced. 2027 tends to bring competition, deadlines and a test of "
            "nerve, and the chart's job is to make sure the fire is a workshop, not a furnace. "
            "未's 己 is the Indirect Resource: intuition, rest, and an unconventional way of "
            "learning what the year is teaching."
        ),
        "year_caution": (
            "七殺 rewards a steady hand and punishes a rushed one. In a pressure year, the "
            "schedule is a form of self-respect."
        ),
    },
    {
        "slug": "ren-water",
        "stem": "壬",
        "korean": "임",
        "roman": "Ren",
        "pinyin": "Rén",
        "element": "Water",
        "polarity": "Yang",
        "image": "the ocean and the river",
        "one_line": "Yang Water — the river: expansive, adaptable, always on the way somewhere.",
        "nature": (
            "<p>A Ren day master is a river with the sea in mind: wide, mobile, and hard to "
            "corner. Ren people tend to be adaptable, socially fluid and big-picture. They make "
            "friends across rooms, find the route around an obstacle, and think in systems "
            "rather than steps.</p>"
            "<p>The shadow is evasiveness. Water that goes around everything can end up "
            "somewhere it did not choose, and Ren people sometimes mistake motion for "
            "progress.</p>"
        ),
        "love": (
            "Ren loves like a current: generous, moving, occasionally hard to hold. They are "
            "warm company and dislike being pinned; what looks like distance is often just "
            "flow. A partner with their own riverbank keeps a Ren close longer than a dam does."
        ),
        "work": (
            "At work Ren is the networker and the strategist: markets, partnerships, anything "
            "that moves between places. They need a container — a budget, a deadline, a "
            "co-founder — or the river spreads."
        ),
        "year_note": (
            "丁 is the Direct Wealth stem to a Ren day master: steady work and steady money, "
            "salary and savings, the promise kept. 未's 己 is the Direct Officer: earth that "
            "banks the river — structure, duty, a role with a name. 2027 tends to be a year "
            "where a Ren chart's plans get a schedule and a signature, which is usually the "
            "thing they were missing."
        ),
        "year_caution": (
            "財官 together are the classic working year, and the classic over-commitment. "
            "Take the second yes slowly."
        ),
    },
    {
        "slug": "gui-water",
        "stem": "癸",
        "korean": "계",
        "roman": "Gui",
        "pinyin": "Guǐ",
        "element": "Water",
        "polarity": "Yin",
        "image": "rain, dew and mist",
        "one_line": "Yin Water — rain: quiet, perceptive, everywhere before anyone notices.",
        "nature": (
            "<p>A Gui day master is rain: soft enough to enter anything, patient enough to "
            "change the shape of stone. Gui people tend to be perceptive, imaginative and "
            "empathetic. They notice what is not being said, they remember moods, and they "
            "have a private world that is much larger than their small talk.</p>"
            "<p>The shadow is withdrawal. Rain that is never allowed to fall becomes fog, and "
            "Gui people can disappear into their own weather rather than say the difficult "
            "sentence.</p>"
        ),
        "love": (
            "Gui loves quietly and completely: the small kindness, the unasked glass of water, "
            "the message you needed at the exact moment. They need safety before words, and "
            "they need a partner who does not mistake quiet for absence."
        ),
        "work": (
            "At work Gui is the intuition and the research: the pattern nobody else saw, the "
            "careful note, the writing that makes a hard thing clear. They do their best work "
            "with a little solitude and a clear brief."
        ),
        "year_note": (
            "丁 is the Indirect Wealth stem to a Gui day master: opportunity that arrives "
            "through movement and contacts, money that also moves out. 未's 己 is the Seven "
            "Killings — pressure with a purpose. 2027 tends to ask a Gui chart to handle "
            "opportunity under a deadline: good for a new client, a move, a gamble that is "
            "actually a calculation."
        ),
        "year_caution": (
            "偏財 and 七殺 together are exciting and expensive. Decide in advance what you "
            "will not spend, and the year's opportunities stay opportunities."
        ),
    },
]

# The 2027 year pillar the pages talk about, straight from the engine.
YEAR_STEM = "丁"
YEAR_BRANCH = "未"
YEAR_BRANCH_MAIN_HIDDEN = "己"     # 未 holds 己 丁 乙; 己 is its main stem
YEAR_LABEL = "2027 丁未"
YEAR_ANIMAL = "Fire Goat"
YEAR_MONTHS = saju.sewoon_months(2027)

for _m in DAY_MASTERS:
    _m["year_god"] = _ten_god(_m["stem"], YEAR_STEM)
    _m["branch_god"] = _ten_god(_m["stem"], YEAR_BRANCH_MAIN_HIDDEN)

DAY_MASTER_BY_SLUG = {m["slug"]: m for m in DAY_MASTERS}


# ---------------------------------------------------------------------------
# Small HTML builders
# ---------------------------------------------------------------------------

def _day_master_table(link: bool = True) -> str:
    rows = []
    for m in DAY_MASTERS:
        name = (f'<a href="/day-master/{m["slug"]}">{m["roman"]} {m["stem"]}</a>'
                if link else f'{m["roman"]} {m["stem"]}')
        rows.append(
            "<tr>"
            f"<th scope=\"row\">{name}<br><span class=\"seo-dim\">{m['polarity']}"
            f" {m['element']} · {m['image']}</span></th>"
            f"<td><span class=\"seo-cell-label\">2027 stem 丁</span>"
            f"{m['year_god']['english']} <span class=\"seo-hanja\">{m['year_god']['hanja']}</span>"
            f"<br><span class=\"seo-dim\">{m['year_god']['korean']}</span></td>"
            f"<td><span class=\"seo-cell-label\">未's 己</span>"
            f"{m['branch_god']['english']} <span class=\"seo-hanja\">{m['branch_god']['hanja']}</span></td>"
            "</tr>")
    return (
        '<div class="seo-table-wrap"><table class="seo-table">'
        "<thead><tr><th scope=\"col\">Day master</th>"
        "<th scope=\"col\">2027 stem 丁</th><th scope=\"col\">未's 己</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def _short_date(iso: str) -> str:
    """2027-02-04 -> 4 Feb; a boundary that crosses into 2028 keeps its year."""
    year, month, day = iso.split("-")
    label = f"{int(day)} {('Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec')[int(month)-1]}"
    return label if year == "2027" else f"{label} {year}"


def _month_span(month: dict[str, Any]) -> str:
    """4 Feb → 6 Mar 2027, and both years at the turn into 2028."""
    start, end = month["starts"], month["ends"]
    if start[:4] != end[:4]:
        return f"{_short_date(start)} → {_short_date(end)}"
    return f"{_short_date(start)} → {_short_date(end)} {start[:4]}"


def _month_table() -> str:
    rows = []
    for month in YEAR_MONTHS:
        rows.append(
            "<tr>"
            f"<th scope=\"row\">{month['hanja']} <span class=\"seo-dim\">{month['roman']}</span>"
            f"<br><span class=\"seo-dim\">{month['jeol_english']}</span></th>"
            f"<td class=\"seo-nowrap\">{_short_date(month['starts'])} → {_short_date(month['ends'])}</td>"
            f"<td>{month['animal']} · {month['season']}"
            f"<br><span class=\"seo-dim\">{month['element']}</span></td>"
            "</tr>")
    return (
        '<div class="seo-table-wrap"><table class="seo-table">'
        "<thead><tr><th scope=\"col\">Pillar</th><th scope=\"col\">Runs</th>"
        "<th scope=\"col\">Branch</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def _month_cards() -> str:
    cards = []
    for month in YEAR_MONTHS:
        cards.append(
            '<div class="seo-month">'
            f'<div class="seo-month-top"><span class="seo-hanja">{month["hanja"]}</span>'
            f'<span class="seo-dim">{month["roman"]}</span></div>'
            f'<div class="seo-month-date">{_month_span(month)}</div>'
            f'<p>{_month_note(month)}</p>'
            "</div>")
    return f'<div class="seo-months">{"".join(cards)}</div>'


# What each 2027 month adds, said by its element pair rather than by a verdict.
_MONTH_FLAVOUR = {
    "壬寅": "Water over Wood. The year opens on a growing month with a supply line: "
            "plans get watered, and the first push of the year is a forward one.",
    "癸卯": "Water over Wood, and a softer brush than 寅. Detail work, writing, the quiet "
            "preparation that later months will draw on.",
    "甲辰": "Wood over Earth. A month of visible growth with a foundation under it — the "
            "practical middle of spring, good for starting the thing that needs ground.",
    "乙巳": "Wood over Fire. The season turns warm: expression, meetings, the first "
            "outward push of the year.",
    "丙午": "Fire over Fire — the strongest fire month of 2027, and the year's own element "
            "at full strength. Visibility, speed, and the heat that makes people say the "
            "thing they meant to keep.",
    "丁未": "The year pillar repeated in its own month (丁未), at the height of late "
            "summer. Whatever the year is about, this is the month it says it twice.",
    "戊申": "Earth over Metal. The turn into autumn: consolidation, the harvest of what "
            "was built, and a cleaner, cooler tone.",
    "己酉": "Earth over Metal, exact and quiet. Detail, quality control, the correction "
            "that saves the quarter.",
    "庚戌": "Metal over Earth. A firm month: decisions, endings, and the discipline "
            "that late autumn asks for.",
    "辛亥": "Metal over Water. The year's current begins to run again — movement, travel, "
            "and plans that need a route rather than a push.",
    "壬子": "Water over Water, the strongest water month. Reflection, research, rest, and "
            "the private arithmetic of the year.",
    "癸丑": "Water over Earth. The last month of the saju year, cold and storing: what "
            "was not finished is now next year's material.",
}


def _month_note(month: dict[str, Any]) -> str:
    return _MONTH_FLAVOUR.get(month["hanja"], f"{month['element']} — a {month['season'].lower()} month.")


def _related_cards(paths: list[tuple[str, str, str]]) -> str:
    cards = []
    for href, label, note in paths:
        cards.append(
            f'<a class="seo-card" href="{href}">'
            f'<span class="seo-card-label">{label}</span>'
            f'<span class="seo-card-note">{note}</span>'
            '<span class="seo-card-go">Read →</span></a>')
    return f'<div class="seo-cards">{"".join(cards)}</div>'


def _mid_quick_form() -> str:
    """The guide's second birth-date field (2027-01-02 12:30).

    The top row takes a date on the first screen, but the paragraph that tells
    the reader to open their own chart ("Find your own chart" on the day-master
    guides, "Find yours in ten seconds" on the hub, "The months in words" on the
    2027 guide) sits 2,700–7,000px below it with nothing to press. This is the
    same one field and gold button, dropped right under that paragraph: the
    form still GETs to /bazi-calculator?dob=YYYY-MM-DD, and guide_quick.js
    wires every form.seo-quick-form on the page with the same date rules.
    """
    return (
        '<div class="seo-mid-quick">'
        '<form class="seo-quick-form seo-quick-mid" id="seoMidForm" action="/bazi-calculator" '
        'method="get" novalidate>'
        '<label class="seo-quick-lbl" for="seoMidDob">Your birth date</label>'
        '<div class="seo-quick-line">'
        '<input type="text" id="seoMidDob" name="dob" inputmode="numeric" autocomplete="bday" '
        'placeholder="YYYY-MM-DD" maxlength="10" required>'
        '<button class="btn btn-gold seo-quick-btn" type="submit" id="seoMidBtn">See my free chart →</button>'
        '</div>'
        '<span class="seo-quick-msg" id="seoMidMsg" role="status" aria-live="polite"></span>'
        '</form>'
        '</div>'
    )


def _offer_block(price: str, minutes: int, cta_href: str = FREE_CTA,
                 cta_label: str = "See my free chart first", two: bool = False) -> str:
    """The offer under a guide: the free chart first, the five minutes second.

    A couple page reads the two charts, so its copy says so — nothing is worse
    than a page for two people talking about "your chart" in the singular.
    """
    if two:
        intro = (
            "<p>Both charts are free and stay free — four pillars each, five elements, Ten Gods "
            "and ten-year luck pillars, no email and no card. The five minutes are the part a "
            "calculator cannot do: a warm Korean reader takes the two charts and says how you "
            "meet — where you feed each other and where you rub — out loud, in your language.</p>"
        )
        items = (f"<li>Your {minutes}-minute reading of the two of you — chat or voice</li>",
                 "<li>Your written report of both charts, in your language, with the 2027 months you share</li>",
                 "<li>A 2027 talisman (bujeok) cut for each of you</li>",
                 "<li>One payment, no subscription, no signup before the free charts</li>")
    else:
        intro = (
            "<p>The chart itself is free and stays free — four pillars, five elements, Ten Gods "
            "and your ten-year luck pillars, no email and no card. The five minutes are the part "
            "a calculator cannot do: a warm Korean reader takes the same chart and says what it "
            "means for you, out loud, in your language, and you can interrupt and ask.</p>"
        )
        items = (f"<li>Your {minutes}-minute 1:1 reading — chat or voice — type or talk</li>",
                 "<li>Your written 2027 report — the 12-month Go / Watch / Hold calendar, in your "
                 "language, on screen and emailed</li>",
                 "<li>Your 2027 talisman (bujeok) cut to your own chart</li>",
                 "<li>One payment, no subscription, no signup before the free chart</li>")
    # 2027-01-02 12:30: the same market line the drawn card carries above its
    # one $4.99 door — never naming anyone, no fake was-price — and the same
    # checkout facts (one-time, VAT at checkout, ways to pay, 7-day refund)
    # right in the guide's own offer, where the reader compares the price.
    anchor = (
        '<p class="seo-anchor">2027 BaZi reports: <b>$19–$25</b>, often non-refundable → here '
        f'<b>{price} once</b>: 5-min chat or voice reading, month-by-month 2027 report, custom talisman</p>'
    ) if not two else ""
    terms = (
        f'<p class="seo-offer-terms">{price} once · no signup, no subscription · local VAT may apply at checkout · '
        "card, PayPal, Apple/Google Pay · 7-day money-back guarantee</p>"
    ) if not two else ""
    return (
        '<div class="seo-offer">'
        '<div class="seo-offer-copy">'
        '<div class="eyebrow">The reading, after the chart</div>'
        f'<h2 class="seo-offer-title">{price} for a {minutes}-minute chat or voice reading</h2>'
        f"{intro}"
        f'<ul class="seo-offer-list">{"".join(items)}</ul>'
        f"{anchor}"
        '<div class="seo-cta-row">'
        f'<a class="btn btn-gold" href="{cta_href}">{cta_label}</a>'
        f'<a class="btn btn-ghost" href="{PAID_CTA}">Book the {minutes} minutes · {price}</a>'
        "</div>"
        f"{terms}"
        '<p class="seo-fine">A reading is for reflection and entertainment, not medical, '
        "legal, financial or psychological advice, and no outcome is promised.</p>"
        "</div>"
        "</div>"
    )


# ---------------------------------------------------------------------------
# The fourteen pages
# ---------------------------------------------------------------------------

def _page(path: str, *, title: str, description: str, kicker: str, h1: str, lead: str,
          fine: str, body: str, faqs: list[tuple[str, str]],
          related: list[tuple[str, str, str]], crumb: str,
          cta: tuple[str, str] | None = None, tool: str = "",
          hookline: str = "") -> dict[str, Any]:
    return {
        "path": path,
        "title": title,
        "description": description,
        "kicker": kicker,
        "h1": h1,
        "lead": lead,
        "fine": fine,
        # The two pages a visitor lands on with a birth date in hand draw the free
        # chart in place (tool = "calculator" | "compatibility"); every other
        # guide stays a guide and sends them to the chart with one press.
        "tool": tool,
        "hookline": hookline,
        "body": body,
        "faqs": [{"q": q, "a": a} for q, a in faqs],
        "related": related,
        "crumb": crumb,
        "cta": {"href": cta[0], "label": cta[1]} if cta else
               {"href": CHART_TOOL_CTA, "label": "See my free BaZi chart"},
        "chat_href": FREE_CHAT_ENTRY,
        "offer_cta": ("See my free chart first" if not cta else cta[1].replace("Get", "Open")
                      .replace("See", "Open")),
    }


HUB_RELATED = [
    ("/bazi-calculator", "Free BaZi calculator",
     "The four pillars, five elements, Ten Gods and ten-year luck — free, in plain words."),
    ("/bazi-compatibility", "BaZi compatibility",
     "Two charts read against each other: day masters, branches and the 2027 months you share."),
    ("/2027-fire-goat-bazi", "2027 Fire Goat (丁未)",
     "Every month of the year, with the solar-term date it starts on."),
    ("/day-master", "The ten day masters",
     "Which of the ten you are, and what 丁未 adds to each one."),
]

DAY_RELATED_HUBS = [
    ("/bazi-calculator", "Free BaZi calculator", "Find your day master in ten seconds."),
    ("/2027-fire-goat-bazi", "2027 Fire Goat (丁未)", "The year your day master meets 丁未."),
    ("/bazi-compatibility", "BaZi compatibility", "Your day master against a partner's."),
]


def _calculator_page() -> dict[str, Any]:
    body = (
        "<h2>What this calculator gives you free</h2>"
        "<p>No email, no card, no signup. Enter a birth date — add the hour if you know it — "
        "and the page draws the same chart the paid reading is built on:</p>"
        "<ul class=\"seo-list\">"
        "<li><b>The four pillars</b> (四柱) — year, month, day and hour, each a heavenly stem "
        "over an earthly branch, with the Hanja and the romanisation side by side.</li>"
        "<li><b>Your day master</b> (日干) — the stem of the day pillar, the character the "
        "whole chart is read from, marked on the card.</li>"
        "<li><b>The five elements balance</b> — how much Wood, Fire, Earth, Metal and Water "
        "your chart actually carries, and which one is thin.</li>"
        "<li><b>The Ten Gods</b> (十神) — the classical names for what each character is to "
        "you: Direct Officer, Eating God, Rob Wealth and the rest.</li>"
        "<li><b>Ten-year luck pillars</b> (大運) — the decade-by-decade timeline, with the "
        "cycle you are in now highlighted.</li>"
        "<li><b>A 2027 preview</b> — the year the chart is walking into, with the personal "
        "month left sealed (that is the one thing the five minutes open).</li>"
        "</ul>"
        "<h2>Why a BaZi calculator is not yet a reading</h2>"
        "<p>A calculator is an X-ray: it shows the structure, and it leaves the meaning to "
        "you. The best-known BaZi sites are genuinely good at the first job — piles of "
        "Hanja, hidden stems, branch interactions, a hundred years of luck pillars — and "
        "then the visitor is alone with a page of characters and no sentence that answers "
        "\"so what does this mean for me?\"</p>"
        "<p>This page does not pretend the chart is the reading. It gives you the chart, "
        "clearly, in plain words, with the Ten Gods named — and then it offers the part a "
        "calculator cannot do: a reader who takes that exact chart and talks it through "
        "with you for five minutes.</p>"
        "<h2>How the chart is calculated</h2>"
        "<p>Four things decide the eight characters, and each one is a place where free "
        "calculators quietly disagree:</p>"
        "<div class=\"seo-steps\">"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">1</span><div>"
        "<b>The year starts at 立春, not January 1.</b> The saju year turns at the Start of "
        "Spring solar term — 4 February 2027 for the Fire Goat year — so a January birthday "
        "usually belongs to the previous year's animal. This calculator compares the birth "
        "instant against the solar-term instant itself, not against a date.</div></div>"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">2</span><div>"
        "<b>The month is a solar term, not a calendar month.</b> Each of the twelve saju "
        "months opens at a jeol (節) — 立春, 驚蟄, 淸明 and so on — and the boundary can fall "
        "at any hour of the day. A birth on a boundary day needs the time and the time zone; "
        "the engine places each term to the minute, aligned with the KASI astronomical "
        "almanac, and converts from the birth place's own clock.</div></div>"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">3</span><div>"
        "<b>The day pillar follows the 60-cycle, with the classical 子-hour rule.</b> The "
        "day changes at 23:00 in this convention (the \"early 子\" reading), not at "
        "midnight — so a birth at 23:30 belongs to the next day's pillar. Calculators that "
        "switch at midnight will show a different day pillar for that hour.</div></div>"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">4</span><div>"
        "<b>An unknown hour is never invented.</b> Leave the birth time blank and the chart "
        "is drawn from three pillars. It is slightly less detailed and it is honest; some "
        "calculators quietly assume noon, which produces a fourth pillar that was never "
        "yours.</div></div>"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">5</span><div>"
        "<b>The clock, or the sun — your choice.</b> The hour pillar comes from the clock you "
        "were born under. Enter a birth city and the calculator also draws the <b>true solar "
        "time</b> there: the clock corrected by 4 minutes per degree of longitude from the "
        "zone's meridian plus the equation of time. West of its meridian a city's sun runs "
        "behind its clock — Singapore sits 16° west of 120°E, so 09:36 becomes about 08:31, "
        "and an hour pillar on the 巳/辰 boundary moves one place. It is optional and shown "
        "in one line under the chart, so you can see the correction rather than be handed it."
        "</div></div>"
        "</div>"
        "<h2>Korean Saju and Chinese BaZi: same pillars, different calendar</h2>"
        "<p>BaZi (八字, \"eight characters\") and Korean saju (四柱八字) are the same idea: "
        "your birth moment written as four pillars. What differs is the almanac. Korean "
        "saju is read from the Korean lunar calendar and Korean solar-term practice, and "
        "the same birth date can land in a different month pillar than a Chinese calculator "
        "would give it. \"K-Saju\" means the chart is built the Korean way and read by a "
        "Korean reader — in your language.</p>"
        "<h2>What $4.99 adds to the free chart</h2>"
        "<p>The free chart tells you what you are made of. The five minutes tell you what "
        "it means this year: the month 2027 leans on, the month it opens, the one thing to "
        "carry and the one thing to put down. It ends with a written report you keep and a "
        "2027 talisman (bujeok) cut from your own chart. If the chart is enough, keep the chart — it is "
        "free either way.</p>"
        "<h2>Which day master are you?</h2>"
        "<p>If you already know your day stem, the ten guides are here:</p>"
        + _day_master_table()
    )
    return _page(
        "/bazi-calculator",
        title="Free BaZi Calculator (Four Pillars of Destiny) — Aligned with the KASI Almanac",
        description=(
            "Free BaZi calculator: four pillars, five elements, Ten Gods and 10-year luck "
            "pillars in plain words, no signup — then a 5-minute chat or voice reading, $4.99."
        ),
        kicker="BaZi · Four Pillars of Destiny · Korean Saju",
        h1="Free BaZi calculator — a chart you can actually read",
        # The lead is one complete sentence on the shortest phone (375x667, two clamped
        # lines) and on the 390x844 phone (three lines): the long version was cut
        # mid-word ("…the T…" at 375, "…and the 2027" at 390) above the date field.
        lead=(
            "One birth date: your four pillars, five elements, Ten Gods and the 2027 year "
            "ahead — free, no signup."
        ),
        fine="Free chart, no email · $4.99 only if you want the five minutes · 7-day money-back guarantee · local VAT may apply at checkout",
        body=body,
        faqs=[
            ("Is a free BaZi calculator accurate?", 
             "The arithmetic can be exact and still disagree with another site, because "
             "schools differ on boundaries: when the day changes, whether the year turns at "
             "1 January, the lunar new year or 立春, and whether to correct for true solar "
             "time. What this calculator fixes in the open: the year turns at 立春, the month "
             "turns at the jeol to the minute, the day changes at 23:00 (early 子), an "
             "unknown hour is left blank rather than guessed, and the true solar time "
             "correction by birth city is optional and shown in a line under the chart. "
             "Those choices are stated above so you can compare them with any other "
             "calculator you use."),
            ("Do I need my exact birth time?",
             "No. Without it the chart is built from three pillars — year, month and day — "
             "and the reading is still full; the hour chiefly colours later life and private "
             "hopes. With it, you get the fourth pillar and a sharper 2027. We never fill in "
             "an hour you did not give."),
            ("What is the difference between BaZi and Korean Saju?",
             "BaZi is the Chinese name for the eight characters; saju is the Korean reading of "
             "the same four pillars. The calendar and the interpretive tradition differ — this "
             "chart uses the Korean lunar calendar and Korean solar-term practice, and the "
             "reading is Korean saju read aloud in your language — English by default."),
            ("Is the chart really free?",
             "Yes — the four pillars, element balance, Ten Gods and ten-year luck pillars cost "
             "nothing and need no email. The five-minute chat or voice reading, the written 2027 "
             "report and the 2027 talisman (bujeok) are the $4.99 set. There is no subscription."),
            ("Can I use it for someone else?",
             "Yes — enter their birth date as their own. For a couple, the compatibility page "
             "takes two dates and reads the charts against each other."),
        ],
        related=[
            ("/bazi-compatibility", "BaZi compatibility",
             "Two birth dates, two charts, and the 2027 months you share."),
            ("/2027-fire-goat-bazi", "2027 Fire Goat (丁未)",
             "The year ahead, month by month, with its solar-term dates."),
            ("/day-master", "The ten day masters",
             "Your day stem is one of ten — find yours and what 丁未 adds."),
            ("/day-master/geng-metal", "Geng 庚, Yang Metal",
             "The blade that 2027 tempers with a Direct Officer year."),
        ],
        crumb="BaZi calculator",
        # The tool page is home for this chart: "Prefer the full page?" still
        # points at the home page's chart card (/#chart), not back at itself.
        cta=(FREE_CTA, "See my free BaZi chart"),
        tool="calculator",
        hookline=("Your Hanji reading card + Day Master seal + 2027 guide — free in seconds. "
                  "Enter one birth date below."),
    )


def _compatibility_page() -> dict[str, Any]:
    body = (
        "<h2>Two charts, read against each other</h2>"
        "<p>BaZi compatibility is not a score out of ten and it is not a verdict on a "
        "relationship. It is a reading of how two sets of eight characters meet: what each "
        "person is made of, what one supplies that the other is short of, and where the two "
        "rhythms rub. Korean readers have done this for centuries, and the parts are checkable "
        "— which is what makes it worth doing.</p>"
        "<h2>What the reading actually compares</h2>"
        "<div class=\"seo-steps\">"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">1</span><div>"
        "<b>The two day masters.</b> Your day stem and theirs meet as a pair: the classical "
        "relations are 天干合 (the stems combine, the pair that locks together), 相生 (one "
        "element feeds the other — one pours in, the other grows), 剋 (one controls the "
        "other), or the same element (a mirror: instant understanding and the same blind "
        "spot twice). Each stem is also, to the other, one of the Ten Gods — and the wealth "
        "and officer stars are how the tradition names a spouse.</div></div>"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">2</span><div>"
        "<b>The two day branches — the spouse palaces.</b> The branch under your day stem is "
        "the palace of the marriage. Six-combination (六合), trine (三合) and directional "
        "affinity (方合) are the meetings that click; clash (沖), punishment (刑) and harm "
        "(害) are the meetings that rub. A clash is not a curse — it is a pair that argues "
        "and then cannot stay away, and many long marriages are built on one.</div></div>"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">3</span><div>"
        "<b>What each chart gives the other.</b> Each person's element balance is counted "
        "against the other's thin spots: who carries the Water the other lacks, who supplies "
        "the Earth that steadies a chart. The tradition reads a partner who carries your "
        "balancing element as a person whose presence quietly refills you.</div></div>"
        "<div class=\"seo-step\"><span class=\"seo-step-n\">4</span><div>"
        "<b>The 2027 months you share.</b> The free couple chart calculates which months of "
        "the Fire Goat year treat both charts kindly, which press on both, and which treat "
        "one of you well and the other hard — the practical part, the part a couple can "
        "actually plan around.</div></div>"
        "</div>"
        "<h2>What it will not tell you</h2>"
        "<p>It will not tell you to marry or leave, and it will not call a relationship "
        "\"doomed\" — that is not what the tradition says and not what this service does. "
        "Two charts can be hard and the people kind; two charts can be easy and the people "
        "unwilling. What the reading gives you is the shape of the weather between you, said "
        "plainly, so the two of you can decide what to do with it.</p>"
        "<h2>How to see yours free</h2>"
        "<p>Open the free chart and choose <b>Couple Compatibility (2 charts)</b> — both "
        "birth dates, and the hour if you know it, for each of you. You get both charts, the "
        "day-master meeting, the branch relation and the element exchange, with no email and "
        "no card. The free comparison stops at the months the two charts share: each "
        "person's own 2027 — the month that presses and the month that lets them breathe — "
        "stays sealed, and that is what the five minutes open. The chat or voice reading is $4.99, "
        "and it reads the two of you together rather than reading one chart and then the "
        "other.</p>"
        "<h2>If you already know your day masters</h2>"
        "<p>Start with the two guides and read them side by side — the pair's chemistry is "
        "usually visible in how the two types love and argue:</p>"
        + _day_master_table()
    )
    return _page(
        "/bazi-compatibility",
        title="Free BaZi Compatibility Chart — Couple Four Pillars & 2027 Reading",
        description=(
            "Free BaZi compatibility chart: two Four Pillars charts compared — day masters, "
            "spouse palaces, 2027 months. Then a 5-minute couple reading, $4.99, no signup."
        ),
        kicker="BaZi · Couple compatibility · Korean Saju",
        h1="BaZi compatibility: what two charts say about a couple",
        # Two clamped lines on a 375x667 phone and two on 390x844: the old 200-character
        # lead was cut mid-sentence on both phones right above the date fields.
        lead=(
            "Two birth dates: your day masters, the spouse palaces, and the 2027 months "
            "you share. Free."
        ),
        fine="Two free charts, no email · $4.99 only if you want the five minutes · 7-day money-back guarantee · local VAT may apply at checkout",
        body=body,
        faqs=[
            ("Is BaZi compatibility the same as Chinese zodiac compatibility?",
             "No. Zodiac compatibility compares only the year animal of each person — one "
             "character out of eight. BaZi compatibility compares the full charts, starting "
             "with the day master and the day branch, which is where the tradition places the "
             "self and the spouse palace."),
            ("What if we don't know our birth times?",
             "The comparison still works from the day pillars, which the birth date alone "
             "gives you. The hour adds detail to each chart; it does not change the day master "
             "or the spouse palace, so the core of the reading stays."),
            ("Does a clash mean we are wrong for each other?",
             "No. A day-branch clash is a pair that pulls hard and argues easily — many "
             "long partnerships carry one and learn how to use the friction. The reading names "
             "it so you can plan around it, not so you can blame it."),
            ("Can I check compatibility with someone I'm not dating?",
             "Yes — a friend, a business partner, a family member. The same four parts apply; "
             "the wording of the paid reading changes with what you want to ask."),
            ("How much is the couple reading?",
             "The two charts and the free comparison cost nothing. The five-minute live "
             "reading of the two of you, the written report and the couple's 2027 talisman (bujeok) set "
             "are $4.99 — one payment, no subscription. There is also a couple charm set sold "
             "on its own if that is all you want."),
        ],
        related=[
            ("/bazi-calculator", "Free BaZi calculator",
             "One chart, in full: pillars, elements, Ten Gods, luck pillars."),
            ("/2027-fire-goat-bazi", "2027 Fire Goat (丁未)",
             "The twelve months your couple chart is read against."),
            ("/day-master", "The ten day masters",
             "Find both of your day stems before you compare them."),
            ("/day-master/ren-water", "Ren 壬, Yang Water",
             "A river day master, and the Earth that banks it in 2027."),
        ],
        crumb="BaZi compatibility",
        cta=(COUPLE_CTA, "Get our free couple chart"),
        tool="compatibility",
        hookline=("Your Hanji reading card + Day Master seal + 2027 guide — free in seconds. "
                  "Add both birth dates for the couple reading."),
    )


def _year_page() -> dict[str, Any]:
    body = (
        "<h2>What 丁未 means</h2>"
        "<p>The 2027 saju year is <b>丁未</b> — read Ding Wei, the Goat year, in Korean "
        "jeongmi (정미). Its two characters:</p>"
        "<div class=\"seo-pair\">"
        "<div class=\"seo-pair-cell\"><div class=\"seo-hanja-big\">丁</div>"
        "<div><b>Yin Fire</b> — the year's ruling element. Heat with a purpose: visibility, "
        "refinement, the wish to be seen doing something well. Not the sun of 2026's 丙; a "
        "flame that is carried, kept and directed.</div></div>"
        "<div class=\"seo-pair-cell\"><div class=\"seo-hanja-big\">未</div>"
        "<div><b>Yin Earth</b>, the Goat — late summer, storage, and the tomb of Wood (木庫). "
        "It holds three stems inside it: 己 (Earth), 丁 (Fire) and 乙 (Wood).</div></div>"
        "</div>"
        "<p>Fire produces Earth, and Earth is where Fire's warmth is kept. The tradition reads "
        "丁未 as a year that stores what the previous Fire year burned: 2026 丙午 was Fire at "
        "full strength — loud, fast, visible. 2027 is the same fire banked: warmer, slower, "
        "and more interested in what lasts.</p>"
        "<h2>When the year begins</h2>"
        "<p>On <b>4 February 2027</b>, at the 立春 (Start of Spring) solar term. Not on "
        "1 January, and not on the lunar new year — the saju year turns with the sun. A birth "
        "in the first days of January 2027 still belongs to 2026 丙午; the lunar new year, "
        "which falls later in February, is a different calendar altogether.</p>"
        "<h2>The twelve months, with the day each one starts</h2>"
        "<p>Each month of the saju year opens at a solar term. These are the twelve pillars "
        "of 2027 and the exact dates this engine places them on:</p>"
        + _month_table()
        + "<h2>The months in words</h2>"
        "<p>Not a forecast for a person — a description of the month's own weather. Which of "
        "these months presses on <i>your</i> chart, and which lets you breathe, depends on "
        "your eight characters; that is the part the free chart seals and the five minutes "
        "open.</p>"
        + _mid_quick_form()
        + _month_cards()
        + "<h2>The month that says it twice</h2>"
        "<p>From 7 July to 8 August 2027 the month pillar is 丁未 — the year pillar repeated "
        "in its own month. Readers treat that repetition (伏吟) as the year's theme arriving "
        "at full volume: whatever 丁未 is about for a chart, that is the window in which it "
        "is most itself. It is also the month most worth planning around rather than "
        "arriving at unprepared.</p>"
        "<h2>What 2027 is not</h2>"
        "<p>It is not a verdict, and the tradition does not deal in \"bad years\". A year's "
        "pillar is met by a chart — what one person finds pressing, another finds "
        "productive, because the same 丁 is a Hurting Officer to one day master and a Direct "
        "Officer to another. That is why this page gives you the months and the engine, not "
        "a horoscope for a twelfth of humanity.</p>"
        "<h2>Where your year actually turns</h2>"
        "<p>The free chart shows your four pillars and the 2027 year arriving; the personal "
        "months stay sealed on the free page because they are the answer, and answers are "
        "what the five minutes are for. In the paid reading a Korean reader names the two "
        "months that matter for your chart: the one that presses and the one where you "
        "breathe again — and the one line for your year that goes on the 2027 talisman (bujeok).</p>"
    )
    return _page(
        "/2027-fire-goat-bazi",
        title="2027 Fire Goat (丁未) BaZi Forecast — Month-by-Month Turning Points",
        description=(
            "2027 Fire Goat (丁未) BaZi guide: what the pillar means, when the year starts, and "
            "all 12 months with their solar-term dates — free, no signup."
        ),
        kicker="2027 丁未 · Fire Goat · Month by month",
        h1="2027, the Fire Goat year (丁未): the twelve months and where they turn",
        lead=(
            "The Fire Goat is a banked fire: 丁 is Yin Fire, 未 is Yin Earth that stores it. "
            "Here is what the pillar means, the day the year actually begins, and every one of "
            "its twelve months with the solar term it opens on — then the two months that are "
            "yours, which only your own chart can name."
        ),
        fine="Free chart, no email · $4.99 only if you want the five minutes · 7-day money-back guarantee · local VAT may apply at checkout",
        body=body,
        faqs=[
            ("When does the 2027 Fire Goat year start?",
             "On 4 February 2027, at the 立春 solar term — not on 1 January and not on the "
             "lunar new year. The saju year turns with the sun, so a January 2027 birth still "
             "belongs to the 2026 丙午 Fire Horse year."),
            ("Is 2027 the Year of the Goat or the Sheep?",
             "English uses both names for 未. The Chinese zodiac says Goat or Sheep; "
             "Korean saju says 양 (yang), the sheep. It is the eighth branch, Yin Earth, and "
             "the month of late summer."),
            ("Is a Fire Goat year good or bad?",
             "Neither in general. A year pillar is read against a person's chart: the same 丁 "
             "is a Hurting Officer to a Jia day master and a Direct Officer to a Geng one, so "
             "what the year asks differs completely between two people born in the same year. "
             "Anything that calls a whole year lucky or unlucky is not doing the reading."),
            ("Why do the months start on odd dates like 8 August?",
             "Because each saju month begins at a solar term, and solar terms fall where the "
             "sun reaches a given longitude — not on the first of a calendar month. The dates "
             "on this page are the ones this engine calculates, placed to the minute against "
             "the KASI astronomical almanac."),
            ("What about the months of my own chart?",
             "The free chart shows your 2027 pillars and the months as a locked preview; the "
             "paid five minutes name the month that presses and the month you breathe again, "
             "with the dates, and put the opening month on your 2027 talisman (bujeok)."),
        ],
        related=[
            ("/bazi-calculator", "Free BaZi calculator",
             "See which month pillar your own chart meets 丁未 with."),
            ("/day-master", "The ten day masters",
             "2027's 丁 is a different Ten God to each of the ten stems."),
            ("/bazi-compatibility", "BaZi compatibility",
             "The 2027 months two charts share, and the 2027 couple charm set."),
            ("/day-master/ding-fire", "Ding 丁, Yin Fire",
             "The day master that meets its own stem all year."),
        ],
        crumb="2027 Fire Goat",
    )


def _hub_page() -> dict[str, Any]:
    body = (
        "<h2>The one character the chart turns on</h2>"
        "<p>Eight characters, four pillars — and Korean readers start with one of them. The "
        "stem of the day pillar is the <b>day master</b> (日干, ilgan): the character that "
        "stands for you, while the other three pillars describe the weather you were born "
        "into, the work you meet it with, and where the whole thing is heading.</p>"
        "<p>There are only ten possible day masters: five elements, each in a yang and a yin "
        "version. That is why the tradition can say something specific about a type without "
        "claiming to know a person — the type is the starting note, not the song.</p>"
        "<h2>Find yours in ten seconds</h2>"
        "<p>Open the free chart, enter your birth date, and look at the <b>day</b> pillar — "
        "the top character is your day master. It is marked on the chart card with its Hanja, "
        "romanisation and element. No email, no card.</p>"
        + _mid_quick_form()
        + "<h2>The ten, and what 2027 adds to each</h2>"
        "<p>2027 is 丁未. Its year stem, 丁, meets every day master as one of the Ten Gods; "
        "its branch, 未, carries 己 as its main hidden stem, and that is a second Ten God. "
        "Both are computed by the same engine that draws the chart:</p>"
        + _day_master_table()
        + "<h2>What the day master does not say</h2>"
        "<p>A day master is one of eight characters, and the other seven change what it can "
        "do. A Jia tree in a wet winter chart is not the same as a Jia in a dry summer one; "
        "the month a chart is born in decides how strong the day master actually is; and the "
        "ten-year luck pillars decide which decade is asking what. So the guides below are "
        "the type, honestly — the reading of <i>your</i> chart needs the other seven "
        "characters, and that is what the free chart and the five minutes are for.</p>"
        "<h2>Reading a day master for a couple</h2>"
        "<p>Two day masters meet as a pair: combining, feeding, controlling, or mirroring. "
        "The compatibility page reads both charts that way — if you already suspect your two "
        "types, read the two guides side by side and you will recognise the pattern.</p>"
    )
    return _page(
        "/day-master",
        title="Day Master in BaZi — The 10 Types (Jia to Gui) and What 2027 Brings Each",
        description=(
            "Your BaZi day master is one of ten stems, Jia to Gui. Find yours, see how each type "
            "loves and works, and what the 2027 Fire Goat adds — free chart, no signup."
        ),
        kicker="BaZi · 日干 · The ten day masters",
        h1="Your day master: the one character the whole chart turns on",
        lead=(
            "甲 to 癸 — ten types, five elements in their yang and yin forms. Each one has a "
            "nature, a way of loving, a way of working, and a different 2027: the year's 丁 is "
            "a Hurting Officer to one day master and a Direct Officer to another. Find yours, "
            "then read what the Fire Goat asks of it."
        ),
        fine="Free chart, no email · $4.99 only if you want the five minutes · 7-day money-back guarantee · local VAT may apply at checkout",
        body=body,
        faqs=[
            ("How do I find my day master?", 
             "Look at the day pillar of your chart: the upper character is the day master. "
             "The free chart marks it with its Hanja, romanisation, yin-yang and element, so "
             "there is nothing to look up."),
            ("Is the day master the same as my zodiac animal?",
             "No. The zodiac animal is the year branch — one character of eight, and the "
             "coarsest one. The day master is the day stem, which the tradition reads as the "
             "self. Two people born in the same Goat year can have entirely different day "
             "masters."),
            ("Does my day master decide my personality?",
             "It describes a tendency, not a fate. The tradition reads the day master together "
             "with the month it was born in, the elements around it, and the luck pillars — a "
             "strong Jia and a weak Jia are two different lives. Treat the type as a "
             "starting point you can check against your own experience."),
            ("What does 2027 bring each day master?",
             "The table above names both Ten Gods 丁未 forms for each stem, and every guide "
             "explains its own in plain words. The personal part — which month of 2027 "
             "presses or opens — needs the whole chart."),
        ],
        related=HUB_RELATED,
        crumb="Day master",
    )


def _day_master_page(m: dict[str, Any], minutes: int) -> dict[str, Any]:
    year_god = m["year_god"]
    branch_god = m["branch_god"]
    siblings = [d for d in DAY_MASTERS if d["slug"] != m["slug"]]
    sibling_links = " · ".join(
        f'<a href="/day-master/{d["slug"]}">{d["roman"]} {d["stem"]}</a>' for d in siblings)
    body = (
        f'<div class="seo-dm-head">'
        f'<div class="seo-dm-seal">{m["stem"]}</div>'
        f'<div><div class="seo-dim">{m["polarity"]} {m["element"]} · {m["pinyin"]} · {m["korean"]}</div>'
        f'<p class="seo-dm-line">{m["one_line"]}</p></div>'
        "</div>"
        "<h2>Nature</h2>" + m["nature"]
        + "<h2>How this type loves</h2><p>" + m["love"] + "</p>"
        "<h2>How this type works</h2><p>" + m["work"] + "</p>"
        f"<h2>2027 for a {m['roman']} day master</h2>"
        f'<div class="seo-god-pair">'
        f'<div class="seo-god"><div class="seo-god-label">The year stem</div>'
        f'<div class="seo-god-name">{year_god["english"]} '
        f'<span class="seo-hanja">{year_god["hanja"]}</span></div>'
        f'<div class="seo-dim">{year_god["korean"]} · 丁</div>'
        f'<p>{year_god["meaning"]}.</p></div>'
        f'<div class="seo-god"><div class="seo-god-label">未 carries</div>'
        f'<div class="seo-god-name">{branch_god["english"]} '
        f'<span class="seo-hanja">{branch_god["hanja"]}</span></div>'
        f'<div class="seo-dim">{branch_god["korean"]} · 己</div>'
        f'<p>{branch_god["meaning"]}.</p></div>'
        "</div>"
        f"<p>{m['year_note']}</p>"
        f"<p class=\"seo-note\">{m['year_caution']}</p>"
        "<h2>But this is one character of eight</h2>"
        "<p>The year's Ten God is the same for everyone with this day master; what it "
        "actually does depends on the month this chart was born in, the other seven "
        "characters, and the luck pillar you are walking now. A 庚 in a winter chart and a "
        "庚 in a summer chart meet the same 丁 differently. So take the paragraph above as the "
        "year's opening line, and let the free chart tell you how it lands in your own "
        "eight.</p>"
        "<h2>Find your own chart</h2>"
        "<p>If you do not know whether this is you, the free chart settles it in ten seconds: "
        "the day pillar's upper character is your day master. Then the same page shows your "
        "elements, Ten Gods and ten-year luck pillars — still free, still no email.</p>"
        + _mid_quick_form()
        + "<h2>The other nine day masters</h2>"
        f'<p class="seo-siblings">{sibling_links}</p>'
    )
    return _page(
        f"/day-master/{m['slug']}",
        title=(f"{m['roman']} {m['stem']} Day Master ({m['polarity']} {m['element']}) — "
               f"BaZi Meaning & 2027 Fire Goat Reading"),
        description=(
            f"{m['roman']} {m['stem']} day master — {m['image']}. How a {m['polarity']} "
            f"{m['element']} type loves, works and meets 2027's 丁 ({year_god['english']}). "
            f"Free BaZi chart, $4.99 five-minute reading."
        ),
        kicker=f"BaZi · Day master · {m['stem']} {m['roman']}",
        h1=f"{m['roman']} {m['stem']}, the {m['polarity']} {m['element']} day master: {m['image']}",
        lead=(
            f"The {m['roman']} stem is one of the ten: {m['polarity'].lower()} {m['element'].lower()} "
            f"read as {m['image']}. Here is how the type tends to move, love and work — and what "
            f"2027 adds: 丁 meets this stem as {year_god['english']} "
            f"({year_god['hanja']}), and 未 carries {branch_god['english']} "
            f"({branch_god['hanja']})."
        ),
        fine="Free chart, no email · $4.99 only if you want the five minutes · 7-day money-back guarantee · local VAT may apply at checkout",
        body=body,
        faqs=[
            (f"What does a {m['roman']} day master mean?",
             f"{m['one_line']} It is the day stem of your chart — the character the Korean "
             f"reading is built from — and it is always read together with the month it was "
             f"born in, the other elements and the luck pillars."),
            (f"How does 2027 treat a {m['roman']} day master?",
             f"The year stem 丁 meets a {m['roman']} stem as {year_god['english']} "
             f"({year_god['korean']}, {year_god['hanja']}), and the branch 未 carries 己, which "
             f"is {branch_god['english']} to this stem. The two are read together with the "
             f"chart's own month and luck pillar."),
            ("How do I know if I am this day master?",
             "Open the free chart and read the day pillar: its upper character is your day "
             "master. No email, no card, and you also get the elements, Ten Gods and ten-year "
             "luck pillars."),
        ],
        related=[
            *DAY_RELATED_HUBS,
            ("/day-master", "All ten day masters", "The other nine types and their 2027."),
        ],
        crumb=m["roman"],
    )


# ---------------------------------------------------------------------------
# Wiring
# ---------------------------------------------------------------------------

def build_pages(price: str, minutes: int) -> dict[str, dict[str, Any]]:
    """Every SEO page, keyed by path, ready for the template."""
    pages = {
        "/bazi-calculator": _calculator_page(),
        "/bazi-compatibility": _compatibility_page(),
        "/2027-fire-goat-bazi": _year_page(),
        "/day-master": _hub_page(),
    }
    for m in DAY_MASTERS:
        pages[f"/day-master/{m['slug']}"] = _day_master_page(m, minutes)
    for page in pages.values():
        page["offer"] = _offer_block(price, minutes, page["cta"]["href"], page["offer_cta"],
                                     two=page["path"] == "/bazi-compatibility")
        page["related_html"] = _related_cards(page["related"])
    return pages


def paths() -> tuple[str, ...]:
    return ("/bazi-calculator", "/bazi-compatibility", "/2027-fire-goat-bazi", "/day-master",
            *(f"/day-master/{m['slug']}" for m in DAY_MASTERS))


def jsonld(page: dict[str, Any], site: str) -> str:
    """The page's structured data: what it is, where it sits, and its questions."""
    url = f"{site}{page['path']}"
    graph: list[dict[str, Any]] = [
        {
            "@type": "WebPage",
            "@id": url,
            "url": url,
            "name": page["title"],
            "description": page["description"],
            "inLanguage": "en",
            "isPartOf": {"@id": f"{site}/#website"},
            "about": {"@type": "Thing", "name": "BaZi (Four Pillars of Destiny), Korean Saju"},
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "K-Saju", "item": f"{site}/"},
                {"@type": "ListItem", "position": 2, "name": page["crumb"], "item": url},
            ],
        },
    ]
    if page["faqs"]:
        graph.append({
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f["q"],
                 "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                for f in page["faqs"]
            ],
        })
    return json.dumps({"@context": "https://schema.org", "@graph": graph},
                      ensure_ascii=False)
