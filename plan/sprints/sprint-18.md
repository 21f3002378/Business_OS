# Sprint 18: A software team

**Status:** **built locally on 2026-12-16 on branch `sprint-18`; not pushed yet (D130).** See [the report](../reports/sprint-18-report.md). Planned in detail on 2026-12-15 (group 3); **checked again on 2026-12-16 against the code of the branch `sprint-17`**, after sprints 16 and 17 were built.
It is the old sprint 17 draft (D113, D114, D123), built on the posts of sprint 16. The questions below are answered (D131: yes to every recommendation). It also takes back
what sprint 17 left out although Mohit had approved it (S18-10) and the small rest of sprints 16 and 17 (S18-11). Waiting for Mohit's yes to the plan of sprints 18 to 21.
**Need:** should. **Size:** about 55 hours (45, and 10 taken back from sprints 16 and 17). **Ready by, at the latest:** Sunday, 7 February.
**Branch:** `sprint-18`, from `sprint-17`. Local commits only until the end of sprint 21 (D130).
**Goal:** a small software firm (like Owner 2's) finds its daily work in the app: people with skills, an AI product manager who plans with the owner, and a morning list
of what is late.
**Checkpoint:** the owner describes a software firm and ticks "We build software for clients"; the team has the CEO, the Product manager and the Scrum master as AI, and four
posts for people. The owner talks directly to the product manager about an accepted quote; the job is split into pieces for four people with dates; after **Yes** each person
has the work in "My work". The next morning the list says what is late and why, and that one person is on leave.

## How it keeps D59 and D60

| Rule | What it says | How the software team keeps it |
| --- | --- | --- |
| D59 | An AI employee only exists if it can really work | **Developers, tester and code reviewer are posts for people only** (S18-03). Two AI posts really work, because their work comes from records: the **Product manager** splits a job into pieces from the quote and the owner's words, and proposes who does what and when; the **Scrum master** writes the morning list from the records of the pieces and of attendance. An AI does not write code (D116, D122) |
| D60 | Department names are fixed | One more fixed name, **"Technology"** (D123), used only by this kind of business. The builder's model is not asked about it (D58) |
| D43 | The owner talks to the CEO or a top post | The product manager is a top post (`owner_contact`); the CEO stays the head (`talk.head_of` takes the one without a boss first) |

## What you will see at the end

1. **A software firm as a kind of business:** the tick "We build software for clients" on the proposal gives the department Technology, the Product manager (AI), the Scrum
   master (AI) and the posts Frontend developer, Backend developer, Tester, Code reviewer (people only, each with a skill pack of sprint 17).
2. **Talk to the product manager:** a second name in the talk window. A line can be passed to the CEO with **Tell Aditi**; the CEO's talk shows it, written as it was said.
3. **The pieces of a job:** proposed by the product manager or written by the owner, with dates calculated by code, a person for each, and **Yes, give the work**.
4. **The board of a job:** to do, doing, to check, done.
5. **Present, absent, half a day, leave:** one tap for each person.
6. **Each morning:** what is late, who waits for whom, who is away. "Nothing is late" is a good answer.

## Questions, with my recommendation

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **The thirteenth department "Technology", only for software firms** (D123) | **Yes.** The owner cannot rename it (D60), the builder's model is not asked (D58) |
| 2 | **How does the app know it is a software firm?** | By the tick "We build software for clients" on the proposal, shown when the business does projects. The AI is not asked, so the builder's measurement (D72) does not change |
| 3 | **Product manager and scrum master AI, the four others people only?** | **Yes.** A person can take over the AI posts (A person does this, sprint 16). AI programmers stay out (D116, D122) |
| 4 | **What is passed to the CEO from the talk with the product manager?** | Only a line the owner chooses with **Tell Aditi**, written as it was said, with who said it. Nothing is summarised or invented |
| 5 | **Who enters attendance?** | Each person for the own day (today and the last 7 days); the one above and the owner can correct it, with a trace. No pay, no hours |
| 6 | **Which days count for dates?** | Monday to Saturday; Sunday is free. A setting of the company can change the free day |

## What was checked in the code (2026-12-15)

| Finding | Where | What it means |
| --- | --- | --- |
| `talk_messages` belong to a company and a user; there is no member, so every talk is with the head | `backend/app/models/talk.py:17-27` | A new column `member_id` (null = the head, so old talks stay) |
| `head_of` takes the AI owner contact without a boss first | `services/talk.py:44-50` | Marking the product manager as `owner_contact` does not change the head |
| `asking.contacts` walks up to the nearest owner contact | `services/asking.py:102-112` | People under the product manager reach the product manager |
| Work for people: `give_work(company_id, person_id, title, note, user_id)` checks `is_above`; steps in `RULES`; `work_of`, `to_check` | `services/people_work.py:29-197` | The pieces become this work after the owner's yes |
| A job today is an accepted quote with payment parts (`JobPart`: start, middle, end); `mark_part_done`, `parts_of` | `packs/client_work/jobs.py:94, 200` (`mark_part_done`, `parts_of`), `packs/client_work/models.py` | Pieces of work are new and belong to the quote, beside the payment parts |
| The builder's blocks are strict; a department has `presence`; templates are chosen by `TemplateChoice` | `services/building_blocks.py:31, 54-63, 89, 121` | New fields: a department only for templates, posts for people only, a tick |
| The CEO's schedule: `morning_brief`, cron `0 8 * * *` | `backend/roles_data/ceo.json` | The scrum master's list runs at 08:30 |
| Measured cases live in `backend/evals/*.json`; `check-all` runs them with the real model | `backend/evals/`, `app/cli/check_all.py:123` | Ten cases for splitting a job are added; the real run waits for Mohit's "measure" |
| "What stops you" is saved at the start but the talk does not use it | `services/first_steps.py:204, 226` (`say`, `what_stops`) | S18-09 gives it to the CEO |
| **Built in sprint 16:** a post without `lines` in the catalogue is offered to every company | `services/posts.py` (`_blocks_for`) | The software posts are offered only with the tick (S18-02) |
| **Built in sprint 16:** the builder gives a post that the owner did not name to an AI | `services/builder.py` (`_holders`) | A post for people only starts as **Not now** and refuses AI (S18-03) |
| **Built in sprint 16:** without the AI's yes the talk still answers ready questions, how-to and "add people" by code | `workforce/talk_plain.py` | The product manager's talk uses the same code routes (S18-04) |
| **Built in sprint 16:** the job card can be changed, undone and set back | `services/job_card.py` (`change_card`, `undo`) | "This was wrong" changes a job card only through these (S18-10) |
| **Built in sprint 17:** skill packs for people, and a model level for each employee | `services/skill_packs.py` (`packs_for`), `gateway.level_of` | S18-03 offers the packs; the product manager's model follows its level |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S18-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S18-02 | Backend | **The kind of business "software firm"** | Two software descriptions with the tick get the team; without the tick nothing changes; `check-builder` unchanged (tests) | 6 |
| S18-03 | Full stack | **Posts for people only, with skill packs** | An AI cannot be put on them (tests, Vitest) | 2 |
| S18-04 | Full stack | **Talk directly to a top post (D114)** | Staff cannot open it; an AI that is no contact cannot be chosen; the CEO's line is the owner's choice, word for word (tests) | 8 |
| S18-05 | Full stack | **The product manager splits a job** | Every piece comes from the quote or the owner's words; nobody gets work without the yes; without AI the owner writes the pieces (tests, ten cases with the stand-in) | 9 |
| S18-06 | Frontend | **The board of a job** | With a mouse, fingers and keys (Vitest) | 5 |
| S18-07 | Full stack | **Present and absent** | A person enters the own day; the one above corrects it with a trace (tests) | 5 |
| S18-08 | Backend | **The scrum master's morning list** | Only what stands in the records; "nothing is late" (tests) | 4 |
| S18-09 | Full stack | **"Late" in the lists, and the CEO is told what stops the owner** | The office drawing is not changed (D128) (tests) | 3 |
| S18-10 | Full stack | **"This was wrong": Aditi proposes a better job card** (S17-08, left out in sprint 17, approved in D131) | A proposal changes only what a job card may hold; nothing without a yes; no model without the agreement (tests) | 6 |
| S18-11 | Full stack | **What sprints 16 and 17 left open** (the list below) | Each point has its test | 4 |
| S18-12 | Review | Report, demo script, board, roadmap; the checkpoint played | All checks green | 2 |

## How to build each task

### S18-02 The kind of business "software firm"

1. `builder_data/company.json`: department `technology` ("Technology") with a new field `template_only: true` (`DepartmentBlock`); departments with it are never
   offered to the builder's model and never in its answer (D58). Members of the catalogue: `product_manager` (AI, job `product_manager`, department technology, reports to
   the CEO, `owner_contact: true`), `scrum_master` (AI, job `scrum_master`, reports to the product manager), `frontend_developer`, `backend_developer`, `tester`,
   `code_reviewer` (department technology, reports to the product manager, new field `person_only: true`). All of them with a new field `tick: "software"`
   (`MemberBlock`): only offered when the tick is set.
