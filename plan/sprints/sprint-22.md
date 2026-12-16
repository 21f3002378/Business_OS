# Sprint 22: Nothing looks wrong

**Status:** planned on 2026-12-16 (group 4, [plan](../group-4-plan.md)), checked against the code of the branch `self-feedback-1`. Agreed by Mohit on 2026-12-16 (D133 to D147).
**Need:** must. **Size:** about 40 hours. **Ready by, at the latest:** Saturday, 19 December.
**Branch:** `sprint-22`, from `plan-group-4`. Local commits only (D146).
**Goal:** the seven bugs of the outside review and the odd things of the agent's own test are gone. Every bug gets a test that fails before the fix.
**Checkpoint:** the browser check (Edge, laptop 1366×700 and phone 390×844) plays the seven steps of the review and each ends as expected; the software firm sample
looks like a software firm; all checks green.

## What you will see at the end

1. "I would rather tick boxes" goes straight to the boxes, also with an empty text.
2. After a save or an undo, Cash on hand on Home changes at once.
3. The X of the task drawer closes it, on the laptop and on the phone.
4. In each department room: buttons to give work to each AI employee (it goes through the CEO), a line that says who answers in the room, a fixed answer for
   "@Rohan ..." that points to "@Aditi", and "Look at it" opens the task.
5. A card that was saved in Ask Aditi still shows "Saved" when the window opens again; "Not right" stays away.
6. The work of a person says "handed in" with the note, and "Done" after Accept; a new person stands under a boss in the chart.
7. The Hindi switch says that some pages are still in English (all pages come in sprint 24).
8. The software firm sample has its software team and software prices, the same clients in bills and jobs, no candles in its office (if question 4 is yes),
   lines in its chat; Home never says "Nothing needs you" beside "0 days of stock left"; three example buttons on the first screen; a limit for making logins;
   `/admin` opens the control room.

## Questions (answered in the [plan of group 4](../group-4-plan.md))

| # in the plan | Question | Recommendation |
| --- | --- | --- |
| 3 | Do department heads answer in rooms? | No (D131 stays): buttons through the CEO, a fixed line for a mention |
| 4 | May the office goods follow the kind of business? | Yes, from a setting; the drawing stays |
| 5 | A local login for the browser check | Yes, `agent-check@example.com`, password only in memory |

## What was checked in the code (2026-12-16)

