# K-Saju · Korean Fortune & Destiny — an English AI voice reading

A fully unattended, browser-based Korean **saju (사주팔자 / Four Pillars of Destiny)** reading for
an international audience: the visitor enters their birth details, the service calculates the real
chart, and an AI saju master reads it aloud in English over a five-minute WebRTC voice session —
then hands over a written report.

It is built as consolation before it is built as a product — **“Your warm friend, looking ahead to a
brighter future.”** The front page opens on *“You have been carrying a lot alone”* rather than on a
money hook, the free minute takes the visitor's side before it hits the nerve, and the paid five
minutes, the continuation, the report page and the emailed report all end on the same warm word: the
weight they carried alone is named, the hard season is called the season turning and not their fault,
and the door is left open for the next turning point. Nothing here sells fear: the reading
is **선한 사주** — kind saju — with no threats, no upgrade pressure and no charm to buy, and the
landing page says so in its own section. The measure the prompt is held to is whether a visitor
would send a friend here on that friend's worst day. The report mail ends on a short letter
to the person themselves (`notify.consolation_letter`), not on a summary.

No phone numbers, no app install, no international call charges. One FastAPI service, one SQLite
file, one OpenAI key.

```
 landing (/)
   │  free K-Saju chart  →  POST /api/chart-preview
   ▼
 Gumroad checkout  ($4.99)          ← Lemon Squeezy still supported
   │  Ping webhook (POST /api/webhook/gumroad, form-encoded)
   │  buyer is also redirected to /thanks?sale_id=…
   ▼
 one-time link  /start?token=…
   │  intake → chart → EPHEMERAL Realtime key (ears: VAD + transcription only)
   │  each turn: transcript → /api/consult/voice-turn-stream (gpt-4.1, streamed,
   │             sentence by sentence) → /api/consult/speak?part=n (gpt-4o-mini-tts,
   │             the reader's own voice) — the first sentence plays while the rest
   │             is still being written, the next two are fetched as it is heard
   ▼
 POST /api/consult/finish  →  written report  /report/<id>

 lost the link?  /retrieve  ← enter the paying email → the link (or the report) again

 footer of every page:  /privacy  ·  /terms  ·  kfortune.voice@gmail.com
```

## What's inside

| Piece | Where | What it does |
| --- | --- | --- |
| Saju engine | `saju.py` | Korean lunar→solar conversion, exact solar terms (立春 · 12 절), year/month/day/hour pillars, day master, five-element balance |
| Voice master | `prompts.py` | Master Haneul's persona, timing, safety and chart-grounding rules in English |
| Realtime | `realtime.py` | Ephemeral browser keys (`/v1/realtime/client_secrets`), WebRTC SDP pass-through, live probe, the speech model, the transcriber, and the written-report model |
| Voice brain | `app.py` · `prompts.py` | `POST /api/consult/voice-turn-stream` — the Realtime transcript is answered by `gpt-4.1` from the compressed master's prompt and streamed back sentence by sentence, and `POST /api/consult/speak` reads one sentence of that exact turn aloud in the reader's voice |
| Web app | `app.py` | Landing, intake/consult room, report, one-time tokens, Gumroad Ping + Lemon Squeezy webhooks, `/thanks`, health |
| Storage | `store.py` | SQLite sessions: token, birth data, chart, transcript, report, email status |
| Email | `notify.py` | SMTP (Gmail app password) or an HTTPS webhook for hosts that block SMTP |
| Front end | `templates/`, `static/` | Warm hanji (ivory) landing page, live consultation room, printable report |
| 2027 talisman | `talisman.py`, `static/talisman.js`, `tools/make_talisman_wishes.py` | The 부적 a paid reading ends on: cinnabar and sepia ink on warm golden hanji (괴황지), one of four painted charms (love, wealth, success, protection), washed in the Day Master's element and sealed with the Day Master's character in the buyer's browser from the server's own chart, kept as a 1080×1920 lock-screen PNG |
| Tests | `tests/` | 358 engine/API/analytics/UI tests + two opt-in live OpenAI tests |
| Sample | [`samples/sample-report.md`](samples/sample-report.md) | What a finished report looks like |

Features that matter for running it as a business:

- **One-time access tokens** — issuing, single use, expiry, refund revocation, idempotent webhook.
- **Lost-link recovery** — `/retrieve` takes the address the buyer paid with and hands the link
  back (from the sale record, or from Gumroad's sales API when the database no longer has it).
  `/thanks` tells the buyer to save the link and where to recover it.
- **Chart preview before payment** — a conversion hook that also proves the engine works.
- **The free typed preview** (`GET /demo`, and the older `/demo-room`) — sixty seconds of typed chat,
  no microphone, then the paid card. The landing page's own form opens it directly: the button in the
  calculator reads *See My Chart & Start My Free 60-Second Chat*, and the date, born hour, solar or lunar,
  gender, birth city, focus and a partner all travel in the link (`?dob=…&birth_time=…&place=…`), so
  the room draws the same chart the form would have and the visitor never meets a static chart
  picture first. The chart result below stays on the page for its sample, its seals and the $4.99 set,
  and its quieter button *Start My 60-Second Free Chat (Text · No Mic)* is the same door. The date entered
  there rides the link
  (`?dob=…&calendar=…&birth_time=…`) so the room opens on the visitor's own chart with no second
  form. The room is **chat only**: no Realtime session is ever minted for a demo (`/api/consult/start`
  answers with an empty `client_secret`, and `/api/consult/voice-turn` and `/api/consult/speak` refuse
  a demo session with 403), so one visitor costs text-model answers only. The minute is counted from
  the visitor's **first typed question** (`sessions.demo_started_at`, written once by
  `store.start_demo_chat`), not from the page: before it the whole minute is theirs, and inside it
  they may ask as many times as they can type — the clock, not a question count, is the meter
  (`DEMO_SECONDS`, default 60, with `CHAT_DEMO_GRACE` so a question typed at second 59 lands). A
  reload or a second tab on a thread that already started reopens the room on the same clock
  (`mode: demo_resume`), and once the minute is spent `/api/consult/chat` answers
  `403 {locked:true}` and the paid card opens under the last answer. The room's own meter says
  *60-second free chat · the clock starts with your first question* → *… · 42s left* → *your 60
  seconds are done*. The two caps still hold — 20 demos
  a day in total and 2 per network by default (`DEMO_DAILY_CAP` / `DEMO_IP_DAILY_CAP`) — and when one
  is reached the page offers the free chart and the paid reading instead. The spoken minute's own
  prompt and timed cues (`prompts.build_demo_instructions`, `prompts.demo_cues`,
  `prompts.build_demo_opening`) remain in the code and the tests, but the public free room is typed.
- **The free room's first screen** (`templates/consult.html`, `static/styles.css`,
  `static/consult.js`, `prompts.chat_hook_line`) — the room is one column that fills the phone with
  no band of paper in it: the four pillars, the reader's greeting, the three one-tap questions and
  the type box. The chat is only as tall as what it holds (`body.room-demo .chat`) and the room
  spreads its slack between the blocks instead of dumping it under the box, and the legal line is one
  line at the bottom, so even a 360 × 640 screen shows all four. The greeting is placed whole the
  moment the room opens (`showOpening`) — a hello that types itself out at twenty letters a second
  was a wait in front of the only thing the visitor came to tap — and it carries one calculated line
  about this chart: the element that fills it, the element it has none of, and the way the year's
  pillar meets the Day branch (`prompts.chat_hook_line`, no hanja, no month, no date). It closes by
  pointing at the questions under it. Paid rooms keep the opening they had
  (`build_chat_opening(…, hook=False)`), and a typed answer is still written into the bubble at
  reading speed.
- **The free answer's prompt** (`prompts.build_demo_chat_instructions`) — the first answer has to prove the
  chart, so it gets the whole chart block (the 2027 year pillar, the month windows and the ten years
  behind included) and a three-paragraph shape of 150–210 words: the verdict in the first sentence
  with the real letters it came from (the Day Master, the ten god on the year or month stem, the
  meeting the chart already carries), then **the blind spot** — one inner contradiction read from the
  quiet marks (a 지장간 stem, the 조후 temperature, the thin element) and put in a scene they recognize
  — and last **one variable left open, decided from what they asked** (`saju.open_variable`): a
  timing question (2027, next year, a month, "when", the flow ahead) closes on one of the chart's two
  calculated 2027 windows, with its date, and every other question closes on the unresolved mark of
  its own subject — the spouse star and the stem buried under the spouse palace, the 재성 that is only
  hidden, the 관성 count, the thin element, the decade ahead — with no 2027 month and no year at all.
  Said as a fact and never as a prediction; the last clause of the answer is that variable, and the
  card under it is the door (`checkout_click`). A past year is answered
  only when the question reaches for one, from `saju.past_movements` with its hanja and the branch it
  met. The owner's notes behind the shape (2026-12-15): “내용이 돈낼만큼 좋아야해” gave it the blind
  spot — visitors reached the checkout and the reading itself did not stop them — “설명 말미에
  2022년 얘기를 왜 하는거야?” took the mandatory past year back out, because every answer ended on a
  year the visitor had not asked about, and “나머지 질문도 꼬리를 물어야지. 내년이면 내년, 다른 주제면 그
  주제에 맞는 떡밥을 던저야지” made the closing variable follow the question instead of always being 2027.
- **The free minute as three steps** — the demo runs its own prompt (`prompts.build_demo_instructions`)
  with a 60-second shape that mirrors the question on the first screen, *You have been carrying a lot
  alone*: **0–20 s** opens as the warm friend the brand promises — glad they came, on their side
  — then names the day pillar in one image and the sharpest true thing in the chart (the inner 沖刑
  it already carries, its 調候 temperature, or the element that is absent) as something they have
  carried rather than a fault, and asks “does that sound like you?”; **20–45 s** names the month
  that opens a door and the month that asks the most, each with the day it begins, its ten god in
  plain English and whether it supplies the element the chart is thin in or heaps more of the one it
  carries, says the harder month with no fear in it — a season to pace, with “pace that one and the
  other is where you breathe again” — then says the same meeting already sits inside their own
  chart; **45–60 s** looks back once at the pattern and the month, then
  says what the five minutes open — the exact move for that month and the day it has to
  start, plus the two 2027 date windows, all worked out from their own four pillars — and points
  at the paid reading. Two timed cues keep the pace for a visitor who only listens (`demoStepTwoSent` at ~20 s,
  `demoCueSent` at ~45 s, both only while the reader is silent). Nothing in the minute is
  improvised: `saju.inner_patterns()`, `saju.climate()`, `saju.recent_year()/recent_pressure()`
  (2025 乙巳 and 2026 丙午 read by the same ten-god and branch rules) and `saju.sewoon_months()`
  (the twelve 2027 month pillars from their solar terms, with each month's ten god and the element
  it supplies) supply every fact, and the prompt is barred from naming a month outside those
  windows, from fear (“disaster”, “accident”, illness) and from any promise. The paid five minutes
  open on the same month (`prompts.build_greeting_instruction` takes the chart), so the buyer hears
  the answer being paid off in the first twenty seconds instead of a tour of their own pillars.
  The two timed cues are written on the server (`prompts.demo_cues`) and travel in the start
  response as `cues.step2` / `cues.step3`: a Realtime `response.create` that carries its own
  instructions does **not** also get the session's chart block, so a cue that only said “name the
  two months” left the reader either refusing or inventing one. Each cue now carries the month,
  its date, what its stem means and the line it may not cross.