2. `TemplateChoice` gets `tick: str | None`; a new choice `software_firm` before `service_firm` (needs sales, lines projects, tick software).
3. `Chosen.software: bool = False`; `ProposalOut.software_question: bool` (lines include projects). `ProposalForm.vue`: the tick "We build software for clients".
4. `templates_data/software_firm.json` from `service_firm.json` (pack `client_work`, playbook `quote`, `ready_questions` of the service firm), with the department
   Technology and the posts above; a sample made the way the service firm's sample is made, with software price items in JSON.
5. `roles_data/product_manager.json` (task type `pm.split_job`, no tools that change records) and `roles_data/scrum_master.json` (task type `sm.morning_list`,
   schedule `morning_list`, cron `30 8 * * *`).
6. `services/posts.py` (`_blocks_for`, sprint 16): a post with a `tick` is offered only to a company with that tick (`company.settings["ticks"]`, saved by the builder
   from `Chosen.software`). The Team page of a service firm does not show the software posts.
7. Tests: two software descriptions with the tick → the team and Technology; the same without the tick → as today; `check-builder` with the stand-in unchanged; the Team
   page of a service firm has no software posts.

### S18-03 Posts for people only, with skill packs

`posts.catalogue` sends `person_only`; `add_ai_post` refuses such a post (422 "This post is for a person"); the proposal and the Team page show only **A person** and **Not now**
for it. In the builder (`_holders`, sprint 16) a post for people only that the owner did not name starts as **Not now**, so no made-up people come into a real company, and
`"ai"` for it is refused (422). The sample software firm has made-up people in these posts. When a person is put on it, the skill packs that fit its title (S17-05) are
offered. Tests and Vitest.

