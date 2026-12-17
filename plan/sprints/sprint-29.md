# Sprint 29: Repairs from the stop 2 review

**Status:** planned on 2026-12-17 (Opus 5.5, max). Waiting for Mohit's answers ([triage and questions](../proposals/outside-review-2.md)).
**Need:** must, before any push or merge. **Size:** about 40 hours. **Ready by, at the latest:** Monday, 21 December.
**Branch:** `sprint-29`, from `sprint-28`. Local commits only until the end (D146; the push and merge rule after the answers is D149).
**Goal:** every real bug of the stop 2 review is gone, each with a test that failed before the fix. Nothing new is built.
**Checkpoint:** the 15 steps of [stop-2-review.md](../reports/stop-2-review.md) are played again in Edge at four sizes (1366×700; 1280×800 at scale 2, which is
what the review agent had; 640×400; 390×844) and each ends as expected; the scan for covered buttons finds none; the `errors` table gets no new row during the run;
the Hindi scan finds no English text on the listed pages; all checks green.

## What Mohit will see at the end

1. Writing "@Aditi ..." twice quickly in a room never fails: the second line is kept and gets "The last question is still being answered." A failed send shows
   its error next to the text box, and the words stay in the box.
2. "Start from a ready-made company instead", with "Sample company", gives a full company: records, money, the team, a week of chat lines.
3. A list request that names card numbers, CVV, passwords, PINs, OTPs, bank account numbers or Aadhaar is refused at once, before any AI call, with a clear sentence.
   "PIN code" (the postal code) is allowed.
4. On a phone, a phone held sideways and a laptop, no bar or button lies over another button. The Aditi window closes when you go to another page on a screen
   where it covers the page.
5. The X of the task window closes it, on every page and every size, and a "Close" button at the bottom does the same.
6. People stand under the head of their department in the chart (a frontend developer under the product manager), not all under Aditi.
7. A staff login sees "Open the desk" only where it may open the desk, and gets no advice about buttons it does not have.
8. The owner accepts or sends back a person's work from Home and from the person's desk, not only under Control, This company.
9. One press on "Log in" sends one request; "Throw away" removes a draft.
10. Hindi: "Who owes you" can no longer be read the wrong way round, and no English is left on the owner and staff pages.
11. The days late of a customer are the same on every card; "1 AI call", "Try an Analyst"; example lines that fit their column; "On probation" on Control, Team.
12. The budget is shown working in the running app, with credits on, in the test database and with the stand-in model (no cost).

## Questions (in the [triage](../proposals/outside-review-2.md))

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | Repairs first, before any push or merge? | Yes |
| 2 | After sprint 29, if every check is green: push all branches and merge `sprint-29` into `main` without asking again? | Yes (like D130); red means nothing is merged |
| 3 | Laptops keep the top bar (no left sidebar)? | Yes; fix what covers buttons on small screens |
| 4 | Refuse any list request that names a secret, even "without card numbers"? | Yes; "PIN code" stays allowed |
| 5 | The ready-made sample is filled at once like `demo-fresh`? | Yes |
| 6 | Department heads become the boss of new posts in their department? | Yes; real companies are not changed by the repair |
| 7 | Prove the budget in the test database with the stand-in model? | Yes; the daily app keeps credits off (D105) |
| 8 | "measure": run `flask check-team` with Claude Haiku 5.5? | Yes; about 20 calls, about 1 cent, at most 5 cents |
| 9 | Lists stay under Office; `/control/lists` leads there? | Yes |
| 13 | Three money questions for each owner at the demo ([vision.md](../vision.md), point 10)? | Yes; S29-14 adds them to the demo script |

## What was checked in the code (2026-12-17)

