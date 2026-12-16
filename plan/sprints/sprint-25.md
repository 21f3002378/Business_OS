# Sprint 25: Your team from a catalog, and the CEO plans a team

**Status:** planned on 2026-12-16 (group 4, [plan](../group-4-plan.md)). Built **after stop 1** and the demo with the owners; check it again against `main` then, and
take in what the owners said.
**Need:** should. **Size:** about 40 hours. **Ready by, at the latest:** Wednesday, 13 January.
**Branch:** `sprint-25`, from `main` after stop 1 (or from `sprint-24` if Mohit has not merged yet). Local commits only (D146).
**Goal:** the owner sees every post the business can have as a card and adds what is needed; a goal in one sentence to the CEO becomes a team card; software firms get
their department Technology.
**Checkpoint:** in a new real company (AI allowed), "I want to start selling online and answer customers on WhatsApp" to Aditi gives a team card with posts from the
catalog, each with its department, boss and price a month; nothing exists before the press; after ticking and pressing "Add these", the posts stand in the chart under the
right boss; pressed twice, nothing is added twice. A new software firm has the department Technology with its team.

## What you will see at the end

1. **Control → Team as a catalog:** a box "What do you want to build?" at the top; then cards by department. Each card: the post, AI or person, what it does, what it may
   use, when it works ("every Monday at 8:00", "when you ask", "in the restock"), about how many credits a month, and the buttons of today (add as AI, a person does this,
   take away). A search and the filters All, AI, People, Not added yet.
2. **Try it first:** an AI post can do a practice run on your records before it is added; it saves nothing (as hiring does, D48). An AI post added from the catalog starts on
   probation: it works at once and asks before every change until you end the probation.
3. **More posts:** for people in Marketing, Customer support, Delivery, People (HR) and Compliance; **the Analyst** (AI): a weekly report of the numbers that matter, written
   from the records.
4. **The CEO plans a team:** a goal in a sentence ("set up marketing and support", "I want to sell online") gives a **team card**. You tick, change AI or person where both are
   possible, choose the department of a person you named, and press "Add these".
5. **Technology:** the 13th department (D123, D131) for new software firms, with the product manager, the scrum master and the four people posts.
6. In the control room (if not cut): a post can be switched off for the whole app.

## Questions (answered in the [plan of group 4](../group-4-plan.md))

| # in the plan | Question | Recommendation |
| --- | --- | --- |
| 10 | Technology | Build it now, new companies only |
| 11 | The catalog | AI posts only where the work exists; new person posts; the Analyst; no blank AI employee |
| 12 | The CEO plans a team | A card; tick and press; without the AI's yes a button to the catalog |

## What was checked in the code (2026-12-16)

| Finding | Where | What it means |
| --- | --- | --- |
| The catalogue of posts comes from `builder_data/company.json` members; a post has key, title, name, department, what it does, the processes that stop without it, who holds it | `backend/app/services/posts.py:96-125` (`catalogue`, `_does`) | S25-03 adds what it may use, when it works and the price |
| A member block has jobs (role files), `lines`, `person_only` with `does`, `owner_contact` | `backend/app/services/building_blocks.py:89-121` | New person posts are JSON only |
| Departments: 12 fixed blocks plus leadership; a line brings departments; the software line brings `service` and `sales`; the software team stands in `service` | `backend/builder_data/company.json`; `backend/app/services/building_blocks.py:54-69` (`DepartmentBlock`) | **Technology (D131) was planned in sprint 18 but not built.** S25-02 builds it |
| Role files have `mission`, `responsibilities`, `out_of_scope`, `tools`, `task_types` | `backend/roles_data/*.json` | The card reads them |
| Kinds of work that can be hired, with a title and a button | `backend/hiring_data/work.json` (`offers`) | Rows of a team card can be hires too |
| "Add these people" is one model call that copies job titles out of a sentence; code makes the card; the press adds them once (`group_id` in the audit log) | `backend/app/workforce/talk_people.py`, `backend/app/services/people.py:201-250` (`add_many`) | The team card is built the same way |
| The talk chooses a wish from a list (`question`, `work`, `how_to`, `add_people`, ...); without the AI's yes, code understands ready questions, how-to and people | `backend/app/workforce/talk.py:52-62, 273-289` | A new wish `plan_team`; without AI, a button to the catalog |
| A service inside another joins its transaction | `backend/app/core/transaction.py` | "Add these" is one transaction for all rows |
| Hires start on probation after a practice run that saves nothing; posts added on the Team page start `active` without practice | `backend/app/services/hiring.py:327-387`; `backend/app/workforce/hiring.py:208-235` (`practise`); `backend/app/services/posts.py:199-243` (`add_ai_post`, `status="active"`) | S25-03 gives posts the same practice and probation |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S25-01 | Plan | Board checked against `main`; what the owners said at the demo taken in | Changes written | 1 |
| S25-02 | Full stack | **Technology, the 13th department** (D123, D131, D140) | Software tick gives Technology with the team; without it nothing changes; the builder's model never sees it (D58) | 5 |
| S25-03 | Full stack | **The catalog:** cards with what a post does, may use, when it works, the price a month; search and filters; try it first; probation | Tests of the service; Vitest of the cards; a practice run saves nothing | 9 |
| S25-04 | Data and backend | **More posts:** person posts in five departments; **the Analyst** (AI) with a weekly report of numbers | The Analyst's numbers equal the records (fact check); person posts can never be AI (422) | 7 |
| S25-05 | Full stack | **The CEO plans a team:** the wish `plan_team`, one model call that chooses from the catalog, the team card, "Add these" once | Tests below; no row before the press; pressed twice, added once | 10 |
| S25-06 | Frontend | **"What do you want to build?"** on the Team page: the sentence goes to Aditi | The talk opens with the sentence; nothing is done by it | 2 |
| S25-07 | Full stack | **The control room: a post off for the whole app** | Admin only; a post that is off is not in any catalog or card; posts that exist stay | 3 |
| S25-08 | Backend | **`flask check-team`:** 20 goals, the posts that must and must not come | With the stand-in in CI; the real run waits for Mohit's "measure" | 2 |
| S25-09 | Review | Report, board, demo script, backlog; the checkpoint in the browser; all checks | All green | 1 |