| Finding | Where | What it means |
| --- | --- | --- |
| The tick-boxes button checks 20 letters like the main button | `frontend/src/components/builder/DescribeForm.vue:35-41` (`send(byHand)`), button at `:116-124` | S22-02 |
| The server needs 20 letters also when `by_hand` is true; the schema needs at least 1 | `backend/app/services/drafts.py:86` (`_long_enough`, `:151-159`), `backend/app/api/schemas.py:128-139` (`DescribeIn.text` `min_length=1`, `StartDraftIn`) | S22-02 |
| When ticking, the danger questions are always asked | `backend/app/services/builder.py:152-159` (`all_questions` has `_ask_limit` for every limit) | An empty text is safe (D63) |
| The key numbers load only when the company changes | `frontend/src/components/KeyNumbersPanel.vue:16`; the server says "written" after save and undo (`backend/app/services/writing.py:139, 191`); only `WrittenList.vue:27-32` listens | S22-03 |
| The task drawer is PrimeVue's `Drawer`; X and Escape both call its `hide()`, which our setter turns into `close` and a new URL | `frontend/src/components/TaskDrawer.vue:86-99`, `frontend/src/layouts/AppLayout.vue:98-104`, `frontend/src/composables/useUrlSelection.js:24-28` | S22-04: must be played in the browser first |
| "Look at it" is fixed to Home | `frontend/src/views/ChatView.vue:184-189` (`:to="{ name: 'home' }"`); chat messages carry `task_id` (`backend/app/api/chat.py:124`) | S22-05 |
| Only the CEO and product managers answer a mention; anybody else gets silence | `backend/app/services/chat.py:49-50` (`ANSWERING_ROLES`), `:331-344` (`_mentioned`), `:347-364` (`write`) | S22-05 |
| An AI employee who is not a top post gets no buttons in a room | `backend/app/services/chat.py:440-469` (`people_in`: `asking.requests_to(member)` is empty unless `owner_contact`, `backend/app/services/asking.py:82-101`) | S22-05 |
| Work for a doer is created with `tasks.ask_for_work(company_id, doer_id, type)` after the contact's request list is checked | `backend/app/services/asking.py:38-79` | S22-05 reuses it |
| A talk card gets its `group_id` once, on the server, and keeps it; a second save with it finds the first rows | `backend/app/workforce/talk_writing.py:132`, `backend/app/services/writing.py:73-143` | S22-06: only the look is wrong |
| The people card is also kept once by its `group_id` (in the audit log) | `backend/app/services/people.py:201-225` (`add_many`) | S22-06 |
| The talk output has no state of a card; "Not right" is only kept in the page | `backend/app/api/talk.py:43-60` (`_message`), `:71-104` (`read_talk`); `frontend/src/components/talk/TalkMessage.vue:29-30, 76-87`; `UnderstoodCard.vue:25` | S22-06 |
| The sentence of a task knows no state of people's work | `frontend/src/lib/tasks.js:50-84` (default "This was not done."); the tags know them (`:7-23`) | S22-07 |
| The notes of people's work are in `task.input["notes"]`; the task output has no note | `backend/app/services/people_work.py:139-150, 185`; `backend/app/api/tasks.py:71-86` (`_fields`) | S22-07 |
| A person added without a boss gets no boss | `backend/app/services/people.py:110-162` (`add_person`, `reports_to_id=None`); the chart makes every member without a boss a top (`frontend/src/lib/orgTree.js:32-58`) | S22-07 |
| The words file is used on 8 of 125 screens | `frontend/src/lib/i18n.js`, `frontend/src/i18n/en.json` (58 texts) | S22-08 here, sprint 24 for the rest |
| Candles are drawn on the counter of Sales and the bench of Production in every business | `frontend/src/lib/drawOffice.js:101-131` (`bench`, `counter` call `candle()`), `:206` | S22-09 (question 4) |
| The software firm template has a general manager, a sales manager and a finance lead only; the software team comes only with the builder's software line | `backend/templates_data/software_firm.json`; `backend/builder_data/company.json` (members `product_manager`, `scrum_master`, `frontend_developer`, `backend_developer`, `tester`, `code_reviewer`) | S22-09 |
| `demo-fresh` makes the service and software samples from templates with the made-up records of any business | `backend/app/cli/demo.py:24-29, 51-70`; `backend/scenarios_data/made_up/any_business.json` (`people` for bills, `projects` with "Small project", "Large project") | S22-09, S22-10 |
| Chat lines come only from events in the dispatcher; the history of a sample is marked as dispatched (D23), so its chat stays empty | `backend/app/services/triggers.py:146-153` (`_write_chat_line`), `backend/app/services/chat.py:548` (`from_event`) | S22-12 |
| Registration has no limit; the login guard counts wrong passwords in Redis | `backend/app/api/account.py:60-65`; `backend/app/core/login_guard.py` | S22-14 |
| `/admin` is not a route | `frontend/src/router.js:30-34` (`control-room`), redirects at `:144-150` | S22-15 |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S22-01 ✓ | Plan | Mohit's answers into `decisions.md` (D133 to D147, see the [plan](../group-4-plan.md)); this board's questions closed | Each answer written | 1 |
| S22-02 ✓ | Full stack | **Tick boxes without a text** (bug 1) | Tests below fail before and pass after; in the browser the button leads to the questions | 2 |
| S22-03 ✓ | Frontend | **Key numbers right after a save and an undo** (bug 2) | Cash on hand changes within 2 seconds, without a reload, also when the live line is down | 2 |
| S22-04 ✓ | Frontend | **The X of the task drawer closes it** (bug 3): played in Edge first, then the cause fixed | The drawer and its dark layer are gone after X, at both widths; a test | 3 (at most) |
| S22-05 ✓ | Full stack | **Department rooms** (bug 4): buttons for every AI employee through its contact, who answers here, a fixed line for a mention, "Look at it" opens the task | Tests below; no model call for the fixed line | 6 |
| S22-06 ✓ | Full stack | **A saved card stays saved** (bug 5): the talk tells each card's state; "Not right" is kept | Tests below; a second Save never makes a second row (stays tested) | 5 |
| S22-07 ✓ | Full stack | **The work of people** (bug 6): the right sentence with the note; a new person under a boss | Tests below; no row of an existing company is changed | 5 |
| S22-08 ✓ | Frontend | **Hindi: say what is not translated yet** (bug 7, first step) | The switch and one line say it in Hindi | 0.5 |
| S22-09 ✓ | Full stack | **The software sample looks like a software firm:** its team, the goods in the office follow the kind of business (question 4) | `demo-fresh` test: the posts are there, no candle words in its texts; office test: no candle shape for "boxes" | 5 |
| S22-10 ✓ | Data | **The same clients in bills and jobs, and price names that fit the line** | `test_made_up_records.py`: every customer with a bill is a client of a job or an enquiry | 3 |
| S22-11 ✓ | Full stack | **"0 days of stock" never beside "Nothing needs you"** | Home shows the line and the button; the button starts the restock once | 3 |
| S22-12 ✓ | Backend | **Chat lines in the samples** from the saved work of the last 7 days | Lines with their real times; a second run adds none; every line belongs to a saved event | 3 |
| S22-13 ✓ | Frontend | **Three examples on the first screen** | A click fills the text; the owner can change it before sending | 1.5 |
| S22-14 ✓ | Backend | **A limit for making logins** | The 6th new login from one address within an hour gets 429; 50 a day for the whole app | 2 |
| S22-15 ✓ | Frontend | **`/admin` opens the control room** | Router test; a non-admin still sees "not found" | 0.5 |
| S22-16 | Review | Report, board, demo script, backlog; the browser check of the seven steps at both widths; all checks | All green; screenshots in the scratchpad, not in the repository | 3 |