| Finding | Where | Task |
| --- | --- | --- |
| **The chat 500.** `chat.write` opens a transaction, saves the owner's line, then calls `talk.say` for a mention. `talk.say` opens a nested `transaction()` and raises `AppError` "still_answering" (or "cannot_ask"). `_answer_mention` catches it and posts the sentence, **but the nested `transaction()` has already marked the whole transaction broken** (`info[_BROKEN] = True`), so the outer one raises `RuntimeError("A step inside this transaction failed ...")`, rolls back the owner's line too and returns 500 | `backend/app/services/chat.py:404-423` (`write`), `:426-460` (`_answer_mention`); `backend/app/services/talk.py:92-146` (`say`, raises at `:118` and `:121`); `backend/app/core/transaction.py:29-58` | S29-01 |
| The `errors` table holds four 500s on `/chat/rooms/<id>/messages` on 2026-12-17 at 06:57 IST, in pairs one second apart (the review's quick second message) | table `errors` in `businessos` | S29-01 |
| The chat page shows a send error at the top of the page, far from the text box; on a small screen it is out of sight | `frontend/src/views/ChatView.vue:96-108` (`send`), message at `:126-130` | S29-01 |
| **The empty ready-made sample.** `create_company` copies the template (departments, posts) and nothing else. The button "Fill it with made-up records" only works for a described company: `who_fills` needs `FILL_RECORDS` in the head's job, which only the builder's head has. The form promises "as a sample, its made-up records already" | `backend/app/services/companies.py:25-44`; `backend/app/scenarios/made_up.py:742-751` (`who_fills`, `can_fill`); `frontend/src/components/builder/AddCompany.vue:49-51` | S29-02 |
| `demo-fresh` already makes full samples from templates: business line, the extra team (`demo_teams.json`), `fill_company_with_records`, then chat lines | `backend/app/cli/demo.py:24-88` (`MADE_UP`, `_add_team`, `make_demo`) | S29-02 |
| Chat lines from saved work (`chat.lines_from_saved_events`) are written **only** by `demo-fresh`; "Fill it with made-up records" (`run_fill`) never writes them, so the rooms of a described sample stay empty | `backend/app/cli/demo.py:87`; `backend/app/scenarios/made_up.py:779` (`run_fill`) | S29-02 |
| **No refusal of the request.** `POST .../lists/ask` passes the owner's words to the Tool maker without a check. `list_check.check` only refuses secret **field names**; the model had already dropped the card fields itself, so the check passed and a "Customers" list came back | `backend/app/api/lists.py:130-158` (`ask`); `backend/app/services/list_check.py:46-53` (`is_secret`), `:60-100` (`check`); `backend/app/workforce/tool_maker.py:112-150` (`run_design_list`) | S29-03 |
| The forbidden words have no "bank account" or "account number", and "pin" also catches "PIN code", the Indian postal code (a false refusal) | `backend/talk_data/never_fields.json` | S29-03 |
| `api/lists.py:153` is the only place that creates a `tech.design_list` task | `grep DESIGN_LIST` | S29-03 |
| **The "desktop" of the review was a small screen.** The bottom bar exists only below 48rem (768 px); a real laptop gets the top bar with every page. The review's "1280×800" window was scaled twice, so pages saw about 640×400 CSS pixels. What it found there is real for phones held sideways and small windows | `frontend/src/components/frame/BottomBar.vue` (`@media (max-width: 47.99rem)`), `frontend/src/components/frame/TopBar.vue` | S29-04 |
| The Aditi window stays open across pages: its state is kept in `sessionStorage`, and only the links of the bottom bar close it. Below 80rem it covers the page; its button in the bar is then marked instead of the page (the "wrong tab" of the review) | `frontend/src/stores/talk.js:8-27`; `frontend/src/components/talk/TalkWindow.vue:127-130` (`follow`), `:398-405`, `:518-528`; `frontend/src/layouts/AppLayout.vue` (`.talk-button`, `@media (min-width: 80rem)`) | S29-04 |
| The round "Ask Aditi" button is fixed at the bottom right of laptops and can lie over the last button of a page; `main` has no room below for it | `frontend/src/layouts/AppLayout.vue` (`.talk-button`, `main`) | S29-04 |
| The task window: X and Escape call the same setter; it hides at once since sprint 22 (not reproduced then at 1366 and 390). The Aditi window (z-index 24) is below PrimeVue's drawer, so it does not cover the X. The cause must be found at the review's size | `frontend/src/components/TaskDrawer.vue:86-108`; `frontend/src/composables/useUrlSelection.js:24-28` | S29-05 |
| **Everybody reports to the CEO.** `add_ai_post` and `mark_person` set `reports_to_id` to the head for every post; the catalog has no mark for who leads a department | `backend/app/services/posts.py:252-300` (`:284`), `:333-357` (`:351`); `backend/builder_data/company.json` (`members`); `backend/app/services/building_blocks.py:92-106` (`MemberBlock`) | S29-06 |
| The desk route answers 404 for a desk a staff login may not open; the office shows "Open the desk" for everybody | `backend/app/api/members.py:92-95`; `backend/app/services/desk.py:35-36` (`may_open`); `frontend/src/components/office/OfficeList.vue:71`; `frontend/src/components/EmployeePanel.vue:140`; `backend/app/api/org.py:32-36` | S29-07 |
| A staff mention gets "Please give work with the buttons", but staff get no buttons (`people_in` gives contacts only to the owner) | `backend/app/services/chat.py:445-449`, `people_in` | S29-07 |
| The buttons for people's work live only on Control, This company, People | `frontend/src/components/people/WorkCard.vue`, `PeoplePanel.vue`; Home "Team today" in `frontend/src/views/HomeView.vue:35`; `frontend/src/views/DeskView.vue` | S29-08 |
| The reminder card keeps the days late of the day it was prepared; "Who is late" counts today. One day later they differ by one | `backend/app/workforce/reminders.py:206, 231`; `frontend/src/components/ReminderTexts.vue:56-57`; `backend/app/services/receivables.py:85` | S29-12 |
| "Who owes you" is "किसको आपको पैसे देने हैं", which can be read as "whom you must pay"; "Late" and "Money in" are not in the dictionary | `frontend/src/i18n/pages.hi.json:381` | S29-11 |
| An "Email" field is of kind `text`, so its example lines say "First example" | `backend/app/workforce/tool_maker.py:77-104` (`_SAMPLES`, `practice_rows`) | S29-13 |
| "I only know this company." | `backend/talk_data/sentences.json:19` (`other_company`) | S29-13 |
| **Already there, not a gap:** one agent loop (`app/runtime/agent.py`), a gate that gives each employee only the tools of its role file (`app/runtime/gate.py`, `roles_data/*.json`), limits on calls, cost and time in the gateway (`app/gateway/limits.py`) | | Triage, part C |

## Tasks

Every bug: write the test first, see it fail, then fix. Each task ends with its tests green and one commit.

### S29-01 The chat never fails on a quick second question (P0, 3 h) — done 2026-12-17

1. `backend/app/services/chat.py`, `write`: the first `with transaction():` saves only the owner's line and, if nobody answers there, the fixed line
   (`_say_who_answers`). It ends (commits) **before** `_answer_mention` runs. Then `_answer_mention` runs outside it.
2. `_answer_mention`: `talk.say(...)` now runs at depth 0, so its own transaction rolls back only its own work. On `AppError`, post the sentence with `say(...)`
   inside its own `with transaction():`. On success, save `details` (`talk_message_id`, `contact_id`) on the owner's line in its own `with transaction():` (load the
   line again by id; objects are expired after the commit). The staff branch posts its line in its own transaction too.