- **The hook, as one question and one reward** — the first screen no longer sells a bundle of
  three services side by side. It opens on the question a visitor actually has — *the one thing
  your 2027 turns on*, the month that presses and the month that breathes again — and offers the
  second chart in one tap right in the form (*Just me* / *💘 Me & my partner*, with their date
  under it), so a pair can start the free minute from the same screen. The reward is named at the
  end of it, not as a list: the free minute names the month and stops one line before the move,
  and the five minutes that finish it come with the written Full Saju Summary and the **2027
  부적** cut from the visitor's own day master, one `$4.99` set, only if they want it. The pair
  chosen up top is kept in `localStorage` and carried into the room (`partner_dob`), and the free
  chart form below follows the same answer, so no screen contradicts the last one.
- **The demo's end card finishes that sentence** — the free minute's own panel opens on *your
  free minute has ended — one line before the answer*, says that what one minute could not hold is
  the move inside the month (per concern: love / career / money / energy / 2027, and for a pair the
  months both charts share), and names the finish as one set: the 5 full minutes, the written 2027
  report, and the 부적 already cut and waiting below. “Stay for the full five minutes — $4.99
  (Launch Special, was $7.99)” stays the CTA, with the on-page Gumroad sheet, `checkout_click`
  tracking, the free 1-minute report as the alternative and every legal line unchanged.
- **The paid five minutes — 정 and 한, a mirror, and a line worth repeating** — the buyer's
  reading is written in a Korean register rather than an analyst's: 정 (jeong), the regard that
  grows from sitting with someone a while, and room for 한 (han), the weight carried quietly. The
  prompt (`prompts.MASTER_INSTRUCTIONS`) honours the years someone held things together without
  being thanked, speaks to the energy rather than to events (기운을 눌러주거나 틔워주는 — steady an
  over-full energy, open a shut one), offers the old comfort of the small toll paid early only as
  comfort and never as a warning, treats a relationship's knot (인연의 결) as something to name and
  never as grounds to cut someone off, and allows exactly one glossed Korean word in a reading.
  The hit is built to be open where it has to be: **The mirror, not the map** — the chart gives
  the inner weather, the seeker supplies the story, so the reader names how a month will feel
  inside (“the tiredness that is not about sleep”) and never the event, the person, the amount or
  the outcome; two possibilities in a turn, and the one the seeker picks is the reading. The shape
  of the five minutes carries a mirror beat of its own and closes on **a line they will repeat** —
  one sentence short enough to text to a friend — then a two-sentence blessing, then the report,
  once. No referral ask, no discount, no second offer: the ending is not a pitch. And it has to
  console before it is right (**위안**): the weight carried alone is named without being asked for
  (“you have carried this on your own for a long time”), a hard season is said with the breath on
  the other side of it in the same breath (“this is not something you did wrong — it is the season
  turning, and seasons turn”), the fault is taken away (“you were not late — you were carrying
  something”), rest is permission and not failure, and the measure of the five minutes is that the
  buyer ends quieter and lighter than they arrived. The paid prompt
  also receives the same calculated material the free minute had (`saju.recent_context`,
  `prompts.demo_quick_hits`), handed over once in each room. The word “prescription” is gone from
  the prompts and the pages — it reads as medical advice — and the service says **move**. One identity runs through every surface — **“Your warm friend,
  looking ahead to a brighter future.”** — the free minute from its first sentence, the paid
  five minutes, the continuation, the landing sub-copy, the report page and the emailed report
  all end on the same consolation (`notify.CONSOLATION` + `notify.BRAND_LINE`): the weight they
  carried alone is named, the hard season is called the season turning and not their fault, and
  the door is left warm for the next turning point.
- **The $4.99 set, three parts** — the one payment is sold and delivered as a set: **(1) the
  five-minute live reading**, written down afterwards as *Part 1 — What We Talked About*;
  **(2) the Full Saju Summary Report**, *Part 2* — four pillars, core nature, five elements, work,
  money, love and health, 2027 in full with the months to breathe and to pace, ninety days of
  practice and a warm letter — complete even when the call was short, because every section the
  model leaves out is written from the chart (`prompts.complete_report`, headings fixed in
  `prompts.REPORT_SECTIONS`); **(3) the personal 2027 부적**, *Part 3*, drawn 9:16 from the same
  chart. The same three parts are on the report page, in the emailed report, and in the `.md`
  download. The free minute's report is Part 1 only: Part 2 and Part 3 are never sent to it.
- **Written report** — generated from the chart *and* the real transcript, downloadable as Markdown,
  printable as PDF, emailable.
- **The report arrives even when the buyer leaves** — a finished reading is mailed to the address
  it was bought with, once (a stamped `report_emailed_at` keeps the finish request and the sweeper
  from both sending). A paid reading whose tab closed — nothing heard from it for 10 minutes — is
  written up from its chart and the turns it managed to say, saved, and mailed by the same
  background sweep, so a buyer who never comes back still gets what they paid for. The sweep runs
  every 60 seconds in the app's lifespan and resumes from the database after a restart; it only
  touches readings that began after this release's first boot and are under 24 hours old, so
  upgrading never posts a pile of old test readings to their addresses.
- **Graceful degradation** — if the report model is down the report is assembled from the chart
  itself; if the voice service is down the paid link is *not* burned and the customer can retry.

## Quick start

```bash
cd k-saju-voice
python -m venv .venv && source .venv/bin/activate      # Python 3.11+
pip install -r requirements.txt
cp .env.example .env                                   # then paste your OPENAI_API_KEY
uvicorn app:app --reload --port 8000
```

Open <http://127.0.0.1:8000>, reveal a chart, then press **Try a demo**.

> The microphone needs a secure context. `http://localhost` counts as secure; a LAN address does
> not — use `https` (Render does this for you) or `ngrok http 8000` when testing from a phone.

Environment variables are documented in [`.env.example`](.env.example). The only strictly required
one is `OPENAI_API_KEY`. Without SMTP/webhook settings the paid link is written to the server log
instead of being emailed, and without `GUMROAD_CHECKOUT_URL` the buy buttons explain that
checkout is not connected yet — the demo still works.

## Saju calculation: what "accurate" means here

The chart is not a horoscope approximation. It follows the conventions Korean 만세력 programs use:

- **Year pillar** changes at the **exact instant of 立春 (Ipchun)**, not on 1 January.
- **Month pillar** is set by the twelve **節 (jeol)** — 立春, 驚蟄, 淸明, 立夏, 芒種, 小暑, 立秋,
  白露, 寒露, 立冬, 大雪, 小寒 — and its stem follows the year stem (甲己之年丙作首 …).
- **Day pillar** is the continuous 60-day cycle computed from the Julian day number.
- **Hour pillar** is the two-hour branch from the birth clock, with the stem derived from the day
  stem. Births at 23:00–23:59 follow `SAJU_JASI_MODE` (default `jo`: the day pillar advances, 早子時).
- **Lunar dates** use the **Korean** lunar calendar (`korean-lunar-calendar`), which differs from the
  Chinese one in a handful of years; leap months are validated, not guessed.
- **Time zones**: the visitor enters the clock time **at their birthplace** and the UTC offset. Day
  and hour pillars use that local clock; year and month pillars compare the *instant* with the solar
  term, which is what makes a chart for someone born abroad correct.

Solar-term instants come from `lunar-python`'s astronomical tables, converted from China Standard
Time to the birth instant. They were checked against Korea Astronomy and Space Science Institute
(KASI) values, e.g. 2025 Ipchun `2025-02-03 23:10 KST` and 2026 Ipchun `2026-02-04 05:02 KST`.
`tests/test_saju.py` additionally cross-checks 60 random datetimes against an independent
implementation (`lunar-python`) and pins known charts, including today's published 일진.

An unknown birth time simply drops the hour pillar (six characters) — the service never invents one,
and both the AI instructions and the report say so.

## Turning on payments

Gumroad is the primary rail. Lemon Squeezy support is kept intact (`/api/webhook/lemonsqueezy`,
`LEMONSQUEEZY_*`) in case the store moves back — set `PAYMENT_PROVIDER=lemonsqueezy` to point the
buy buttons there instead.

### Gumroad (primary)

1. **Create the product.** In Gumroad, add a product priced at **$4.99** — a single payment, not a
   membership. Name it e.g. “K-Saju · 5-minute voice reading + written report”. The deliverable is
   not a file: the reading happens on this service, so the product content can be one line saying
   so. Copy the product's public link (Share → `https://yourstore.gumroad.com/l/xxxx`).
2. **Point the buy buttons at it.** Put that link in `GUMROAD_CHECKOUT_URL`. Appending
   `?wanted=true` makes the link open the checkout form directly instead of the product page.
   Every buy button is a plain anchor to that address with `target="_blank" rel="noopener"`:
   the card form opens as Gumroad's own page in its own tab, one tap to the fields, and the
   room (or landing page) stays behind it. Nothing is drawn over the page — the reading room's
   payment watcher keeps polling in the tab that stayed open, and on a phone Gumroad's real page
   gets the Apple Pay / Google Pay buttons its wallet needs, which an iframe does not
   (`static/checkout-modal.js` did that until 2026-12-09 and was removed for that reason).
   `https://gumroad.com/js/gumroad.js` is deliberately not loaded either — its current overlay
   bundle navigates away instead of overlaying when the link carries `?wanted=true`, and shows
   the product page first when it does not.