### S18-04 Talk directly to a top post (D114)

1. Migration: `talk_messages.member_id` (null = the head). `services/talk.contact_of(company_id, member_id)`: only AI members with `owner_contact` at work; otherwise 404.
2. `api/talk.py`: reading and asking take `member_id`; the list of contacts for the window. `TalkWindow.vue`: "Talk to" with the contacts, shown when there is more than one.
3. The product manager's talk uses `run_talk` with its own looks (jobs, pieces, people's work, attendance; registered like the other looks) and offers ("Split a job",
   "The morning list"). Without the AI's agreement the code routes of S16-02 work here too.
4. **Tell Aditi:** a button on each line of this talk (owner only). It saves a line in the CEO's talk, written by code: "Agreed with Priya (Product manager): «…»", the words
   exactly as they stand. Audit `talk.told_head`.
5. Tests: staff 403; a member who is no contact → 404; the CEO's line equals the chosen line; old talks without `member_id` stay with the CEO.

### S18-05 The product manager splits a job

1. Table `cw_job_pieces` (client_work models, migration): `quote_id`, `position`, `title` (at most 120), `skill` (at most 40, may be empty), `person_id` (a human member,
   may be empty), `days` (1 to 60), `after_id` (another piece, may be empty), `status` (`planned`, `given`, `done`), `task_id` (the `person.work` task), `starts_on`,
   `due_on`, `source` (`quote_line:<n>` or `owner_words`), `created_by`.