## How to build each task

**For every bug: write the test first, run it and see it fail, then fix.** Name the tests after the bug ("tick boxes without a text", ...).

### S22-02 Tick boxes without a text

1. Tests first. Backend `backend/tests/test_builder_api.py`: `POST /api/v1/company-drafts` with `{"text": "", "is_sample": true, "by_hand": true}` gives 201, `by_hand`
   true, state `questions`, and the questions hold the danger questions; the same again gives 200 and the same company; `{"text": "short", "by_hand": false}` still gives
   422 `too_short`. Frontend `frontend/tests/components/DescribeForm.test.js` (new): an empty text, click "I would rather tick boxes": `send` is emitted with
   `{ text: '', isSample: true, byHand: true }` and no error message is shown.
2. `backend/app/api/schemas.py`: in `StartDraftIn` the text may be empty (`text: str = Field(default="", max_length=3000)`). `DescribeIn` (another description) keeps
   `min_length=1`.
3. `backend/app/services/drafts.py` `start_draft`: `description = description.strip() if by_hand else _long_enough(description)`.
4. `DescribeForm.vue` `send(byHand)`: the length check only when `byHand` is false; clear `tooShort` when it is true.
5. Look at the pages that show the description (`OpenDrafts.vue`, `PlanView.vue`): an empty one shows "You tick the boxes" instead of an empty line.

### S22-03 Key numbers right after a save and an undo

1. Tests first (`frontend/tests/components/KeyNumbersPanel.test.js`, `UnderstoodCard.test.js`): a live change `{ what: ['written'] }` loads the key numbers again; a
   resolved Save and a resolved undo of the card load them again.
2. `KeyNumbersPanel.vue`: watch `useStreamStore().change` and call `overview.load(props.companyId)` when `what` is empty or holds a kind that changes a key number. Find
   the kinds with `grep -rn "announce(" backend/app` and take those that touch money, stock or tasks (at least `written`, `approval`, `task`); never `chat` or `talk`.
3. Without the live line (it can be down): `UnderstoodCard.vue` `save()` and `undo()`, `WrittenList.vue` `undo()` and `WritePanel.vue` (`@saved` of `WriteForms`) also call
   `useOverviewStore().load(companyId)`.

### S22-04 The X of the task drawer closes it

1. **Play it first** with the browser check (Edge, both widths): `/office?view=list`, Rohan, Work, "Payment reminders", then the X. Write down what the click hits
   (`document.elementFromPoint` at the middle of the X), whether the address loses `?task=`, and whether an element with the class `p-drawer-mask` stays.
2. A test of what was found (`frontend/tests/components/TaskDrawer.test.js`, with the real PrimeVue `Drawer` attached to `document.body` and a memory router): after a
   click on the close button the event `close` comes, the address loses `task`, and no mask stays.