## How to build each task

### S25-02 Technology, the 13th department

1. `backend/app/services/building_blocks.py` `DepartmentBlock`: new `template_only: bool = False`. Departments with it are never in the builder model's list or answer
   (D58), never asked as a question (`builder.all_questions`, `builder.open_questions`), and come only with a line that brings them.
2. `backend/builder_data/company.json`: department `technology` ("Technology", `presence: "if_needed"`, `template_only: true`, sentences for `for_model`, `question`,
   `reason` as the schema wants); the line `software` brings `["technology", "sales"]`; the members `product_manager`, `scrum_master`, `frontend_developer`,
   `backend_developer`, `tester`, `code_reviewer` get `"department": "technology"`. `backend/templates_data/software_firm.json`: a new version with Technology and the team
   in it (it was matched to the builder in S22-09).
3. Existing companies do not change (D9). A software post added later to an old company brings Technology through `posts._ensure_department` (check that it does).
4. Words: `departments.technology` in `en.json` and `hi.json` (D136). The office draws a new room with the default furniture (D128: nothing else changes).
5. Tests: `backend/tests/test_builder_posts.py` (software tick: Technology and the six posts; without: as before); `backend/tests/test_check_builder.py` stays green with the
   stand-in; a test that the builder's prompt text holds no "Technology".

### S25-03 The catalog

1. `posts.catalogue` gives for each post also: `may_use` (the tools of its job in words: a new file `backend/talk_data/tool_words.json`, tool key to a short sentence;
   a tool without words is listed by a test), `works` (from the triggers its role installs: "every Monday at 8:00"; "when you ask" for kinds with a button; "in the restock"
   for a part of a process; reuse `hiring.in_words` for times), `credits_a_month` (code: the scheduled runs of a month times `credits.price_for(kind, "normal")`; asked work
   is not guessed: the card says "plus what you ask for"), `kind` (`ai`, `person`, or both), and `does` as today.
2. **Try it first:** `POST /api/v1/companies/<company_id>/posts/<key>/practice` starts a task of a new kind `org.post_practice` for the CEO that runs
   `workforce.hiring.practise` for the post's job and keeps what it found in the result; it saves nothing else (test). The card shows the result in the same words as a
   hire's practice. Costs the calls of that practice; a button only, never by itself.
3. `posts.add_ai_post` starts the member on **probation** (`status="probation"`, `probation_report` with the practice when there was one), as a hire does (D48). The
   owner ends it on the panel as for hires (check that the button shows for posts too).
4. Frontend `frontend/src/views/TeamView.vue`: the cards in a grid (one column on a phone), grouped by department (Hindi names by key), the search box and the four filters;
   the buttons of today stay; "Try it first" for AI posts. Calm, as D107: one main button on each card.
5. Tests: `backend/tests/test_posts_api.py` (the new fields; a practice run saves no record and no approval); Vitest `frontend/tests/views/TeamView.test.js` (search,
   filters, the price line, "Credits are off" wording when off).

### S25-04 More posts