3. Search for the same mistake elsewhere: `grep -rn "except AppError" backend/app/services backend/app/workforce`. Where an `AppError` from a function that opens
   `transaction()` is caught inside an outer `transaction()`, fix it the same way. List what was found in the report.
4. `frontend/src/views/ChatView.vue`: a send error shows under the text box (role `alert`), with "Try again"; the words stay in the box (they already do).
5. Tests (`backend/tests/test_chat*.py`, the file that tests `write`): the owner writes "@Aditi how is cash?" and at once "@Aditi and stock?" while the first task
   is open → both 200, both lines saved, the second has the thread line "The last question is still being answered."; the same without the AI agreement
   (D68, "cannot_ask") → 200 with its sentence; a staff mention → 200 with the new staff line (S29-07); a question that works → one talk message, one task (no double).
   Vitest for the error under the box.

### S29-02 A ready-made sample is a full company (P0, 4 h) — done 2026-12-17

1. New `backend/app/services/samples.py` with `make_sample(owner_id, template_key, name, *, actor) -> Company`: the same steps `make_demo` does for that template
   (business line from `MADE_UP`, `_add_team` from `demo_teams.json`, `fill_company_with_records`, `chat.lines_from_saved_events`). For `product_maker` use
   `load_scenario` with the default scenario and `days=60`, named as the owner typed. For `generic_business`: create and `fill_company_with_records`. Move
   `_add_team` from `cli/demo.py` into the service; `make_demo` calls `make_sample`, so both stay the same.
2. `backend/app/api/companies.py`: when `is_sample` is true, call `samples.make_sample`; a real company stays exactly as today.
3. Time it on the laptop. Over 5 seconds: make it a background task instead and show the "records are being written" state of `FillWithRecords.vue`.
4. `backend/app/scenarios/made_up.py` `run_fill`: after the records are written, call `chat.lines_from_saved_events(company_id)`, so a described sample has chat
   lines too.
5. Tests: a ready-made `software_firm` sample through the API has contacts, money entries, the demo team and chat lines in at least two department rooms; a real
   company from a template has no records; `run_fill` leaves chat lines; `demo-fresh` still passes its test.