3. **Register the Ping.** Copy this URL:

   ```
   https://YOUR_DOMAIN/api/webhook/gumroad
   ```

   `GUMROAD_SELLER_ID` and `GUMROAD_PRODUCT_ID` (both are in the product's URL / `GET /v2/products`)
   pin the endpoint to your store. They are optional, but **the endpoint refuses every ping with 503
   until at least one credential is configured** — seller/product pinning, a ping-URL secret, or
   signing — because an open endpoint would mint paid readings for anyone who found it.

   Pick one (or more):

   | Credential | Env var | Where it comes from |
   | --- | --- | --- |
   | Ping signing | `GUMROAD_SIGNATURE_SECRET` | Gumroad Settings → Advanced → Ping: enable signing and copy the secret. Each ping then carries `X-Gumroad-Signature: t=…,v1=…` (HMAC-SHA256 of `"<t>." + raw body`), which is checked here with a 5-minute clock window. |
   | URL secret | `GUMROAD_PING_SECRET` | Use `…/api/webhook/gumroad?secret=LONG_RANDOM` as the Ping URL; a wrong or missing `?secret=` is a 401 |
   | Seller / product pin | `GUMROAD_SELLER_ID`, `GUMROAD_PRODUCT_ID` | Shown in the product URL and in `GET /v2/products`. Anything else is rejected with 403 |

4. **Send the buyer somewhere after paying.** In the product editor’s **Checkout** tab set
   **Redirect URL after purchase** to:

   ```
   https://YOUR_DOMAIN/thanks
   ```

   This page is the buyer's first stop after paying, and it starts the reading: when the sale's
   session exists it shows **Start my reading →** (or *Resume* if the link was already opened) as
   the page's one big action, with the emailed copy mentioned only as a backup. Add `?sale_id=…`
   (Gumroad templates it as `{{ sale_id }}` where the plan allows) and the page also keeps asking
   the server every two seconds while the Ping is still on its way, drawing the button the moment
   the session exists. Without `sale_id` it still explains where the link will arrive.
5. **Tell the buyer what arrives.** In the product's receipt settings (`custom_receipt_text`, max 500
   characters) put something like:

   > Thank you. Your private reading link is emailed to you within a minute or two — open it once,
   > from a browser, and keep your receipt. Nothing to download or install. If the link does not
   > arrive, reply to this receipt.
6. **Put your public address in `PUBLIC_BASE_URL`** — it is used to build the link in the email.
7. **Test without paying.** Gumroad's **Send test ping** button proves the wiring: it posts your most
   recent sale with `test=true`, and this endpoint answers `{"ok":true,"ignored":"test"}` without
   issuing a link (set `GUMROAD_ALLOW_TEST=1` for one deploy if you want a test ping to mint one).
   For the full path locally:

   ```bash
   curl -sS -X POST http://127.0.0.1:8000/api/webhook/gumroad \
     -d "sale_id=local-test-1" -d "seller_id=$GUMROAD_SELLER_ID" \
     -d "product_id=$GUMROAD_PRODUCT_ID" -d "email=you@example.com" \
     -d "price=799" -d "currency=usd" -d "test=false" -d "refunded=false"
   ```

   The reply is `{"ok":true,"session":"ses_…"}`; the one-time link goes to the console when email
   is not configured. `LEMONSQUEEZY_WEBHOOK_SECRET=secret python scripts/send_test_webhook.py` still
   covers the Lemon Squeezy path.

**What the endpoint does** (it must answer within 5 seconds, which is why the email is sent in the
background after the 2xx):

- `application/x-www-form-urlencoded` (Gumroad's format; JSON is accepted too). Every value is a
  string, so `refunded`, `test` and `disputed` arrive as `"true"` / `"false"`.
- **Sale** → one paid session keyed by `sale_id` (`price` is USD cents), one one-time link, emailed
  to the buyer. A repeated `sale_id` is idempotent and mints nothing new.
- **`refunded=true`, `resource_name=refund|dispute`, or `disputed=true`** → an unused link from that
  sale is revoked (`status=revoked`, `/start` answers 409). Refunds are also remembered on their
  own, because Gumroad does not guarantee ordering: if the refund arrives *before* the sale, the
  later sale ping mints nothing.
- **Test pings** (`test=true`) are ignored unless `GUMROAD_ALLOW_TEST=1`.
- The reply never contains the access token.
- Screw-up recovery: a 4xx is not retried by Gumroad, so a rejected ping is gone; the sale is still
  visible in the Gumroad dashboard and can be mailed by hand.

### If the buyer loses the link

The link is a one-time credential, and on a deployment without mail service `/thanks` is the only
place it appears. Two pages cover that:

- **`/thanks`** shows the link inside a “save this link” box (with a copy button) and says the link
  is not emailed. The moment an email backend is configured the link is emailed instead and the
  page says so.
- **`/retrieve`** asks for the email address the buyer paid with and returns the link — or the
  finished report — for that address. It never invents a link: it only shows rows that came from a
  Gumroad sale, and it rate-limits lookups (`RETRIEVE_LIMIT_PER_HOUR`, default 10 per IP per hour).

Where `/retrieve` looks, in order:

| Source | Env | Survives a redeploy? |
| --- | --- | --- |
| `sessions` row created by the ping (keyed by `sale_id`) | — | no (Free plan disk is ephemeral) |
| `GET https://api.gumroad.com/v2/sales?email=…` | `GUMROAD_ACCESS_TOKEN` (scope `view_sales`) | yes |

The token is generated at <https://gumroad.com/settings/advanced#application-form> → *Generate
access token*. A sale that is refunded, disputed or `test` is not offered. Without the token the
page still works while the SQLite record lives and otherwise tells the buyer to reply to their
receipt.

When email delivery is configured, `/retrieve` **emails** the link to the address instead of
printing it — that is what turns “knows the address” into “owns it”. Set
`RETRIEVE_SHOW_ON_SCREEN=1` to print it as well while testing.

**Refunds and chargebacks.** The Settings Ping is sent for sales; whether it repeats for refunds
depends on the account. To be sure a refund revokes the link, add a resource subscription for the
`refund` event to the same URL (one-off, with your Gumroad access token):

```bash
curl -X PUT https://api.gumroad.com/v2/resource_subscriptions \
  -d "access_token=$GUMROAD_TOKEN" -d "resource_name=refund" \
  -d "post_url=https://YOUR_DOMAIN/api/webhook/gumroad"
```

(Repeat with `resource_name=dispute` if you want chargebacks to revoke as well.) Resource-subscription
posts are **not** signed with the ping signing secret, so if you use `GUMROAD_SIGNATURE_SECRET` also set
`GUMROAD_PING_SECRET` and point the subscription at `…/api/webhook/gumroad?secret=LONG_RANDOM` — the
endpoint accepts either a valid signature or the URL secret, never neither.

### Lemon Squeezy (alternative, kept working)

1. Create a store and a **single-payment product at $4.99**, copy its checkout URL into
   `LEMONSQUEEZY_CHECKOUT_URL` (or set `PAYMENT_PROVIDER=lemonsqueezy`).
2. **Settings → Webhooks**: `https://YOUR_DOMAIN/api/webhook/lemonsqueezy`, events `order_created`
   and `order_refunded`; put the **signing secret** in `LEMONSQUEEZY_WEBHOOK_SECRET`.
3. Signature is HMAC-SHA256 of the raw body in `X-Signature`; duplicate `order_created` is
   idempotent; `order_refunded` revokes an unused link; unset secret → 503, bad signature → 401.

## Email delivery

`EMAIL_BACKEND` chooses the road (read at request time, so a dashboard change takes effect without
a restart):

| Value | Behaviour |
| --- | --- |
| `auto` (default) | the HTTPS webhook if configured, otherwise SMTP, otherwise off |
| `webhook` | HTTPS webhook only |
| `smtp` | SMTP only |
| `off` | never send; `/thanks` and `/retrieve` show the link on screen instead |

- **HTTPS webhook** — `EMAIL_WEBHOOK_URL` + `EMAIL_WEBHOOK_SECRET`. A Google Apps Script web app
  receives `{secret,to,subject,text,html}` over 443 and sends with `MailApp.sendEmail`:

  ```javascript
  function doPost(e) {
    const body = JSON.parse(e.postData.contents);
    if (body.secret !== 'PASTE_THE_SAME_SECRET') return ContentService.createTextOutput('no');
    MailApp.sendEmail({to: body.to, subject: body.subject, body: body.text,
                       htmlBody: body.html, name: 'K-Saju'});
    return ContentService.createTextOutput('ok');
  }
  ```

  Deploy it as *Web app → execute as me → access: anyone*, and paste the `/exec` URL into
  `EMAIL_WEBHOOK_URL`.
- **SMTP** — `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`. `SMTP_PORT=465`
  uses implicit TLS, anything else STARTTLS.

> **Render's Free plan blocks outbound SMTP on ports 25, 465 and 587** (Render changelog,
> 2025-09-16; port 25 is blocked on every plan). A Gmail app password on a free instance will time
> out no matter how right the credentials are. On a free instance use the HTTPS webhook, an SMTP
> relay on an unblocked port such as 2525, or upgrade the instance.

Without either, the link is written to the log and both `/thanks` and `/retrieve` show it.

### The report goes out by itself

With any email backend configured, a **paid** reading's report is mailed to the buyer without
anyone pressing send: when the reading finishes (the five minutes run out, or the buyer presses
end) and, if they close the tab instead, about ten minutes after the room was last heard from.
The knobs are optional and all have working defaults:

| Variable | Default | What it does |
| --- | --- | --- |
| `REPORT_IDLE_SECONDS` | `600` | How long a paid reading may go quiet before it is written up |
| `REPORT_SWEEP_SECONDS` | `60` | How often the background sweep looks (`0` turns it off) |
| `REPORT_MAX_AGE_HOURS` | `24` | Never write up a reading older than this |
| `REPORT_EMAIL_MAX_ATTEMPTS` | `3` | How many times a failed send is retried before it is left |

The sweep's floor is `report_watch_since` in the `meta` table, stamped on the first boot of this
release and kept across redeploys. `/health` reports `report_sweeper` (interval, idle window, the
floor, and what the last pass wrote and mailed). A reading still inside its ten minutes is left
alone on purpose: its buyer is likely to come back through the home page's *Resume my reading*,
and finding their minutes spent would be the worse outcome for someone who paid for them.

## Deploy to Render

Push the folder to GitHub first (if you unzipped the archive):

```bash
cd k-saju-voice
git init && git add -A && git commit -m "K-Saju voice reading service"
gh repo create k-saju-voice --private --source=. --push     # or --public
```

`render.yaml` is a blueprint: in Render choose **New → Blueprint → select the repo**.
Fill the `sync: false` variables in the dashboard (`OPENAI_API_KEY`, `PUBLIC_BASE_URL`,
`GUMROAD_*` — at least one of the seller/product/secret values — and SMTP if you want email).
The service starts with `uvicorn app:app --host 0.0.0.0 --port $PORT`.

Two things to know about the free plan:

- **Ephemeral disk** — the SQLite file lives in `/app/data` and resets on redeploy. Fine for testing;
  for production add a Render disk mounted at `/app/data` (paid) or move `store.py` to Postgres.
- **Free instances sleep** after inactivity; the first request after a sleep takes ~30 s. A paid
  instance (or an uptime pinger) fixes that. Gumroad retries a Ping after 1, 3, 10 and 60 minutes
  (only on 499/500/502/503/504), so a sale during a sleep is not lost — but the buyer waits.

