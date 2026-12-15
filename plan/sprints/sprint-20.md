# Sprint 20: Hindi screens, and payments in parts

**Status:** planned in detail on 2026-12-15 (group 3); checked again on 2026-12-16 against the code of the branch `sprint-17`: nothing in it changes. It joins the old sprint 19 draft (clients and payments) and the
parts of the old sprint 20 draft that do not need real owners (Hindi screens, the card in Hindi with before and after). **"What real use showed" needs the owners using the app
online, so it moves to the next group** together with the deployment (D118, D129). The questions below are answered (D131). Waiting for Mohit's yes to the plan of sprints
18 to 21.
**Need:** could. **Size:** about 44 hours. **Ready by, at the latest:** Friday, 19 February.
**Branch:** `sprint-20`, from `sprint-19`. Local commits only until the end of sprint 21 (D130).
**Goal:** an owner who reads Hindi better than English uses the daily pages in Hindi; a client may pay before, in parts or every month, and nothing is forgotten.
**Checkpoint:** a login switches to Hindi and finds Home, the cards, writing down and "My work" in Hindi, without a broken page. A quote is paid one third before the work; the
owner records the client's yes after each part, and only then does the next part start. A monthly bill for support is prepared on its day and waits for the owner's yes, also
when the app was off that day. A quote without an answer after a week gets a text to send.

## What you will see at the end

1. **A switch "हिन्दी / English" for each login.** Home, the request cards, writing down and "My work" in Hindi. The control room stays in English.
2. A card of writing down in Hindi when the sentence was Hindi, with **before and after** for stock and cash.
3. **The way of payment for each quote:** everything before, in parts, or after the work; the parts always add up to the total.
4. **The client's yes after each part,** recorded by the owner; the next part starts after it.
5. **Bills that repeat every month,** for support, classes or rent, each prepared for the owner's yes.
6. **Asking after a quote** that nobody answered, as a text to send with WhatsApp.
7. In Money: **who pays late,** and how the money came (cash, bank, UPI, card).

## Questions, with my recommendation

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **Which pages in Hindi first?** | Home, the request cards, writing down, "My work". The control room and the builder stay English for now |
| 2 | **Who checks the Hindi?** | The agent writes it; **Mohit reads the file once** (about 10 minutes, in the review of the group) |
| 3 | **A library for languages?** | **No new library.** A small function and two JSON files (`en.json`, `hi.json`) are enough for four pages |
| 4 | **Ways of payment** | Before, in parts (the owner sets the parts; today's rule, two parts up to ₹50,000 and else three, is only the proposal), after the work |
| 5 | **How does the client say yes after a part?** | **The owner records it** (a button with the day). The link for the client needs the server (parked with the deployment) |
| 6 | **Repeating bills** | Prepared on their day each month and **waiting for the owner's yes**, every month. Pause and end. Made once per month, also when the app was off that day |
| 7 | **Asking after a quote** | Once, after 7 days without an answer (a setting of the company), as a text the owner sends with WhatsApp (D103) |

## What was checked in the code (2026-12-15)

| Finding | Where | What it means |
| --- | --- | --- |
| The frontend has no language files and no library for them | `frontend/package.json`, `frontend/src` | S20-02 adds a small `t()` and two files |
| A login has no language setting | `backend/app/models/auth.py` | A column `language` (`en`, `hi`) |
| The sentences of a writing card are built in the code of each kind, about 40 | `services/writing_money.py`, `packs/inventory/writing.py` | S20-03 moves them into `talk_data/sentences.json` with Hindi |
| The parts of a quote: `figures.split(total_minor, half_and_half_up_to_minor)` gives start, middle, end; the setting is in the quote playbook (`half_and_half_up_to_minor` 5,000,000 paise, `valid_days` 15) | `packs/client_work/figures.py`, `playbooks_data/quote.json` | S20-04 makes the way and the parts a choice of each quote |
| A part can only be done in order ("Another part comes first"), and then the bill is asked for | `packs/client_work/jobs.py:80-139` | S20-05 adds the client's yes in between |
| Quotes have `status` sent, accepted, declined, replaced, and `valid_until`, `answered_on` | `packs/client_work/models.py:32` | S20-07 finds quotes without an answer |
| A trigger has an idempotency key `trigger:<key>:<occasion>` | `services/triggers.py:185, 197` | With the month as occasion, a monthly bill is made once |
| Ledger entries have a kind (income, expense, …) but not how the money came | `backend/app/models/ledger.py:23, 42-54` | S20-08 adds `paid_by` |
| Late payers exist as an insight | `services/insights.py` (`late_payers`), `services/receivables.py` | S20-08 shows them in Money |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S20-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S20-02 | Frontend | **The daily pages in Hindi** | Every text of these pages comes from a file; long words do not break a page; a test finds no English left on them (Vitest) | 10 |
| S20-03 | Full stack | **The writing card in Hindi, with before and after** (moved from S14-18) | A Hindi sentence gives a Hindi card; before and after equal the records (tests) | 6 |
| S20-04 | Full stack | **The way of payment for each quote** | The parts always add up to the total (tests) | 7 |
| S20-05 | Full stack | **The client's yes after each part**, recorded by the owner | The next part starts only after it (tests) | 3 |
| S20-06 | Full stack | **Bills that repeat every month** | Once each month, also after a day off; pause and end; every one waits for a yes (tests) | 8 |
| S20-07 | Backend | **Asking after a quote** | Once, after the days of the setting, as a text (tests) | 3 |
| S20-08 | Full stack | **Who pays late, and how the money came** | Equal to the records (tests) | 4 |
| S20-09 | Review | Report, demo script, board, roadmap; the checkpoint played | All checks green | 2 |

## How to build each task

### S20-02 The daily pages in Hindi

1. Migration: `user.language` (`en` default, `hi`). `PUT /api/v1/me/language`. The switch "हिन्दी / English" next to the notice switch (`NoticeSwitch.vue`).
2. `frontend/src/i18n/en.json`, `hi.json`, `frontend/src/lib/i18n.js` with `t(key, values)` (the login's language from the session store; a missing Hindi key falls back to
   English and is listed by a test).
3. Every fixed text of `HomeView.vue`, the request cards (`ApprovalCard.vue` and the cards it uses), the writing components (`components/writing/`) and `MyWorkView.vue`
   goes through `t()`. Numbers and amounts stay as today (Indian format).
4. Vitest: each page in Hindi has no English word from `en.json` left; a long Hindi word wraps.

### S20-03 The writing card in Hindi, with before and after

The sentences of `services/writing_money.py` and `packs/inventory/writing.py` move into `talk_data/sentences.json` (keys in `en`, `hi`, `hinglish`), used with
`core/sentences.say`; the card's language is the language of the sentence (as the talk finds it). Each kind of writing also gives `before` and `after` (stock of each good,
cash) calculated by code from the records before saving; the card shows them. Tests: a Hindi sentence gives Hindi words; before and after equal the records after saving.