2. `packs/client_work/pieces.py`: `plan_dates(pieces, start, free_days)` (code: each piece starts after the one it waits for, counts working days, question 6);
   `propose_people(company_id, pieces)` (code: a person whose skills or title share words with the piece's skill, the one with less open work first);
   `give(company_id, quote_id, *, actor)` → `people_work.give_work` for each planned piece with the dates in the note, status `given`, `task_id` saved.
3. A task `pm.split_job` for the product manager (`workforce/`): input the quote and the owner's words; the model (tier standard) answers at most 15 pieces as JSON
   `{title, skill, days, after, source}`; code drops a piece whose `source` names no quote line and is not from the owner's words, and checks the numbers.
   Without the AI's agreement there is no model: the owner writes the pieces in the same form.
4. The result is a card for the owner: the pieces with dates and the proposed person (changeable), **Yes, give the work**. A sentence never gives work (D81, D104).
5. `backend/evals/job_splits.json`: ten cases (a quote and the owner's words, what must and must not come out). A check in `check_all.py`, skippable; tests run it with the
   stand-in. The real measurement waits for Mohit's "measure".
6. Tests: dates over a Sunday; a piece that waits for another; a person without the skill is not proposed first; nobody gets work before the yes; a piece from nowhere is dropped.

### S18-06 The board of a job

On the Clients page, an accepted quote opens its pieces as four columns: to do (`planned`, `given`), doing, to check, done, following the steps of `people_work.RULES`.
Moving a card is the person's step (only who may take that step). With a mouse, fingers and keys. `components/clients/JobBoard.vue`. Vitest.

### S18-07 Present and absent

1. Table `attendance_days` (migration): `member_id`, `day`, `kind` (`present`, `absent`, `half_day`, `leave`), `note` (at most 200), `by_user_id`; unique (company, member, day).
2. `services/attendance.py`: `set_day(company_id, member_id, day, kind, note, *, user_id)`: the person for the own day (today and 7 days back); the one above
   (`people_work.is_above`) and the owner for others; a change by someone else is audited with before and after. `days_of(company_id, day)`.
3. API and screens: in "My work" (`MyWorkView.vue`) four buttons for today; for the boss and the owner a list of today's people with the four buttons (Team page or the
   people panel).
4. Tests: a person cannot set another's day; the boss can, with a trace; 8 days back is refused; staff of another company 404.

### S18-08 The scrum master's morning list

The kind `sm.morning_list` (`workforce/`), started by the schedule: code collects late pieces (due before today, not done: who, how many days), pieces that wait for another
that is late, and who is away today (attendance). The text is written by code; "Nothing is late today" when there is nothing. It appears in the product manager's talk and on
Home for the owner. No model is needed. Tests: each line points to a record; a person on leave is named; no records → "Nothing is late today".

### S18-09 "Late" in the lists, and the CEO is told what stops the owner

A piece past its date shows **late** in "My work", in the board and in the employee's side panel; the office drawing is not changed (D128). The CEO's facts for the talk and
the morning brief get the late pieces and `first_steps.what_stops(company_id)` (the owner's words from the start). Tests.

### S18-10 "This was wrong": Aditi proposes a better job card

Built as planned for S17-08; the job card of sprint 16 is there now.

1. On finished work (`components/TaskDrawer.vue`), owner only: **This was wrong** with a text field (at most 500 characters). It is not the button **Tell Aditi** of S18-04.
2. `services/job_feedback.py`: `propose(company_id, task_id, words, *, actor)` makes a task `org.job_feedback` for the head. Its kind (`workforce/job_feedback.py`) asks
   the model (tier standard, the head's level of sprint 17) with the employee's job card (`job_card.card_of`), what the task did (as `task_history` shows it) and the
   owner's words, and gets at most three changes from a closed list: `add_duty`, `change_duty` (number and new words), `add_limit`, `remove_own_limit` (number), each with
   one line of reason, as JSON that is checked. Code applies the rules of `job_card.change_card`; a change that breaks them (a locked line, more than 15 duties, a tool) is
   dropped.
3. The result is a request to the owner (the approvals of today) with the lines before and after. **Yes** → `job_card.change_card`, the audit names the task; **No** →
   nothing. A sentence never approves (D81).
4. Without the AI's agreement no model is asked: the owner gets the job card editor of S16-11, with the owner's words above it.
5. `credits_data/prices.json`: `org.job_feedback` costs 2.
6. Tests with the stand-in: a proposal with two changes → yes → a new version with them; a proposal that removes a locked line or names a tool → that change is dropped;
   no agreement → `model.asked == []`; staff cannot press it.

### S18-11 What sprints 16 and 17 left open

| Point | Where | Check |
| --- | --- | --- |
| The Clients page shows the 409 `post_missing` message with a link to Control, Team (S16-09) | `views/ClientsView.vue` (the error's `code`) | Vitest |
| "Nobody can do this kind of work yet" names the post when one is known: "Add a Sales manager under Control, Team." (S16-09) | `services/asking.py:67` | test |
| "What should I do next?" gets one line when a process waits for a post and has waiting records: "3 enquiries wait, and nobody answers them: add a Sales manager" (S16-09) | `services/ready_answers.py` (`what_next`) | test |
| Aditi's help names only the company's own ready questions, not all seven (S16-12) | `workforce/talk.py` (`_help` uses `ready_questions(language)`) | test |
| Strong is booked three times, once, and given back once after "no"; a task inside a process costs nothing (S17-03) | `services/credits.py` (`hold`, `give_back_ended`) | test |
| The data rule for every route of every level, and a price for every kind of work that costs (S17-09, a "never cut" item of sprint 17) | `gateway/__init__.py`, `credits_data/prices.json` | test |
| The control room's numbers by day put a call on the wrong day between midnight and 05:30 India time (the database counts days in its own time zone, the code in UTC); `test_admin.py::test_the_numbers_equal_what_was_saved` fails at that time | `services/control_room.py` (`by_day`: `cast(RunStep.created_at, Date)`) | the test passes at any hour |

## Order of building

S18-11 first (small; it closes sprints 16 and 17), then S18-02, S18-03, S18-04, S18-05, S18-06, S18-07, S18-08, S18-09, S18-10, S18-12. Each part ends with all checks and a
local commit.

## Builds on

Sprint 12 (`services/people_work.py`), sprint 16 (posts, the Team page, the code routes of the talk, the job card), sprint 17 (skill packs, model levels), `packs/client_work/jobs.py`,
`services/talk.py`, `members.owner_contact`.

## Cut first

Only with Mohit's yes: Mohit asked for everything (D131). If he agrees to cut: the board (the pieces stay a list), then "late" in the lists, then attendance. **Never cut:** the yes before work is given, nothing invented in "Tell Aditi".

## Not in it

An HR employee (after the competition), files and a desk for everybody, pay, contracts, AI that writes code (D116, D122).