Any Docker host works too: `docker build -t k-saju-voice . && docker run -p 8000:8000 --env-file .env k-saju-voice`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest                                   # 424 passed (live tests skipped)
RUN_LIVE=1 pytest tests/test_realtime_live.py -v   # real OpenAI key required
python scripts/check_webrtc.py           # with the server running: SDP + ICE + data channel
```

What is covered:

- `tests/test_saju.py` — Ipchun/節 boundaries (to the minute), known charts, day-cycle continuity,
  lunar conversion incl. invalid leap months, time zones, unknown time, element percentages,
  cross-validation against `lunar-python`.
- `tests/test_api.py` — landing (both payment providers), chart preview and validation, demo tokens,
  single use, expiry, OpenAI-down handling (link preserved), the demo's three-step prompt and its
  start card, the calculated 2027 month windows, report creation + `.md` download, LLM
  failure fallback, email-not-configured path, Gumroad Ping (form + JSON, signature, URL secret,
  seller/product pinning, idempotency, refunds and disputes, refund-before-sale, test pings, `/thanks`),
  Lemon Squeezy webhook, health.
- `tests/test_demo_steps.py` — the free minute's three steps against the calculation behind each:
  2025/2026 read by the same engine, 調候 temperature, the chart's own 沖刑, each 2027 month's ten
  god and the element it supplies, and the tension rules the paid reading and its continuation keep.
- `tests/test_analytics.py` — the visit funnel (landing, room, chart, demo, paid start, checkout
  click, payment ping, extension click/ping), arrival sources (referrer host and utm_source folding,
  `direct`, our own pages ignored, no URL kept), crawler filtering, the beacon whitelist, that only a
  counter is stored, that a broken counter leaves the page working, and the token-guarded `/stats`.
- `tests/test_korean_warmth.py` — the paid five minutes keep their Korean register (정·한, the
  energy that is steadied or opened, 인연의 결, one glossed Korean word), stay a mirror rather than
  a map (inner weather named, no event/person/amount/outcome), console rather than frighten (위안:
  the weight named, the season turning and not their fault, rest allowed, relief at the close),
  close on a line worth repeating with no referral ask, and carry the calculated hits and the two
  years behind; “prescription” appears in no prompt, template or page.
- `tests/test_three_part_set.py` — the set holds: the fallback report carries both written parts and
  every fixed heading; a model that writes two sections still yields the whole summary; the year
  section has an Ipchun minute and two halves; the concern section appears only when the concern is
  not the year; the free minute gets Part 1 only and the paid text never reaches its page; the
  report page, the mail and the `.md` all show the three parts, and the mail carries the charm's
  month and line.
- `tests/test_talisman.py` — the talisman is drawn only from the chart the reading used (glyph, Day
  Master's picture, the calculated opening month and its dates, the two seals), carries no birth
  date, hour, pillar or name, and warns about nothing; a chart with no 2027 opening still gets a
  calculated month; the gate holds — a paid report and the paid end screen hand the talisman over,
  a free report and the free minute's start reply do not, and the free screens carry the promise
  instead; and `talisman.js` and `consult.js` parse under esprima.
- `tests/test_same_question.py` — one chart, one question, one answer: the text model is asked at
  `temperature=0.0` and the request body says so, and an answer already given is kept and handed
  back — typed room, voice room and streamed room, same words and same sentences, one model call,
  both turns still written for the report. Case, spacing and the closing `?` do not make a new
  question; another question, another chart or another reader does; a short pointing question
  carries the turn before it; the free preview's minute is what closes it, not a question count; the
  table is an LRU.
- `tests/test_topic_focus.py`, `test_luck_transitions.py`, `test_pair_precision.py`,
  `test_year_names.py`, `test_ask_chips_share.py` (added 2026-12-15) — the question's own marks by
  subject (and that "birth date" is not a love question), the 교운기 window around every turn of the
  decade, the spouse star across a pair, the month that shares a year's characters and the sentence
  that forbids confusing them, the three chips (free room only, sent by one tap, gone once asked) and
  the share line that carries no birth detail. `test_master_expertise.py` and `test_demo_chat.py`
  moved their prompt ceilings by the size of the two calculated blocks the reading gained.
- `tests/test_realtime_live.py` — creates a real ephemeral key and speaks one turn through the
  Realtime API, asserting audio deltas and a transcript come back.
- `scripts/check_webrtc.py` — performs the same WebRTC handshake the browser does (offer → SDP to
  `/v1/realtime/calls` → answer → ICE → data channel), proving the browser path with real audio.

## API reference

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Landing page: K-Saju hero, first-screen free chart calculator, comparison, sample report, pricing, FAQ |
| POST | `/api/chart-preview` | `{birth:{…}}` → chart JSON for the landing page's free calculator (no sign-up, no OpenAI call, rate-limited) |
| POST | `/api/chart` | The same calculation under its original path, kept for older pages and clients |
| POST | `/api/track` | One anonymous visit counter: `{event:"checkout_click"}` from the buy button → 204, always |
| GET | `/demo` | The free typed preview: issue a demo session and redirect to `/start?token=…&mode=chat` |
| GET | `/demo-room` | The same room under its older address (any `mode` in the link is answered with the typed room) |
| GET | `/r/<token>` | The same private link, short enough to keep as a bookmark |
| GET | `/admin/free-test?token=` | **Owner only.** Mint a free test reading (`kind=paid` five minutes + report + charm, or `kind=demo` the free minute) and open it; never counted, never capped |
| GET | `/thanks?[sale_id=]` | Post-purchase landing (Gumroad Redirect URL target) — save-your-link page |
| GET | `/privacy` | Privacy policy — what is collected (birth details, voice, email, demo IP), who processes it, how to delete |
| GET | `/terms` | Terms of service — reflection-not-advice, 18+, $4.99 via Gumroad, delivery, refunds, acceptable use |
| GET | `/retrieve` | Lost-link form (email address) |
| GET | `/api/purchase` | `sale_id` → the `/thanks` answer as JSON (state, start link, minutes left); what the page re-checks while a Ping is on its way |
| POST | `/retrieve` | Look the purchase up and return/email the link or report |
| GET | `/start?token=` | Intake + consultation room |
| POST | `/api/consult/start` | Claim token, compute chart, return an ephemeral Realtime key (VAD + transcription; it does not answer on its own) |
| GET | `/extend?token=` / `/extend?report=<id>` | Back into a paid reading for another five minutes (chart, reader and transcript restored) |
| POST | `/api/consult/extend/checkout` | `{token\|session_id}` → the Gumroad extension link for this reading (nothing granted) |
| GET | `/api/consult/extend/status` | `?token=` → `{pending, used}` — polled while the buyer pays |
| GET | `/api/consult/extend/watch` | `?token\|report` → `{pending, used, ready}` — the cheap three-second ask of a page left open; own larger bucket |
| POST | `/api/consult/extend/claim` | Spend one paid extension: new Realtime key with the transcript so far |
| POST | `/api/consult/voice-turn` | One spoken turn, whole: `{session_id|token, mode: answer\|opening\|cue, message?\|audio?, directive?, turns}` → `{reply, model, index, remaining_sec}` from `gpt-4.1` with the master's whole chart; the turn is written back to the session. Kept for a browser that does not stream |
| POST | `/api/consult/voice-turn-stream` | The same turn as server-sent events: `start` (`index`), then a `sentence` per finished sentence (`{index, part, text}`) as the model writes it, then `done` (`{reply, model, parts, index, remaining_sec, partial}`). The turn is stored as it grows, so each sentence can be spoken at once |
| POST | `/api/consult/speak` | `{session_id|token, index?, part?}` → `audio/mpeg` for that stored turn — the whole turn, or sentence `part` of it — word for word, in the reader's voice (`gpt-4o-mini-tts`); `X-Turn-Parts` says how many sentences the turn has |
| POST | `/api/consult/finish` | Transcript → written report, returns `/report/<id>` and the report's mail status |
| GET | `/report/<id>` | Report page (printable) |
| GET | `/report/<id>.md` | Markdown download |
| POST | `/api/report/<id>/email` | Email the report |
| POST | `/api/webhook/gumroad` | Gumroad Ping (form-encoded; sale, refund, dispute) |
| POST | `/api/webhook/lemonsqueezy` | Signed Lemon Squeezy webhook |
| GET | `/health` | Config + session counters + today's anonymous visit funnel (no secrets) |
| GET | `/stats?token=` | Day-by-day visit counters (needs `ADMIN_TOKEN`; 503 when unset) |
| GET | `/api/realtime/probe` | Live model/voice check (admin, rate-limited) |

`GET /health` example (secrets are never included):

```json
{"status":"ok","openai_configured":true,"model":"gpt-realtime-2.1","voice":"coral",
 "email":"off","payment_provider":"gumroad","checkout_configured":true,
 "gumroad":{"ping_path":"/api/webhook/gumroad","verification":"signature",
            "seller_pinned":true,"product_pinned":true,"test_pings_mint":false},
 "saju":{"range":[1900,2050],"jasi_mode":"jo"}}