1. Person posts (`person_only: true`, `does` in plain words) in `builder_data/company.json`: marketing ("Marketing lead", "Social media writer"), customer_support ("Support
   person"), delivery ("Delivery person"), people ("HR person"), compliance ("Accountant"). JSON only.
2. **The Analyst (AI):** `backend/roles_data/analyst.json` with one kind of work `an.weekly_numbers` (button "Numbers of the week", tier `fast`), installed with a schedule every
   Monday at 9:00 (company time). The facts come from code (`backend/app/services/insights.py` and `backend/app/core/key_numbers.py`: cash, money owed, best and slow
   goods where there is stock, late payers, quotes without an answer); one model call writes at most five short lines; `backend/app/core/fact_check.py` checks every
   number and name (a wrong one: the plain sentence from code instead, D31); a result view `frontend/src/components/results/WeeklyNumbers.vue`; the price in
   `backend/credits_data/prices.json` (2 credits). Member block `analyst` in department `leadership`, reporting to the CEO, `lines` empty (every business).
   No industry word in Python. Staff never see it (amounts, D109).
3. Tests: the Analyst's report with the stand-in model equals the facts; a wrong number from the model is replaced; the person posts give 422 `post_person_only` for AI.

### S25-05 The CEO plans a team

1. `backend/app/workforce/talk.py`: a new wish `plan_team` in `WISHES` (a goal or a wish for new posts or departments, not a named list of people, which stays `add_people`).
2. `backend/app/workforce/talk_team.py` (new, like `talk_people.py`): one call of the `fast` tier with the closed list of the company's catalog (key, title, what it does)
   and the kinds of work that can be hired. The model only chooses keys from the list and copies job titles the owner named that are not in it; at most 8; never a name;
   never a department (code decides). Schema like `talk_people.schema()`.
3. `backend/app/services/team_plan.py` (new): `card_of(company_id, chosen) -> dict` builds the card by code: each row with key or title, AI or person (AI only when the post
   has a job for this business, D59; person posts never AI), the department (the fixed name of the block; a person's own title gets the department of the nearest catalog
   post, changeable on the card), the boss (the department's top member, else the CEO; the rule of S22-07), credits a month (S25-03), what starts working (`posts.processes_needing`).
   `apply(company_id, group_id, rows, *, actor)`: one transaction; for each ticked row `posts.add_ai_post`, `posts.mark_person` or `people.add_person`; the audit row
   `team.planned` with `group_id` and the member ids makes a second press give the same members (as `add_many`). Nothing exists before `apply`.
4. Route `POST /api/v1/companies/<company_id>/team-plan` (owner) with `group_id` and rows; the talk message holds `team_card` with its `group_id` (made once on the server,
   like the writing card), and `read_talk` tells `added` like the people card (S22-06).
5. Frontend `frontend/src/components/talk/TeamCard.vue` (like `PeopleCard.vue`): rows with ticks, AI or person where both are possible, the department for people rows, the
   price a month, "Add these" and "Not right". It shows "Added" from the server after a reopen.
6. **Without the AI's yes** (D68, D127): `talk_plain` cannot understand a goal; the answer offers the button "Choose posts in the catalog" (to the Team page) and the
   button that allows the AI. Never a bare "I cannot".
7. Tests `backend/tests/test_talk_team.py` with the stand-in: a goal gives a card with catalog posts only; a forbidden or unknown key from the model is dropped by code; a
   person post never as AI; no member before `apply`; `apply` twice gives the same members; a staff login cannot reach it; Hindi and Hinglish goals. Vitest for `TeamCard.vue`.

### S25-06 "What do you want to build?"

At the top of `TeamView.vue`: a text box and "Ask {CEO}". It opens the talk window with the sentence in it (the talk store's `outbox`, as `WritePanel.vue` does) and sends it.
Under it: "Or choose below." No other path: nothing is added by the sentence.

### S25-07 A post off for the whole app

`app_settings` key `posts_off` (a list of post keys, admin only, in the control room's Settings with a switch for each post of `builder_data/company.json`, never the CEO).
`posts.catalogue` and `team_plan.card_of` leave those posts out; members that hold them already stay. Tests.

### S25-08 `flask check-team`

`backend/evals/team_cases.json`: 20 goals (English, Hindi, Hinglish; candle, service, software, shop, school), each with the posts that must come and those that must not
(never an AI for a person post, never Technology outside software). `backend/app/cli/` command `check-team` like `check-builder`. CI uses the stand-in. **The real run waits for
Mohit's word "measure"** (Haiku only, about 2 cents).

## Order of building

S25-01, S25-02, S25-03, S25-04, S25-05, S25-06, S25-08, S25-07, S25-09.

## Cut first

Only with Mohit's yes: S25-07, then "try it first" of S25-03 (probation stays), then the Analyst of S25-04.

## Not in it

A blank AI employee (D59). Departments with new names other than Technology (D60). Posts that write to sellers or post on social media by themselves. Moving the people of
existing software companies into Technology.