3. Fix the cause. What the code makes likely, in this order: the navigation of `closeTask` is cancelled by another one at the same moment (then close on the Drawer's
   `@hide` and use `router.replace`, awaited); something lies over the X (z-index of `TopBar.vue` 20, `.talk-button` 22, against the mask); the focus trap.
4. At most 3 hours. If it cannot be made to fail: the steps that were tried go into the report, the test stays, the task is closed as "not reproduced".

### S22-05 Department rooms

1. Tests first. Backend `backend/tests/test_chat.py`: (a) for the owner in the Finance room, `people_in` gives Rohan with his kinds of work as buttons (today an empty
   list); (b) `give_work` for Rohan with one of them makes a task for Rohan, a line "Rohan: Money report" in the room, and pressed twice one task; a staff login gets 403
   as today; (c) the owner writes "@Rohan how much is owed?": one line comes, written by code ("Rohan answers through Aditi. Write @Aditi and your question, or give Rohan
   work with the buttons below."), and **no talk task is made and no model is asked**; (d) the room output says who answers (the CEO, a product manager if there is one).
   Frontend `frontend/tests/views/ChatView.test.js`: "Look at it" on a line of kind `card` puts `?task=<task_id>` into the address; the room shows "Who answers here".
2. `backend/app/services/asking.py`: new `ask_member(company_id, member_id, type, *, actor) -> tuple[Task, bool]`. The member must be an AI employee at work. Its contact is
   `contacts(company_id)[member.id]`; the request must be in `requests_to(contact)` with `done_by.id == member.id` and `work.key == type` (else 409 `cannot_run` with the
   member's name). A kind that leads a process goes through `ask(company_id, contact.id, type, actor=actor)`, as today; every other kind through
   `tasks.ask_for_work(company_id, member.id, type, actor=actor)`. So the owner still asks through the contact (D43); nothing new may be asked.
3. `backend/app/services/chat.py`: in `people_in`, an AI employee who is not a contact gets the requests of its contact that it does itself (owner only).
   In `give_work`, an AI employee who is not a contact goes through `asking.ask_member`. In `write`, when no answering contact is mentioned but an AI employee of
   the company is (same name rule as `_mentioned`), post the fixed line above in the thread **as a line of the app without a speaker** (if `post_line` needs a speaker,
   give it an optional "nobody"); never with the employee's name as speaker. Every room output gets `answering: [{name, title}]` (the head, and members with a role
   in `ANSWERING_ROLES`).
4. `frontend/src/views/ChatView.vue`: "Look at it" becomes a button that calls `useOpenTask().openTask(line.message.task_id)`; without a `task_id` it stays the link to
   Home. Under "The owner can read this room." one line: "Who answers here: @Aditi (CEO). The others get work with the buttons." (from `answering`).

### S22-06 A saved card stays saved

1. Tests first. Backend `backend/tests/test_talk_writing.py`: the talk gives a card; it is saved with its `group_id`; `GET .../talk` then gives that message with
   `card.saved` (each item as the save answer gives it: id, card, undone, undone_because); after an undo the item says `undone`; a second save with the same `group_id`
   gives 200 and still one row. `backend/tests/test_talk_people.py`: after `add_many` with the card's `group_id`, `GET .../talk` gives `people_card.added` (member id and
   name). New route: `POST .../talk/messages/<message_id>/drop-card` makes `card_dropped` true in `GET .../talk`; a message of another login gives 404; a staff login
   cannot reach the talk (as today). Frontend: `UnderstoodCard.test.js` with `card.saved` shows the saved sentences with "Undo" and no "Save"; `PeopleCard.test.js` with
   `added` shows who was added and no button; `TalkWindow.test.js` or a new `TalkMessage.test.js`: with `card_dropped` no card is shown, and "Not right" calls the new route.
2. `backend/app/api/talk.py` `read_talk`: collect the `group_id`s of the cards of the page; one scoped query for `WrittenDown` rows with those ids, one for the audit
   rows `people.added_many` with those ids; `_message()` gets them and returns `card` with `saved`, `people_card` with `added`, and `card_dropped`. Make the items with
   the same function the writing route uses for its answer (`backend/app/api/writing.py`, near line 140).
3. `backend/app/services/talk.py`: `drop_card(company_id, user_id, message_id)` sets `details["card_dropped"] = True` on the owner's own message, in one transaction
   (written like `add_note`; the talk is private, D102). The route in `api/talk.py` with `@company_access(role="owner")`; the every-route test lists it.