```

## What the intake asks for

Everything the chart needs is two answers in the open: the **date of birth** (typed or from the
calendar) and, right under it, **solar or Korean lunar** plus the **birth hour** — a lunar birthday
read as solar draws the wrong year and month pillars, and the hour is the fourth pillar. The gender
is one tap beside them, never required, and clearable by tapping it again. The hero, the free chart
calculator, the free room and the paid room all show those; only the first name, the birth time
zone, the email and the focus stay in one closed “Optional details” line. The demo opens by itself
when the landing page carries the date; the date, the gender, the calendar and the hour ride in the
link (`?dob=…&gender=…&calendar=lunar&birth_time=05:30`) and in `localStorage`, so the room never
asks twice. No hour is invented: the time field opens empty, “I don't know my birth time” turns it
off, and the chart is drawn from three pillars until someone gives one.

## Three sentences, then the floor

The reader is a master, not a narrator. `prompts.py` holds the rule at the top of the master
instructions: **two or three spoken sentences, about thirty-five to fifty-five words — the chart's
evidence, what it is doing in their life, the date it turns, and one move — then stop and wait**.
There is no fixed reassurance sentence tacked onto an answer: comfort is said once, where the chart
earns it, in the reader's own words. Nothing else is volunteered, and the next month, element or
practice waits until it is asked for. The payment opening is one clean sentence and an open door
("what would you like to know?"), the free minute keeps its own one-sentence-a-turn shape, and the
free minute's timed cues only fire while the visitor has said nothing at all (`state.seekerSpoke`):
once they speak, the minute answers their question instead of keeping the clock's schedule.

What the reader is handed to be that specific: `saju.prompt_context` writes out the four pillars,
the Day Master, the element counts and what is missing, each pillar's **ten god** against the Day
Master (十神), every meeting already inside the chart (合·沖·刑·害), the temperature it was born into
(調候, 한난조습), the 2027 丁未 year pillar with what its stem and branch do to theirs, the 2027
month windows that meet the Day branch with the date each one opens, and — since 2026-12-15 — **the
ten years behind**: `saju.past_years` reads 2016–2025 (and this year so far) as ordinary 60-cycle
pillars, year by year, with the ten god each stem is to the Day Master, 天干沖·合 with the Day stem,
what each branch does to all four pillars, and the 대운 band it fell inside with the real dates it
turned; the years that moved the chart are ranked, so a reader can place a past stretch — "2022, 壬寅:
寅 on your 巳" — and ask what it was instead of guessing. The instructions ask for one of these per
answer — 원국, 작용, 시기, 한 수 — and for the month's date whenever the question has a date in it, and
they ask for one short line (촌철살인) that lands rather than a paragraph that explains.

The pace matches: the voice is `OPENAI_REALTIME_SPEED=0.92` (both the GA session and the legacy
body) — a bright, young `coral` at just under natural speed, brisk enough that the reading does not
drag — and a chat answer is typed into its bubble one letter every 50 ms — about twenty characters
a second — instead of appearing in one frame.

The prompt is short on purpose. It used to be 41,352 characters — 7,743 words — and its first line
described a light "Seoul friend in her late twenties", so a low-latency model answered like one.
The reader is now `MASTER_INSTRUCTIONS` (about 3,200 characters: the master's identity, the four
moves, the plain-English rule, the Korean register, the guardrails and the close), one reader's
character in two lines, and the calculated chart — `5,800–6,400` characters in all, with the chart
nearly half of it. The free minute adds its sixty-second note and nothing else.

## The same question, the same answer

A reading that changes its mind is not a reading. The founder asked one question twice in a live
test and heard "he will pass" and then "it looks difficult" — the reader guessing. Two locks now
hold it: the text model writes at **`temperature=0.0`** (`OPENAI_CHAT_TEMPERATURE`, default `0.0`;
`realtime.chat_reply` and `chat_reply_stream`), and **every answer is kept** by `chatcache.py`, so
the second ask is handed back the first answer instead of being written again — in the typed room,
the whole-turn voice room and the streamed one, sentence for sentence. A question is "the same" by
its chart (birth input and four pillars, plus the partner's in a pair), the room (free preview or
paid), the reader, and the question itself flattened of spacing, case and its closing `? . !`; a
short ask that only points ("what about that?") also carries the question before it in its key. The
table is an LRU of `CHAT_CACHE_MAX` answers (800) in memory, and `/health` reports its temperature
and its `entries`/`hits`/`misses` under `consistency`.

## The verdict is decided before the answer is written (2026-12-15)

The founder tested the reader again: **"여전히 이랬다 저랬다해. 합격 불합격을 다른 질문으로 하면"** — ask
"대학 붙을까요?" and then "이번 수시 합격 가능성 어떨까요?" and the same chart answered on two sides.
Neither lock above could catch it: the temperature was already 0.0, and `chatcache` only hands back a
question it has seen *word for word*. What was missing was a decision taken before the model wrote
anything — the engine weighing the chart once and fixing the direction.

**`saju.topic_verdict(chart, "exam" | "money" | "love" | "career")`** does that in plain arithmetic,
and `saju.verdict_anchor(...)` writes it as the first block of `topic_focus`:

```
DETERMINISTIC VERDICT ANCHOR: EXAM = Uphill (score -3, core reasons: the pans — 인성 1 + 관성 2 = 3
against 재성 2 + 비겁 2 = 4; 2027 丁 is 정재 to your 辛 — the year pulls the other way; 未 meets your
day branch as clash (沖) — the seat is contested)
```

| The subject | The two pans | Who stands on each side |
|---|---|---|
| EXAM (합격·입시·수시·정시·자격증) | 인성 + 관성 ·against· 재성 + 비겁 | the paper and the seat given, against the money and the rivals |
| MONEY (재물·돈·매출) | 재성 + 식상 ·against· 비겁 + 인성 | wealth and what produces it, against the rivals and the ease |
| LOVE (연애·결혼) | the spouse star (재성 for a man, 관성 for a woman) ·against· 비겁 | the person, against the crowd in the same line |
| CAREER (직장·이직·진로) | 관성 + 식상 ·against· 비겁 + 인성 | the office and the craft, against the rivals and the comfort |

The margin between the pans is the score, and the weather on top of it is one step each: the year's own
god over the day master, the branch **2027 丁未** sends against the pillar that subject lives in, the
same for **2026 丙午** behind it, the decade they are living (`대운`), the scholar star (文昌·學堂), the
charm (桃花·紅艶), 재고 opened or not, 驛馬. From **+2** up the verdict is **Leans Yes** (붙는 쪽으로 기울어
있음), from **−2** down **Uphill** (기운이 눌려 있음), and between them **Close Contest** (접전) — the
three words the anchor hands the reader. Nothing here reads the wording of the question, which is the
whole point: two ways of asking one thing return one number and one line. Over 200 random charts the
three come out roughly 25–35% each, so the anchor is not a flattering "yes" machine.

**The rule that stops the flip** rides in `MASTER_INSTRUCTIONS` (both typed rooms and the paid voice
turn): when a `DETERMINISTIC VERDICT ANCHOR` line is present, the first sentence gives that direction,
however the seeker phrased it — "will I pass?" and "could I fail?", "붙을까?" and "떨어질까?" are one
chart and one direction, and a question that leans the other way is a question, never a new reading. A
two-person reading carries **no** anchor: its own note forbids a verdict on the bond, so nothing may
overrule it.

**A follow-up keeps its subject.** "그럼 떨어질까?" names no subject by itself, so `_question_with_context`
(typed room and voice turn) reads it together with the seeker's own earlier words — the direction holds
across the two questions. A question that names its own subject is always read alone, so a new subject is
never dragged back to the old one. `chatcache` is untouched: the key is still the question as asked.

## The question is read before it is answered (2026-12-15)

A free visitor who does not know what to type is the bottleneck this room was losing, and an answer
that opened with a tour of the pillars before it answered was the second. Three things changed:

- **Three questions to tap** (`#askChips`, under the free room's type box, demo only). Each chip sends
  itself on one tap — `setupAskChips` sets the box and calls `sendTyped()` — and `paintAskChips` shows
  the row only while the room is free and no question has been asked; a failed turn brings it back.
  Two chips to a row, so three of them wrap to two lines at 390 px.
- **Share this reading** under every finished answer: the sharpest sentence of the turn and
  `https://ksajuvoice.com`, through `navigator.share` when the device has it and the clipboard after
  that, with a toast ("Copied — paste it anywhere.") as the confirmation. `shareQuote` **strips a birth
  date, a birth time and any "born …" clause first** — a share carries no personal detail, only the
  line and the address.
- **The topic focus** (`saju.topic_focus`, handed to both typed rooms and the paid voice turn by
  `prompts.build_demo_chat_instructions(..., question=…)` and
  `prompts.build_master_instructions(..., question=…)`). The question decides which marks the engine
  puts in front of the reader, so the answer starts on the right letters instead of listing them:

  | The question | The marks it gets |
  |---|---|
  | love · marriage · a partner | the spouse palace (Day branch) and what meets it inside the chart and in 2027; the spouse star by gender (재성 for a man, 관성 for a woman); 桃花/紅艶 where they sit; the months that combine with the spouse palace |
  | money · work · business | 재성 and the 식상 that produces it, counted with where each sits (hidden stems included); 재고 (辰戌丑未) and whether the year's branch opens or presses it; the months whose stem is 재성 or 식상 |
  | an exam · study · documents | 인성 and 관성, counted; 文昌 and 學堂 where they sit; the months whose stem is 인성 or 관성; whether the day master can carry a long preparation |
  | health · energy · the body | the thin and the heavy element, the climate it was born into, and the 2027 months that clash, harm or punish the Day branch |
  | no subject (timing, "about me") | the chart's own three marks — the spouse star, the thin element, the month that asks the most |

  A question with two subjects gets both blocks, never three (`question_topics(question, limit=2)`).
  Every line is a count, a relation or a date the engine already computed, and the block closes on
  the rule: name one or two of them, never list the block.

**교운기, the turning decade.** `saju.daewoon_bands` now carries each band's `turn_year` and the
five-year window around it, `daewoon_transitions()` names the decade that is left beside the one that
arrives (with the real date 대운수 puts it on), and every past year inside a window is marked in the
ten years behind — `_past_line` says "교운기 — 2 years before the decade turns in 2027". The block's
rule is explicit: a turning year is spoken as the footing moving, never as an event.

**A month is never a year.** 2026 is 丙午 as a *year*, and 丙午 is also the month inside 2027 from
6 June — a live answer once said "this year's 丙午" and put July 2027's dates on it. Three things stop
it now: `sewoon_months` marks every month whose two characters match a nearby year
(`shares_year_name`), the month block says "a MONTH, not the 2026 丙午 year" beside it, and
`prompts.year_name_guard()` rides in `date_context` with the sentence the reader may not forget
("never \"this year's 丙午\", never a 2026 date on it").

**The pair, one mark deeper.** `saju.pair_spouse_stars` adds the classical mark nobody calculated:
whether the other person's day master *is* this person's spouse star (재성 for a man, 관성 for a
woman). It rides in `compatibility_context` and in the love block of a pair reading, beside the day
masters' 合·沖, the spouse palaces' 六合·三合·方合·沖·刑·害, and the element each answers in the
other's 용신.

## The year they name, and the questions they came to test you with (2026-12-15)

The owner tested the reader with a sentence: **"내가 어릴때 교통사고를 당했어. 7세에. 근데 못맞추네"** — and he was
right. `saju.prompt_context` carried the year ahead (2027) and the ten years behind, so 1980 was
nowhere in front of the model; nothing about the year he was seven ever reached it. His chart
(癸丑 甲寅 辛巳 癸巳) shows exactly what was missed: **1980 庚申** brings the third branch, and 寅·巳·申
complete **三刑, the three-way punishment**. The engine calculated the 沖 and the 刑 pair by pair and had
no name for the triple.

**The period a question names** (`saju.asked_periods`, `saju.asked_years_context`). The question is read
for every period in it, and each one is calculated like any past year (pillar, ten gods, 沖·刑·三刑·害·合,
the decade it fell in):

| In the question | What is calculated |
|---|---|
| a four-digit year (`1979`, `1980년`) | that year, if the person was alive in it |
| an age (`7세`, `만 7세`, `age 7`, `at 7`, `7 years old`, `when I was 7`) | **both counts** — `birth + age - 1` and `birth + age` |
| a life stage (`어릴 때`, `유년기`, `childhood`, `as a kid`, `20대`, `twenties`, …) | the range (childhood = birth to 12), and the four years inside it that moved most |