### S20-04 The way of payment for each quote

`Quote.payment_way` (`before`, `parts`, `after`; migration; old quotes = `parts`) and the parts as a list of shares that add up to the total (code checks; at most 5 parts).
`figures.split` stays the proposal for `parts`. The quote form gets the choice; the letter of the quote says the way in plain words. `JobPart` rows follow the chosen way
(one part for `before` and for `after`). Tests: the parts add up for odd amounts; changing the way of a sent quote makes a new version as a change does today.

### S20-05 The client's yes after each part

`JobPart.client_ok_on` and `client_ok_by` (migration). After a part is done, the owner presses **The client said yes** (with the day); `mark_part_done` of the next part refuses
before it (409, "The client has not said yes to the part before"). The bill of a part can be prepared before the yes, as today. Tests.

### S20-06 Bills that repeat every month

1. Table `cw_repeating_bills` (migration): `contact_id`, `title`, `amount_minor`, `day_of_month` (1 to 28), `starts_on`, `ends_on`, `paused`, `last_month` (the last month made).
2. A daily trigger (the beat tick) checks each repeating bill: when its day has come this month and `last_month` is older, it makes the bill **for that month** (idempotency
   key with the month), as a request that waits for the owner's yes; `last_month` is set. A day when the app was off is made up on the next run.
3. A part "Every month" on the Clients page: add, pause, end. Tests: the 31st and February; two runs on one day make one bill; paused makes none; ended stops.

### S20-07 Asking after a quote

A company setting `follow_up_after_days` (default 7, on This company next to the quote settings). A daily check finds sent quotes without an answer that are older; for each,
once, a text to send with WhatsApp (the button of D103) in the client's card and in "what next". Tests: once, not for answered or replaced quotes.

### S20-08 Who pays late, and how the money came

`LedgerEntry.paid_by` (`cash`, `bank`, `upi`, `card`, `other`; null for old rows; migration) chosen when money comes in (`MoneyCameIn.vue`). Money shows the late payers
(the insight `late_payers`) and the money of this month by `paid_by`. Tests: equal to the records.

## Order of building

S20-02, S20-03, then S20-04, S20-05, S20-06, S20-07, S20-08, S20-09. Each part ends with all checks and a local commit.

## Builds on

`packs/client_work/figures.py`, `jobs.py`, `invoices.py`, `services/receivables.py`, `services/insights.py`, triggers with a date, `core/sentences.py`, the writing of sprint 11.

## Cut first

Only with Mohit's yes (D131). If he agrees to cut: asking after a quote, then how the money came, then repeating bills. **Never cut:** the parts add up to the total; nothing is sent or paid by the app.

## Not in it

The link for a client (needs the server: parked with the deployment). Recharging credits in a test shop (needs Razorpay test keys from Mohit: parked). Tax on bills, late fees,
real payments, e-mails, a budget for each department. Festivals and the photo of a bill (need the owners: next group).