4. Frontend: `UnderstoodCard.vue` starts in the state `saved` with `saved = card.saved` when `card.saved` has items (also in its `watch` of `props.card`);
   `TalkMessage.vue` starts `dropped` from `message.card_dropped` and calls the new route (`api/talk.js` `dropCard`) on "Not right"; `PeopleCard.vue` starts as added.

### S22-07 The work of people

1. Tests first. Frontend `frontend/tests/lib/tasks.test.js`: `taskSentence` for `given`, `started`, `handed_in`, `sent_back` and a `done` task of people's work with a
   note gives a sentence with the name and the note, never "This was not done.". Backend `backend/tests/test_people_work.py`: the task list of the owner gives
   `last_note` `{step: "hand_in", text: "Roasted and packed 10 kg batch"}` for a handed-in task; a staff login that is not the person and not above gets `null` (as
   `status_reason` is hidden). `backend/tests/test_people.py`: a person added in a department without a boss gets the department's top member as boss; without a
   department, the CEO; the same for `add_many` and `mark_person` if they do not call `add_person`. `frontend/tests/lib/orgTree.test.js`: a member without a boss who is
   not the head is drawn under the top member of its department, else under the head; there is only one top.
2. `frontend/src/lib/tasks.js` `taskSentence`: `given`: "{who} has this and has not started."; `started`: "{who} is working on it."; `handed_in`: "{who} handed it in: “{note}”.
   It waits for an Accept." (without the note part when there is none); `sent_back`: "Sent back to {who}: “{note}”."; `done` with a `last_note` of step `hand_in`:
   "{who} finished this: “{note}”.". The default stays for states nobody knows.
3. `backend/app/services/people_work.py`: `last_note(task) -> dict | None`, the newest note of a task of people's work (`TYPE`), else None. `backend/app/api/tasks.py`
   `_fields`: `"last_note": None if hidden else people_work.last_note(task)`; the schema `TaskOut` gets the field.
4. `backend/app/services/people.py`: `default_boss(company_id, department_id) -> uuid.UUID | None`: in that department the member (not retired) whose boss is not in the
   department, the lowest `sort_order` first; else the head of the company. `add_person` uses it when `reports_to_id` is None. The head never gets a boss.
5. **No data of an existing company is changed** (rule: the companies "Mohit kumar" and "xtream software"). `frontend/src/lib/orgTree.js` only draws an old person without a
   boss under the right member; the People page still lets the owner set the boss.

### S22-08 Hindi: say what is not translated yet

`AccountMenu.vue`: the Hindi choice reads "हिन्दी (कुछ पन्ने अभी अंग्रेज़ी में)", and in Hindi one line under the switch: "कुछ पन्ने अभी अंग्रेज़ी में हैं।". Both through
`t()` with keys in `en.json` and `hi.json`; `frontend/tests/lib/i18n.test.js` stays green.

### S22-09 The software sample looks like a software firm

1. **The team:** `backend/templates_data/software_firm.json` gets a new version that matches the builder's software line: the product manager and the scrum master (AI),
   and the four posts for people (frontend and backend developer, tester, code reviewer) in the same department the builder uses today. Templates never change existing
   companies (D9). `backend/app/cli/demo.py` fills the four people posts of the sample with names from the made-up list (`posts.mark_person`). Sprint 25 moves the
   software team into Technology for new companies (D140).
2. **The goods in the office (only if question 4 is yes):** a company setting `looks.office_goods` with `boxes` (default), `candles` or `screens`. The candle scenario
   (`backend/scenarios_data/specs/candle_studio.json`) sets `candles`; the software template and the builder's software line set `screens`. `backend/app/api/org.py`
   gives it with the graph. `frontend/src/lib/drawOffice.js`: `bench()` and `counter()` take the kind and draw candles, small boxes, or screens (two new small shapes in the
   style of `carton()`); nothing else of the office changes (D128).
3. Tests: `backend/tests/test_demo_fresh.py` (the software sample has the two AI posts and four people; no text of it holds "candle", "wax", "wick" or "fragrance"); a
   frontend test of `drawOffice.js` that no candle colour is drawn for `boxes` and `screens`.

### S22-10 The same clients in bills and jobs, and price names that fit