Two ages are carried because a Korean speaker who says "seven" may mean the count that starts at one
(1979 here) or the count on the birth certificate (1980): choosing one and being wrong by a year is
how a reader looks like they guessed. The block is injected by `prompt_context(chart, question=…)`, so
the paid turn, the free chat room and the free minute all carry it, and it names what to do with it:
that year's hanja, the branch it met, the decade it fell in, one line of what it felt like inside —
never what happened.

**三刑 apart from 刑** (`saju.triple_punishments`). A year that completes 寅巳申 or 丑戌未 is scored above
every pair (18 points on top of the clash), marked in the year's line as `三刑 寅巳申 (申 the year · 寅
month · 巳 day)`, and named first when the year is ranked. For the owner's chart, 1980 reads:
`1980 庚申 (金/金), age 7: 庚 겁재 · 三刑 寅巳申 · 六合·刑 day 巳 · 沖 month 寅 · 대운 癸丑 식신`.
A chart that does not hold the other two branches reports none — the absence is a fact too.

**The whole life, when they ask you to guess** (`saju.life_turning_points`, `turning_points_context`).
"When was the hardest year of my life?", "guess my past", "언제 힘들었어", "떠보" — a probe, not a question
about 2027. The engine scans **every year from birth to today**, scores it by the same arithmetic, and
keeps the top three, spaced three years apart so one event is not counted three times. On the owner's
chart: 2016 (교운기 + 三刑), 1986 (교운기 + 害·刑 + 伏吟), **1980 (三刑, age seven)**. The block opens only for
a probe, so a reading about next year does not pay for a scan of 1979.

**The blocks a 점집 visitor asks for.** `topic_focus` grew five subjects, all counted, all reaching
into 藏干 — a star that is nowhere on the four stems may still be sitting in a branch:

| Subject | The marks |
|---|---|
| `self` — "what do I hide?" | the Day Master and its image, the loud and the thin god, 관성 (the face kept) / 인성 (what is kept back) / 식상 (what leaks out), the stems under the Day branch, 華蓋 |
| `career` — job, aptitude, business or employment | 격국, 용신, 식상·관성·재성 counted, 驛馬 and 華蓋 where they sit, the stems under the month and day, and 관성 against 식상+재성 as the balance between an organization and one's own work |
| `roots` — ancestors, the house they came from | the Year pillar as 조상·초년, what its branch meets, the first 대운, 空亡 on the root, the stems under it |
| `parents` — parents and siblings | the Month pillar (부모·형제궁) and its meetings, 인성 (mother) · 재성 (father) · 비겁 (siblings) counted, 空亡, 藏干, 六親 counts |
| `children` — children | the Hour pillar (자녀궁) and its meetings, the child star by gender (식상 for a woman, 관성 for a man), 藏干; with no birth time it says once that the hour is not in the chart |
| `family` — the marriage bed, in-laws, relatives | the Day branch (배우자궁), the spouse star's household against the Month branch (the family you came from) and the Day branch (the bed) — 沖·刑·害 between them is how close the two families end up living — plus 비겁·인성 for 인덕, 藏干 |

**They are testing you** (`prompts.PROBE_NOTE`, `DEMO_PROBE_NOTE`, `ASKED_PERIOD_NOTE`). The rules now say
it out loud: answer first from the calculated block the question points at, never "saju cannot say" and
never "tell me first"; for a named year, say the year carried a hard meeting at the level of **"your body
or your world was knocked that year"** — and never a disease, an accident type, a name or a month inside
it. Fear-selling stays banned; the reading just stops dodging.

Tests: `tests/test_asked_years.py` (33 cases — both age counts, a year, a stage, the 寅巳申 and 丑戌未
triples, the whole-life scan, all ten probe questions routed to a block, and the prompt that carries
them). The paid prompt grew about 1,100 characters for the probe frame and up to ~1,500 more when a year
is named (`test_master_expertise` moved 18,600 → 19,600 for that reason; the 11,200-character ceilings in
the older tests were already failing since the ten years behind were added).

## Chat or voice: two doors on every card

Each of the ten AI readers carries two entry buttons in the reel and in the grid:

- **💬 Chat** → `/demo?reader=<id>&mode=chat` — the room opens in typing mode and **never asks for
  the microphone, and never opens a Realtime channel at all**. The typed room is its own room: the
  server writes the first line (`build_chat_opening`), and every question after it goes to
  `POST /api/consult/chat`, where **`gpt-4o`** (`OPENAI_CHAT_MODEL`) answers from the same compressed
  master's prompt — the whole chart, the four moves, nothing else — and the reply is typed into the
  bubble at the usual 20 characters a second. A text model can afford the deeper reasoning a chat
  turn has seconds for; the low-latency Realtime model is kept for speech. Nothing reaches the
  speaker because nothing is ever spoken. A reading that starts in chat and asks for Voice gets a
  Realtime secret for the minutes that are left (`/api/consult/start` on the claimed link).
- **☎ Voice** → `/demo-room?reader=<id>&mode=voice` — the microphone is requested on entry (a blocked
  mic still joins: the reading continues in typing mode, as before).

`/start` accepts `mode=chat|voice`. In the **free demo** that answer *is* the start button: the
intake shows the birth date and `Start 1-Min Free Chat` (or `… Free Voice`), and the other mode is
one link away — no second choice screen between the visitor and the first minute. A **paid** room
keeps the two-card choice, because the visitor has already paid and may change their mind there.
Inside the room a **Chat / Voice** switch sits in the compact bar and
works at any moment of a live session: switching to Chat swaps the microphone track for a silent one,
mutes the player (`audio.muted = true`, `volume = 0`), sends `session.update` (`session.type: "realtime"` is required)
with `output_modalities: ["text"]` and opens the type box — so a reading that started in voice goes quiet
the moment it is asked to. Switching back to Voice asks for the mic again (`replaceTrack`, same
session, same timer, nothing re-entered), unmutes the player and restores `["audio"]`.
The API takes exactly `["text"]` or `["audio"]` — not both — so a voice answer keeps its
`response.output_audio_transcript` and a text answer streams `response.output_text` parts.

## Coming back in: voice or chat first

A paid reading whose tab closed is picked up from the same link for the minutes it still has — and
the room no longer opens a voice channel the instant the page loads. It shows the reader, the four
pillars of the stored chart and the clock (`4:20 left`), with one choice: **☎ Voice** or
**💬 Chat**. Nothing connects, nothing plays, and no minute is spent while the buyer decides; the
clock and its 10-second beat start only after a choice, and a Chat choice resumes the same session
with a text-only one. The same sheet greets a `/extend` room, so five more minutes are never opened
in sound by surprise; “Continue” on the end-of-reading screen goes straight to the Gumroad card form
for that reading when nothing is paid yet (session id in the link, `?wanted=true`), and straight to
the room when the block is already paid.

The room itself is a conversation: the reader's profile photo, name, `AI reader` tag and time sit
above each left-hand bubble, the visitor's words are the right-hand gold bubbles, the state waveform
and remaining time live in a slim bar at the top, the four chart pillars ride under it, and the type
box is fixed to the bottom in both modes. The one-minute end card now leads with the answer the
minute withheld — the exact move for the month that asks the most and the two 2027 date
windows (see “The free minute as three steps” above) — and every legal line rides with it.

## Launch price

`PRICE_LABEL` is the price shown everywhere ($4.99 by default). `LIST_PRICE_LABEL` is the regular
price it is measured against ($7.99 by default); when the two differ the pages show the struck-through
regular price and a **Launch Special** badge — and nothing at all when they are equal. No rating,
order count or review is ever invented for a reader.

## Birth date: typed or picked

The free chart calculator on the landing page and the reading room both take a date of birth as
**typed digits** (`19730315`, `1973-03-15`, `1973.3.15`) or from the **calendar** next to the field
(an invisible native `<input type="date">` sits on the calendar button, so a tap opens the phone's own
picker). Either way the value is normalised to `YYYY-MM-DD` before it reaches `/api/chart` or
`/api/consult/start`, dates that do not exist are refused with a plain message, and the year range
stays 1900–2050. Nobody has to scroll a calendar back thirty years to enter an old birthday.

## Paid continuation (five more minutes, bought each time)

A paid reading ends after `SESSION_SECONDS` (300). Instead of dropping the customer, the room shows
**“Continue for 5 more minutes — $4.99”** with the report as the alternative. Time is never given
before payment:

1. `POST /api/consult/extend/checkout` returns the **extension product's** Gumroad link with
   `?ksession=<session id>` added (and `?wanted=true`). The room opens it in a new tab and polls
   `/api/consult/extend/status` every three seconds.
2. Gumroad confirms the payment to the ping webhook. `url_params[ksession]` names the reading, so
   the sale is attached even if the buyer pays with another address; without the parameter the
   newest open reading of that email is used. The sale id is the primary key of `extension_sales`,
   so a repeated ping can never add a second block. A refund revokes an unspent block.
3. `POST /api/consult/extend/claim` issues a fresh Realtime client secret for `EXTEND_SECONDS` (300)
   with the chart and the transcript so far in the instructions, so the reader continues the thread
   instead of starting the five minutes again. The grant is spent only after the secret exists.
   There is no limit on how many blocks a customer buys.

The room shows the remaining time (“3:12 left”), resets it to 5:00 after each extension, and writes
the report automatically if the customer neither continues nor finishes within three minutes. If they
pay from the report page instead, the report is rewritten under the same link with the longer
transcript. The free one-minute demo has no extension.

### The page that stays behind the card form

Paying is one press and then a second tab, so somebody has to notice the money — and it must not be
the buyer. Both screens a buyer can pay from, the end-of-reading screen (`reading_over.html`) and the
report, keep the Gumroad card form in a new tab and stay open behind it:

- The buy button keeps its one-press checkout (`?ksession=…&wanted=true`), `target="_blank"`.
- The press starts `/static/extend-watch.js` in the page that stayed: it asks
  `/api/consult/extend/watch` every three seconds — and asks nothing at all while the tab is hidden,
  because the buyer is on Gumroad — until `pending > 0`.
- The line under the button says **“Payment confirmed — opening your reading…”** and the page itself
  goes to `/extend?token=…`, where the paid block is already waiting and only the Voice/Chat choice
  is left. A guard (`leaving`) keeps a slow response from navigating twice; the watch ends after 20
  minutes with “reply to the receipt and a person will add the time”.
- The watch endpoint answers with the counts and nothing else. It has its own bucket (1,500 asks an
  hour) rather than the checkout's 180: a 20-minute wait is 400 asks, and sharing the small bucket
  would cut a patient buyer off after nine minutes.

Nothing is ever granted by watching — `pending` comes only from the Ping webhook, and the block is
spent only by `/api/consult/extend/claim`.

### Entering the site after paying

The home page remembers this browser's paid reading in the `kf_reading` cookie, and the line at the
top is chosen in this order:

1. **A paid block nobody has opened** — `Your 5 extra minutes are ready` / **`Continue my reading →`**
   to `/extend?token=…`. This wins even over a finished report: the money is already in, and the
   report is a page they have read while the five minutes are the thing they came back for. The bar
   is gold (`resume-bar-ready`) so it does not read as the usual reminder.
2. The written report, then a reading with minutes left, then an unopened reading.

The report page follows the same rule: with a block already paid its card says `Your 5 extra minutes
are ready` and offers the room, never the card form again.

## The 2027 talisman (부적)

A reading ends and the tab closes. What a buyer carries out is a talisman: **“Your 2027 Korean
lucky talisman”** — cinnabar (朱砂) and sepia ink on warm golden hanji (괴황지), a single great sigil
laid on in bold brush, the wide silence of the paper around it, the charm's seals, and the buyer's
Day Master cut into a red seal (낙관) at the foot of the right-hand column. The painting is an art
asset; the seals and the English small print are drawn over it as a 1080×1920 PNG in the buyer's own
browser, so nothing leaves the device and the image is theirs to keep or pass on.

- **Four wishes, four paintings — not one picture with a different seal.** A Korean 부적 is bought
  for a purpose, so the purpose is the whole painting: 💖 `love` (緣) a heart-shaped love-knot of two
  thick ribbons, one cinnabar and one antique gold, with two side strokes closing in; 💰 `wealth` (財)
  a wide coin-ring holding one huge bold money sigil — the horizontal, centered one of the four;
  🎯 `success` (成) three great loaded strokes leaping up the diagonal under the seven stars of the
  Big Dipper; 🛡 `protection` (安) an eight-sided fence of gate posts around one tall guardian sigil.
  Each is a 9:16 painting on warm golden hanji, hand-brushed with a wide loaded brush — a few heavy
  blunt strokes and a great deal of empty paper, never a field of small glyphs —
  `assets/talisman-wish-src/{wish}.jpg` is the source and
  `tools/make_talisman_wishes.py` fits it to the 1080×1920 sheet and writes
  `static/talisman-wish-{wish}.webp`. `talisman.WISH_ART` names the four, `build_talisman` carries
  the chosen one as `wish_art` (a locked preview carries it too — the painting is not the paid part),
  and `static/talisman.js` (`WISH_ART`, `paintWish`) draws it, washes it and lays the seals over it.
  The four silhouettes are different enough to tell apart at thumbnail size.

- **Five elements, one aura.** A Korean charm is cut for an element before it is cut for a person,
  and here the element is not a different sheet but a wash over the painting: 木 Wood runs
  pine-green through the gold, 火 Fire burns ember-warm, 土 Earth carries the mountain's ochre,
  金 Metal keeps the clean gold, and 水 Water sinks it into deep night blue (`ELEMENT_TINT` in
  `static/talisman.js`, set from `element_key`). The painting's own paper, border and brushwork stay
  exactly as painted; only the light over them changes.

- **What is on it, and nothing else:** the wish's painting, the year (丁未年) at the head, the Day
  Master cut into the red seal at the right and the wish's character mirrored at the left, then the
  chart's reading kept to the English small print at the foot: the wish's name, the Day Master's
  picture (`GENG · YANG METAL · COLD STEEL`), the 2027 month the chart opens in with its calculated
  dates, one warm sentence, the five elements (木 火 土 金 水) with the chart's own marked, the brand
  line and the address. A dark scrim runs under the small print so it stays readable on so busy a
  sheet. The charm is 9:16 (1080×1920) on purpose: the head of the sheet is kept quiet for a phone's
  lock-screen clock, so it can be saved to the camera roll and kept there.

- **The four are shown, not described.** The landing page lays the four side by side, all cut from the
  same sample chart (`talisman.sample_talisman_set`), each with its name, its one line and its prices
  (`Single · $3.99`, `Couple set · $7.99 (2)`): two columns on a phone, four across on a desktop.
  Each canvas is the real renderer at 0.66 scale, not a mock-up — a visitor sees exactly what the
  choice of wish changes before paying for anything.

- **Paid only, and it is the offer's last line.** The free minute is *promised* it — “Stay for the
  full five minutes and ⟨reader⟩ cuts you a 2027 Korean lucky talisman (부적 · bujeok) from your own
  five elements” — and a free report says the same and links to the price. The image, the download
  and the share button exist only on the paid end screen (the five minutes running out) and on the
  paid report. The gate is in `app.talisman_context(chart, paid=…)`, not in the page: a free session
  is never sent the talisman's payload at all.
  The landing page shows the sample chart's own charm beside the promise (the same drawing, no
  file to keep); the free minute and the free report are promised it, and only a paid reading is
  given it.
  **What is never on it:** the birth date, the birth hour, the four pillars and the name. A talisman
  someone photographs and sends to a friend has to be safe for a stranger to see, so
  `talisman.build_talisman` carries no field it could leak.
- `talisman.breathing_month` is the engine's own opening — the 2027 month whose branch meets the Day
  branch as a combination or a trine. Where a chart has no such meeting it falls back, in order, to
  the month that supplies the element the chart is thin in, the month that doubles the year pillar
  and then the month the year turns on. Every month it can name was calculated; none is chosen for
  effect.
- The sentence is picked from four, keyed to the Day Master and the Day branch, so the same person
  always gets the same one. All four end on the relief the reading ends on, and none of them warns.
- No price anywhere in it. “Keep my talisman” downloads `k-fortune-2027-talisman.png`; “Pass it on”
  opens the phone's own share sheet with the file attached when the browser supports it, and is
  hidden on the browsers that do not (the download is still there).

## The owner's own free test readings

The operator tests the service the way a customer meets it — free, and as often as they like —
without touching a card and without moving a single number a visitor made.

```
GET /admin/free-test?token=$ADMIN_TOKEN&kind=paid     # the real five minutes, the report, the charm
GET /admin/free-test?token=$ADMIN_TOKEN&kind=demo     # the free one-minute preview
```

- Both kinds are real sessions (the same room, the same OpenAI Realtime session, the same report and
  talisman at the end of the paid one), minted `is_test`: they are **never** counted as `view`,
  `paid_start`, `demo_start`, `demo_play`, `voice_start` or `chat_start`, never touch the day's demo
  caps or the per-network cap, never appear in `/stats`, and the report sweeper neither writes one
  up nor mails it. So the funnel and the sales numbers stay exactly as a real visitor left them.
- Every visit mints a fresh link, so testing again is opening the link again. The first visit also
  leaves an HttpOnly `kf_owner` cookie whose value is derived from `ADMIN_TOKEN` (never the token
  itself), so this browser can mint the next test from `/admin/free-test` alone. A wrong or missing
  token is a plain `404` — the path does not advertise itself.
- The room opens on its intake form so a real chart can be typed — date, solar or lunar, and the
  hour — and **waits for the button**: a clock never starts while you are still reading the page.
  `&sample=1` is the explicit one-tap test that opens on the sample chart (`?dob=1990-05-05`); any
  `dob=YYYY-MM-DD&concern=…&gender=…&calendar=lunar&birth_time=05:30` in the link fills the form.

`ADMIN_TOKEN` must be set in the Render dashboard (Environment). Until it is, the path answers 503 on
`/stats` and 404 here; `/health` → `owner_test.configured` says which.

### The reading's room — the long reading, and `&deep=0` for the one before it

```
GET /admin/free-test?token=$ADMIN_TOKEN&kind=paid        # the five minutes, the house reading
GET /admin/free-test?token=$ADMIN_TOKEN&kind=demo        # the free answer, the house reading
GET /admin/free-test?token=$ADMIN_TOKEN&kind=paid&deep=0 # the short room of before, to compare
```

The reading was sold as one breath a turn — three to five sentences, 70 to 140 words — because a
five-minute voice reading had to hold ten questions. Read as a customer on 2026-12-15, that was thin:
the same day master re-announced every turn, and a question that compared two things ("A works and B
does not — why?") answered with a general saju tour ("돈 주기 아까운", "해설이 똑같은 말만 반복해",
"설명이 설득력이 약해"). So the long reading became **the house reading that day**: every session a
visitor's money or visit earns — the five minutes, the free answer, a continuation — is answered with
`prompts.LENGTH_RULE_DEEP` (180 to 350 English words, or 700 to 1,300 Korean characters, in
paragraphs) and closes on `prompts.DEEP_NOTE`: each turn brings a mark the reading has not used yet
instead of restating the day master and the element counts, the per-turn slots (촌철살인 line, week's
move, scene) are instruments rather than a form, and a question that compares is answered as a
comparison — the seeker's own options named side by side, each with its reason, one honest clause
about what a chart cannot separate, then the part it can. The anchor's direction, the free room's
closing variable and every safety rule stay exactly as they are.

- `deep_mode` is 1 on every session `store.create_session` mints. It is never read from a request, so
  a browser cannot choose how its room is written. `&deep=0` on the owner's link (also `false`, `no`,
  `off`) is the only way a session is minted with 0 — the short room, kept to read the two side by
  side on one chart.
- The first boot after the switch moves the sessions already in the database onto the long reading
  (`meta.deep_default_since`, written once): a buyer's link lasts `PAID_TOKEN_DAYS`, and the thin
  reading is the one the switch was made against, so it should not outlive the deploy. An owner's
  `&deep=0` room minted afterwards stays short.
- The answer cache keys the two rooms apart, so a short answer kept for a question is never handed to
  a long room and a long answer is never handed to a visitor.
- `OPENAI_CHAT_MAX_TOKENS` is floored at `OPENAI_DEEP_CHAT_MAX_TOKENS` (2400): the long turn does not
  fit the old 900-token ceiling, and every room is now written under the long one, so a deployment
  still carrying 900 in its environment cannot cut a paying answer in half.
- A deep test session is still an ordinary test: same room, same five minutes, same report and charm,
  all `is_test` and out of every counter.

## Visit metering (anonymous)

The service answers two questions and nothing more: is anybody arriving, and does the money leak at
the checkout? Each step is one integer on a day, in the `events` table: `(day, event, route, count)`.

| Step | Event | Where it is counted |
| --- | --- | --- |
| Landing page opened | `view` `/` | `GET /` |
| Arrival source | `ref:<source>` `/`, e.g. `ref:quora.com`, `ref:t.co`, `ref:direct` | `GET /` (utm_source, else the referrer's hostname) |
| Consultation room opened | `view` `/start` | `GET /start?token=` (the room; `/extend` is `/extend`) |
| Free chart calculated | `chart_preview` | `POST /api/chart-preview` |
| Free demo issued / actually played | `demo_start` / `demo_play` | `GET /demo-room`, `POST /api/consult/start` |
| Paid room opened | `paid_start` | `POST /api/consult/start` on a paid session |
| Buy button pressed | `checkout_click` | beacon from `static/track.js` → `POST /api/track` |
| Payment confirmed | `pay_ping` | new reading sale in `/api/webhook/gumroad` (or Lemon Squeezy) |
| Continuation button / payment | `extend_checkout_click` / `extend_ping` | `/api/consult/extend/checkout`, extension sale in the ping |

The buy button goes straight to Gumroad, so no redirect of ours sits in the payment path. Instead the
page fires one fire-and-forget `sendBeacon` on the click; the endpoint accepts a single whitelisted
event name, is rate-limited per connection, and answers 204 whatever happens. Counters are written
after the response (`BackgroundTasks`) inside a `try/except`, so a broken counter cannot delay or fail
a request.

**Where visitors come from:** on `GET /`, `?utm_source=` is read first (lowercased, kept to
letters, digits, dot and hyphen, 32 characters at most), otherwise the `Referer` header's hostname,
folded to one short name — `www.quora.com`, `l.quora.com` → `quora.com`; `t.co` → `t.co`;
`m.youtube.com`, `youtu.be` → `youtube.com`; `l.facebook.com` → `facebook.com`; any `google.<tld>` →
`google.com`; a bare `utm_source=quora` → the same `quora.com`. No referrer at all is `direct`, and a
visit that came from our own pages is not counted as an arrival source. The URL, its path and its
query are never stored, so a shared Quora link carrying an id keeps none of it.

**What is never stored:** IP address (not even hashed), email, name, user agent, cookie, session or
visitor id, query strings, referrer URL (only the short source name above), birth details,
transcript. A row is only “this step happened N times on this day on this route”. Known crawlers, link previews (WhatsApp, Slack, Discord, Facebook), uptime
monitors and scripted clients (empty user agent, `curl`, `python-requests`, `httpx`, `headless`,
`playwright`, `bing`, `googlebot`, `gptbot`, `claudebot`, …) never enter the human funnel: they are
counted apart in `skipped_events` under `kind=bot` (`day, kind, event, route, count` — same anonymous
shape). One of our own checks is filed the same way under `kind=test`: a request carrying the header
`X-KSaju-Test: 1` (or the query flag `?internal=1`), or an owner test session (`is_test`).
`/health` reports them beside the human numbers as `human_views` / `bot_views` / `test_views` with the
compact `bot` / `test` breakdowns; `/stats` adds `human_today`, `human_last_days`, `bot`, `test`,
`skipped_by_day`, and `checkout_by_page` — a buy press carries the short name of its page (`home`,
`calculator`, `compatibility`, `fire-goat`, `day-master`, `room`, `other`; a beacon without one keeps
`/`), so a checkout click can be traced to the page whose button it was. Counters are pruned after 400
days.

Read them at `GET /health` → `analytics.today` and `analytics.last_days` (both public, totals only),
with the day's arrival sources under `referrers` (`{"quora.com": 12, "t.co": 5, "direct": 40}`),
or day by day at `GET /stats?token=$ADMIN_TOKEN` (503 when `ADMIN_TOKEN` is unset — set it in the
Render dashboard to use that page).

Limits, honestly: no JavaScript (or an ad blocker) on the landing page means the buy click is not
counted, so `checkout_clicks` can under-report while `pay_pings` stays exact. Prerendered caches and
RSS/LLM crawlers that do run scripts are not perfect; a human with a stripped user agent is counted
as a bot. None of it tracks a person, so there is no per-visitor count — only how many steps happened.

## Unit economics (estimates)

At list prices, a five-minute reading is metered in two places. The Realtime session is now only the
ears — about 5 minutes of audio in, no audio out — roughly **$0.05–0.10**; the master's answers are
text (gpt-4.1, a few thousand tokens a turn: cents across a reading) and the voice is
`gpt-4o-mini-tts` (hundreds of characters a turn: hundredths of a cent). The written report adds
about $0.002. That is a small fraction of the old shape, where one live speech model did the
thinking and the speaking at once ($0.35–0.65 of Realtime audio, mostly audio out). Gumroad takes
its percentage on top (around 10% of the sale at the time of writing). At $4.99 the margin is
comfortable; the two costs worth watching are long silences (the Realtime session still bills audio
in) and users who reload the page and start again with the same link — the link is single-use, so
they cannot. A paid extension is priced the same as the first five minutes ($4.99) and costs about
the same to serve, so each block sold carries the same margin; an hour of continuous reading is
twelve blocks, about $96 of revenue for a few dollars of model time.

## Privacy & safety notes

- Birth data is stored with the session so the report can be produced; it is not shared with anyone
  except OpenAI for voice/report generation. Payment data never touches this service (Gumroad
  hosts checkout); the Ping carries the buyer's email and the amount, not card details.
- `/thanks` is keyed on the Gumroad sale id — an unguessable identifier for one purchase. It offers a
  start (or resume) button only while that sale's reading can really be opened, shows the buyer's
  address only in masked form, lists no other sale, and shows nothing when the sale id has no
  session. `/retrieve` stays the way back for a buyer who only knows their email address.
- `/retrieve` reveals a link only for an address a Gumroad sale was actually made with, masks the
  address, rate-limits lookups per IP, and emails the link instead of printing it once an email
  backend is configured.
- The master introduces itself as an AI in the first turn; instructions forbid medical, legal,
  financial, investment and immigration advice, predictions of death/illness/disaster, and invented
  facts about the visitor.
- Every page carries the “guidance and reflection only” disclaimer.
- Set `DB_PATH` to a persistent volume, and delete rows on request (a single statement per session).

## Roadmap ideas

- Stripe Checkout as a second payment rail; Apple/Google Pay via Gumroad checkout is already available.
- Korean-language mode (`OPENAI_REALTIME_MODEL` instructions are already split from the chart text).
- Postgres store + admin page (today: `sqlite3 data/saju.db` and `GET /health`).
- Post-call email with the report attached as PDF.
- “Ask a follow-up by text” for 24 h after the reading.

## 한국어 안내

**무엇인가요** — 외국인이 브라우저에서 생년월일만 넣으면, 실제로 계산한 사주팔자(연·월·일·시,
일간, 오행 비율)를 근거로 AI 사주 선생님(영어)이 5분간 음성 상담을 하고, 끝나면 영문 리포트를
남기는 무인 서비스입니다. 전화 요금 없이 WebRTC로 동작합니다.

**바로 실행**

```bash
cd k-saju-voice
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # OPENAI_API_KEY 만 넣으면 됩니다
uvicorn app:app --port 8000
```

<http://127.0.0.1:8000> → 차트 미리보기 → **Try a demo** 로 음성·리포트 전체 흐름을 무료로
확인할 수 있습니다.

**수익화 연결 순서**

1. Gumroad에서 $4.99 단건 상품 생성 → 상품 링크를 `GUMROAD_CHECKOUT_URL`에(끝에 `?wanted=true`를
   붙이면 상품 페이지를 건너뛰고 바로 결제창이 열립니다). `PAYMENT_PROVIDER=gumroad`가 기본입니다.
2. Ping 주소 `https://<도메인>/api/webhook/gumroad` 등록(Settings → Advanced → Ping).
   인증은 세 가지 중 **하나는 꼭** 설정해야 합니다 — 핑 서명 시크릿(`GUMROAD_SIGNATURE_SECRET`),
   주소에 붙이는 비밀값(`GUMROAD_PING_SECRET`), 또는 `GUMROAD_SELLER_ID`/`GUMROAD_PRODUCT_ID` 고정.
   아무것도 없으면 엔드포인트가 503으로 거부합니다.