### S29-03 Secrets are refused before any AI call (P0, 2.5 h) — done 2026-12-17

1. `backend/talk_data/never_fields.json`: add "bank account", "account number", "account no", "a/c no", "acct no", "mpin", "cvv2", "card details", and Hindi
   "पासवर्ड", "ओटीपी", "कार्ड नंबर", "सीवीवी", "आधार नंबर", "खाता नंबर", "खाता संख्या".
2. `backend/app/services/list_check.py` `is_secret`: remove the allowed phrases "pin code", "pincode", "pin-code" from the text before the check, so a postal
   PIN code is not refused.
3. `backend/app/api/lists.py` `ask`: before `create_task`, if `list_check.is_secret(body.words)`: raise `AppError` 422, code `secret_refused`, sentence
   "This list cannot be made. Card numbers, CVV codes, passwords, PINs, OTPs, bank account numbers and Aadhaar numbers are never kept in BusinessOS. Ask again
   without them." Write one audit row `list.refused` **without the words** (they may hold a real number). No task, no model call, no credit.
4. `backend/app/workforce/tool_maker.py` `run_design_list`: the same check on `context.input["words"]` first (for older tasks), as `NeedsHelp` with the same sentence.
5. Frontend, the ask form on the Lists page: the refusal shows as a card "Not made" with the sentence; the typed words stay.
6. Tests: "customers with credit card numbers and CVV" and "staff bank account numbers and passwords" → 422, no task row, no model call (stand-in adapter count 0),
   one audit row without the words; "vendors with phone, PIN code and next visit" → 201; "ग्राहकों के कार्ड नंबर" → 422. Update `backend/tests/test_rules.py` only if
   it lists audit actions.

### S29-04 Nothing lies over a button, on any screen (P0, 5 h) — done 2026-12-17 (scan: only the open Aditi window covered pages)

1. **The scan first.** In the browser check, for each page of the owner and of a staff login, at 1366×700, 1280×800 with `deviceScaleFactor: 2`, 640×400 and
   390×844, also with the Aditi window open: every visible `button`, `a[href]`, `input`, `textarea` inside `main`, an open drawer or the Aditi window is scrolled
   into view (`scrollIntoView({ block: 'center' })`); `document.elementFromPoint` at its centre must be the element or inside it. Every miss is listed with page,
   size and the element on top. Run it before the fixes and keep the list for the report.