`backend/app/scenarios/made_up.py` and `backend/scenarios_data/made_up/any_business.json`: in a company with the lines `projects` or `software`, the customers of the bills
are the clients of the jobs and enquiries (one list); the names of people stay for the lines that sell to people. Price lists by line, for example projects: "Logo and
visiting card", "Website, five pages", "Social media, one month"; software: "Website, five pages", "Mobile app, first version", "Support, each month". JSON only, no
industry words in Python. Test in `backend/tests/test_made_up_records.py`.

### S22-11 "0 days of stock" never beside "Nothing needs you"

Find where Home decides "Nothing needs you" (`HomeView.vue`, the stores `needsYou` and `approvals`) and where the days of stock come from (`backend/app/services/overview.py`,
`backend/app/packs/inventory/insights.py`). When a material lasts 0 days and no restock is open or waiting, Home shows in "Needs you": "{material} runs out today." with
the button "Ask for a restock now" (owner only), which asks the contact for the restock kind of work through `askForWork` (the same as the employee panel). The
"Nothing needs you" line only shows when this line does not. Tests: the overview or insights test for the case; a Home view test.

### S22-12 Chat lines in the samples

`backend/app/services/chat.py`: `lines_from_saved_events(company_id, days=7) -> int` runs `from_event` for each saved event of the company of the last 7 days, oldest first,
each inside `db.session.begin_nested()` like `_write_chat_line`; the dedupe keys keep each line once. A line gets the time of its event (give `post_line` an optional time).
`backend/app/cli/demo.py` calls it for each new sample. Tests: after `demo-fresh` the company room has lines; a second call adds none; every line has the task or approval
of a saved event (nothing invented).

### S22-13 Three examples on the first screen

Under the text box of `DescribeForm.vue`, three small buttons ("A pickle maker", "A software firm", "A tailoring shop") that put an example text into the box (the owner
can change it). The texts are in `en.json` and `hi.json` (Hindi examples too). Test: a click fills the text and sends nothing.

### S22-14 A limit for making logins

New `backend/app/core/register_guard.py`, written like `login_guard.py`: before `POST /api/v1/register`, at most 5 new logins in an hour from one address and 50 in a day for
the whole app; above: 429 `{"error": {"code": "too_many_logins", "message": "Too many new logins from here. Please try again in an hour."}}`. When Redis is away, the same
as the login guard. Tests in `backend/tests/test_registration.py` (the 6th from one address is refused, another address is not; the counter ends after the window).

### S22-15 `/admin` opens the control room

`frontend/src/router.js`: `{ path: '/admin', redirect: { name: 'control-room' } }`; the guard of the control room is unchanged. Test in `frontend/tests/router.test.js`.

### S22-16 Review and the browser check

1. **The browser check:** `frontend/scripts/browser-check.mjs` (new, not part of `npm test`), written like `plan/drafts/office/measure.mjs`: `playwright-core` comes from a
   folder given as the first argument (installed once in the scratchpad with `npm i playwright-core`, free), Edge from `C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe`.
   The login and its password come from the environment (`CHECK_EMAIL`, `CHECK_PASSWORD`), never from a file. Mode `smoke` only reads; mode `bugs` plays the seven steps of the
   review in a sample company of the check login. Screenshots go to the scratchpad.
2. The check login: `flask --app wsgi demo-fresh agent-check@example.com` with `BUSINESSOS_USER_PASSWORD` set in that shell only (D139).
3. Report `plan/reports/sprint-22-report.md`, this board, `plan/demo-script.md`, `plan/backlog.md`. All checks: backend `ruff check . && ruff format --check . && pytest -n 4`
   (in the background, about 7 minutes, never two at once); frontend `npm run lint && npm test && npm run build` from `/C/vscoding/...`.

## Order of building

S22-01, S22-02, S22-03, S22-05, S22-06, S22-07, S22-04 (needs the browser check, so S22-16 step 1 is built just before it), S22-08, S22-15, S22-14, S22-13, S22-10, S22-09,
S22-12, S22-11, S22-16. Each part ends with its tests and a local commit.

## Cut first

Only with Mohit's yes. If he agrees: S22-13, then S22-11, then the office goods of S22-09. **Never cut:** the seven bugs and the limit for making logins.

## Not in it

Hindi on all pages (24). New posts and the department Technology (25). A model answer from department heads (question 3). Changing the boss of people who exist already.