3. 상품의 **Checkout 탭 → Redirect URL after purchase**에 `https://<도메인>/thanks`를 넣고,
   영수증 사용자 문구(custom receipt text)에 “결제 직후 링크를 메일로 보내 드리며, 받은 영수증으로
   회신하면 사람이 직접 보내 드립니다” 같은 안내를 넣습니다.
4. `PUBLIC_BASE_URL`에 실제 주소, 메일 발송을 위해 `EMAIL_BACKEND`와 함께 Apps Script 웹훅
   (`EMAIL_WEBHOOK_URL`·`EMAIL_WEBHOOK_SECRET`, Render 무료에서 유일하게 동작) 또는 `SMTP_*`를
   설정합니다. **Render 무료 인스턴스는 SMTP 포트 25·465·587을 막으므로 Gmail 앱 비밀번호는
   시간 초과로 실패합니다** — 무료로 쓰려면 Apps Script 웹훅, 2525 포트 릴레이, 또는 유료 인스턴스.
   메일이 없으면 링크는 `/thanks` 화면과 `/retrieve`에서 보입니다.
5. Render는 `render.yaml` 블루프린트로 바로 배포됩니다. 무료 플랜은 디스크가 휘발성이라
   SQLite가 재배포 때 초기화되니, 실서비스 전에 디스크를 붙이거나 Postgres로 옮기세요. 그
   전까지는 `GUMROAD_ACCESS_TOKEN`(`view_sales` 권한)을 넣어 두면 `/retrieve`가 Gumroad 판매
   기록을 직접 조회해 링크를 되살립니다.