2. `frontend/src/layouts/AppLayout.vue`: when `route.path` changes (not only the query, so `?task=` keeps it) and the screen is below 80rem, set `talk.open = false`.
3. `AppLayout.vue`: from 48rem up, `main` gets room below (about 5rem) so the last button of a page can scroll above the round "Ask" button.
4. Phone held sideways (`max-height: 30rem` and below 48rem wide): the bottom bar shows icons only and is lower; `--bottom-bar` follows.
5. Whatever else the scan finds (the chat box, a card's buttons, the first screen): give it room or move it above the bar. Sticky parts stand at
   `bottom: var(--bottom-bar)` on phones.
6. Tests: Vitest for `AppLayout`: a path change below 80rem closes the window; a query change keeps it; at 80rem and more it stays. The scan ends with zero misses.

### S29-05 The X of the task window always closes it (P0, 3 h) — done 2026-12-17 (X works at 4 sizes; two buttons were both named Close)

1. Reproduce first: open `/?task=<id>`, `/chat?task=<id>`, `/office/employee/<id>?task=<id>`, and a task from a link inside the Aditi window, at the four sizes.
   Click the X with the mouse at the centre of its box (`page.mouse.click`), and log `elementFromPoint` there. Expected: the drawer is gone and `task` is out of
   the URL within one second.
2. Fix the cause found. Also, whatever it is: the drawer title wraps (`min-width: 0`, `overflow-wrap: anywhere`), so a long title never pushes the X out; the X is
   at least 44×44 px; a "Close" button at the bottom of the drawer calls the same close.
3. Tests: Vitest for `TaskDrawer` (X and "Close" both emit `close`); the browser check covers the three addresses and the link from the Aditi window.

### S29-06 People stand under the head of their department (P1, 3 h) — done 2026-12-17

1. `backend/builder_data/company.json`: `"leads": true` for `sales_manager`, `inventory_manager`, `procurement_manager`, `finance_manager`, `product_manager`,
   `marketing_lead`. `backend/app/services/building_blocks.py` `MemberBlock`: `leads: bool = False`.
2. `backend/app/services/posts.py`: new `_boss_for(company_id, block) -> Member`: the holder of the leading post of the same department, if there is one and it
   is not retired; otherwise the head. Use it at `:284` and `:351`.
3. When a leading post gets a holder (AI or person): members of that department whose boss is the head move under it, with one audit row each
   (`member.boss_changed`). The head is never moved. Existing companies change only when a post is added from now on.
4. Check `backend/app/services/team_plan.py`: the team card must add through `add_ai_post` and `mark_person`, so it follows the same rule. AI posts before people.
5. Tests: product manager then frontend developer → the developer reports to the product manager; developer first, then product manager → the developer moves,
   with an audit row; support person with no lead in Customer Support → the CEO; a retired lead is skipped. The chart (`frontend/src/lib/orgTree.js`) needs no change.

### S29-07 Staff see only what they can use (P1, 2 h) — done 2026-12-17

1. `backend/app/api/org.py` (the graph the office uses): each member gets `may_open_desk`, from `desk.may_open` for this login (the owner: always true).
2. `frontend/src/components/office/OfficeList.vue:71`, `frontend/src/components/EmployeePanel.vue:140`: "Open the desk" only when `may_open_desk`.
3. `backend/app/api/members.py:92-95`: a member of this company whose desk this login may not open → 403, code `desk_not_yours`, "This desk is not yours to open."
   A member of another company stays 404.
4. `backend/app/services/chat.py:445-449`: the staff line becomes "Only the owner can ask {name} here. Tell the owner what you need."
5. Tests: a staff login gets `may_open_desk` true only for its own desk and those below; another desk → 403; the line in the room.

### S29-08 People's work from Home and the desk (P1, 4 h) — done 2026-12-17

1. Show `frontend/src/components/people/WorkCard.vue` (the buttons Start, Hand in, Accept, Send back, Take back; check they are all there) also on Home in
   "Team today" (`frontend/src/views/HomeView.vue`) for each person with open work, on the desk of a person (`frontend/src/views/DeskView.vue`, tab Work), and in
   `frontend/src/components/EmployeePanel.vue` for a person.
2. No new server rule: who may press what stays in `backend/app/services/people_work.py`. Reuse the existing API calls.
3. Tests: Vitest for Home and the desk with a handed-in task (the owner sees Accept and Send back) and for a staff login (only Start and Hand in on its own work).

### S29-09 Login, drafts, addresses, the review list (P1, 2 h) — done 2026-12-17 (login and Throw away not reproduced; redirect and list fixed)

1. Login: in the browser check count requests to `/api/v1/auth/login` for one press with a wrong password. Expected one. Find the second (a retry in the API
   client after a CSRF answer, or two handlers) and fix it; Vitest asserts one call. The 400 the review saw for `agent-check@example.com` was a wrong password: that
   password lives only in the memory of a build run (D139). Check the sentence says "Wrong e-mail or password".
2. "Throw away" (`frontend/src/components/builder/ThrowAway.vue:61`): reproduce on a draft; after the press and a reload the draft is gone from "Not finished yet"
   (`OpenDrafts.vue`). Fix the cause; test.
3. `frontend/src/router.js`: `/control/lists` redirects to `/lists`.
4. `plan/reports/stop-2-review.md`: "What runs by itself" is under Control, Rules (steps 2 and 3); lists are under Office, Lists (step 10).
5. Not a bug, one line in the report: the control room asks for a second code (it is the admin of the whole app); Control is the owner's own company.

### S29-10 The budget, shown in the running app (P1, 3 h) — NOT done; cut first, as planned; the budget stays proven by tests (backlog)

1. A second stack only for this: Flask on `127.0.0.1:5001` against `businessos_test`, serving `frontend/dist`, with the stand-in model, **and Redis database 5**
   (`redis://localhost:6379/5`) for its worker and beat, so the dev worker never takes its work. Nothing in `.env` changes; use environment variables of that shell.
2. A sample company there with credits on and a budget of a few credits. Start paid work until 80 % (the warning shows), then 100 % (paid work waits; looking,
   approving, writing down and the morning brief go on), raise the budget (the waiting work starts once). A "no" gives the credits back.
3. Screenshots and the numbers into the report. Stop the second stack afterwards. Mohit's daily app keeps credits off (D105).

### S29-11 Hindi: the money words, and no English left (P2, 5 h) — done 2026-12-17 (money words, dates, times, job titles, about 100 labels; the rest is data)

1. `frontend/src/i18n/pages.hi.json:381`: "Who owes you" → "किससे पैसे लेने हैं". Check every money label for the same problem ("Who you owe" → "किसे पैसे देने हैं",
   "Customer owes you", "Money in", "Late", "Advance earned") and put these lines first in `plan/reports/hindi-to-read.md` under "Money words: read these first".
2. A Hindi scan in the browser check: every owner and staff page in Hindi; collect visible text with two or more Latin letters, except names from the API data
   (people, companies, contacts, lists), e-mails, "GST", "UPI", "BusinessOS", model names. Add the missing lines to the dictionary until the scan finds none.
3. Times and dates in Hindi through `Intl.DateTimeFormat('hi-IN', ...)` where the page formats them (`frontend/src/lib/`), so "at 11:36 pm" is Hindi.
4. Post titles from the catalog and the level names (light, standard, strong) are fixed texts: add them to the dictionary.
5. What the AI wrote stays in the language it was written in (question 11 of the triage, for the next group).

### S29-12 The days late agree everywhere (P2, 1.5 h) — done 2026-12-17 (counted in the page, today)

1. The API that returns reminder cards adds `days_late_now`, counted by code today from `since` and the agreed days, with the rule of `receivables.py:85`.
2. `frontend/src/components/ReminderTexts.vue:56-57` shows `days_late_now`. The text written that day stays as written and gets "Written on <date>" when it is
   older than today.
3. Test: a card prepared yesterday shows the same number of days as "Who is late" today.

### S29-13 Small words (P2, 3 h) — done 2026-12-17

1. Counts: a helper in `frontend/src/lib/` for "1 AI call" / "2 AI calls" (also credits, days, lines); use it wherever a number stands before a noun
   (`grep -rn "AI calls"`, `UseView.vue:48`, `ControlRoomView.vue:425`).
2. "Try a Analyst" → "Try an Analyst" (find it with `grep -rn "Try a"`).
3. `backend/app/workforce/tool_maker.py` `practice_rows`: text examples follow the label: "email" → "asha@example.com", "name" → "Asha Traders", "city" → "Pune",
   otherwise "<label> 1", "<label> 2", "<label> 3".
4. `frontend/src/views/TeamView.vue`: a post whose holder is on probation shows "On probation", the same tag as in the office.
5. "Try it first": the last result stays for the session in the page's store and shows again on return, with "Tried at 10:42". Nothing more is saved.
6. `backend/talk_data/sentences.json:19`: "I only know this company." → "I can only answer about {company}." (fill the name where the sentence is used).
7. The desk tab "With the team", when empty: "Nothing passed on yet. When work is split, the parts and their answers show here."

### S29-14 Checks, measuring, report (2 h) — done 2026-12-17

1. All checks: backend `ruff check`, `ruff format --check`, `pytest -n 4` (in the background, never two runs at once); frontend from `/C/vscoding/...`
   `npm run lint`, `npm test`, `npm run build`; migrations from an empty database and one step down and up.
2. A fresh `demo-fresh` for `agent-check@example.com` (D139), then the checkpoint at the four sizes; no new row in `errors` during the run.
3. If Mohit said "measure" (question 8): `flask check-team` with Claude Haiku 5.5; the result and its cost in the report.
4. `plan/reports/sprint-29-report.md`, the board, the roadmap, the backlog, `plan/README.md`, `plan/reports/stop-2-review.md` (what changed, what to try again).
   If Mohit said yes to question 13: the three money questions go into `plan/demo-script.md`.
5. Push and merge as in D149. Then stop and give Mohit the short report.

## Order of building

S29-01, S29-03, S29-02, S29-06, S29-07, S29-12, S29-04, S29-05, S29-08, S29-09, S29-11, S29-13, S29-10, S29-14. Backend first: the scan of S29-04 then sees the
new pages.

## Cut first

S29-10 (the budget in the running app; it is proven in tests), then S29-08 (people's work on Home), then S29-13 point 5. **Never cut:** S29-01 to S29-05, the money
words of S29-11, S29-12.

## The riskiest part (for the helper, Opus 5.5)

S29-01: the owner's line is saved exactly once; at most one question goes to Aditi; nothing is half saved when `talk.say` refuses; the same mistake is fixed
wherever it is. S29-03: a refused request never reaches a model or a task, and its words are never stored.

## Not in it

New features of any kind. The architecture wishes of the review (part C of the [triage](../proposals/outside-review-2.md)) are for the next group, after the owners'
demo. Credits stay off in Mohit's daily app (D105). No change to `.env`, no account, nothing ordered.