**결제 처리 규칙** — Gumroad Ping은 `x-www-form-urlencoded` 폼으로 오고 모든 값이 문자열입니다.
`price`는 미국센트, `test`/`refunded`/`disputed`는 `"true"`입니다. 한 `sale_id`는 한 번만 링크를
만들고(중복 핑은 무시), `refunded=true`·`resource_name=refund|dispute`·`disputed=true`이면 아직
쓰지 않은 링크를 회수합니다. Gumroad은 순서를 보장하지 않아 환불이 판매 핑보다 먼저 올 수 있는데,
그 경우 늦게 온 판매 핑도 링크를 만들지 않습니다. 테스트 핑(`test=true`)은 기본 무시
(`GUMROAD_ALLOW_TEST=1`이면 링크 발급). 응답에는 토큰을 담지 않습니다.

**확인된 것** — 만세력 계산(입춘·절입 시각 KASI 대조, 60개 임의 날짜 교차검증), 1회용 토큰과
Gumroad Ping(폼·서명·멱등·환불·셀러/상품 차단)·Lemon Squeezy 웹훅, 링크 분실 복구(`/retrieve`:
이메일로 판매 조회 → 링크 반환, 남의 이메일·환불·만료 차단, 레이트리밋, 메일 발송 경로 전환),
실제 OpenAI Realtime 음성 왕복(오디오 40여 청크 + 대본), WebRTC SDP·ICE·데이터채널 연결까지
테스트로 확인했습니다. 자세한 내용은 위쪽 영문 문서를 참고하세요.

---

For guidance and reflection only. Not medical, legal, financial or professional advice.
