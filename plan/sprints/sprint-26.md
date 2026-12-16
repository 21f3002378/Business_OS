# Sprint 26: A desk for each employee

**Status:** planned on 2026-12-16 (group 4, [plan](../group-4-plan.md)). Check it again against the code of `sprint-25` before building.
**Need:** should. **Size:** about 30 hours. **Ready by, at the latest:** Tuesday, 19 January.
**Branch:** `sprint-26`, from `sprint-25`. Local commits only (D146).
**Goal:** every employee, AI or person, has one page where the owner sees what it does, what it made, what it was told and what it told others, what it may use and what
it costs. Everything on it comes from saved records (D115: never invented).
**Checkpoint:** from the chart to Rohan's desk: his open and finished work, the results as documents, "With Aditi" (what Aditi gave him, what he reported up, what he asked
you), "With his team", what he may use and never do, his credits this month, and the trace of one call. A staff login opens its own desk and the desks of the people below
it, and sees no amount (test).

## What you will see at the end

1. A button **"Open the desk"** on the employee panel and in the list of the office; the page `/office/employee/<id>`.
2. **At the top:** name, title, AI or person, department, boss, level, status (on probation, paused), credits this month (owner only).
3. **Work:** what is open now and what is next; what was finished, each result shown as the document it is (the stock report, the money report, the letter of a quote,
   the reminders, the weekly numbers); a search in finished work.
4. **With {boss}** (up): what the boss or the owner gave, what the employee reported up, what it asked the owner, where it got stuck. You write here only to the CEO and
   the top posts (the talk of D43 and D114); to everybody else you give work with a button, through their contact (as in the rooms, S22-05).
5. **With the team** (down): the work it passed on to colleagues and people, and their answers (done, handed in, sent back).
6. **What it may use, and what it never does:** the tools of its job in words, its job card (link to the editor), the hard limits of the company.
7. **The trace** (owner only): for each run the steps, the model, the words (tokens), the time and the cost.

## Questions (answered in the [plan of group 4](../group-4-plan.md))

| # in the plan | Question | Recommendation |
| --- | --- | --- |
| 13 | The desk of an employee | Only from saved work; you write to the CEO and the top posts, the others get work with a button |

## What was checked in the code (2026-12-16)

| Finding | Where | What it means |
| --- | --- | --- |
| The profile of a member (job, when it works, practice, probation) and its job card and level | `backend/app/api/members.py:41-190`; `backend/app/services/profile.py` | The desk reads them; no new writing |
| Tasks can be listed for one member; a task knows its parent (the leader's task) and its parts | `backend/app/api/tasks.py:118-136` (`member_id`, `view`); `backend/app/models/work.py` (`parent_id`, `TaskDependency`) | "With the boss" and "With the team" are made from parent and parts |
| The chat writes lines from saved events, with `task_id` | `backend/app/services/chat.py:548-610` (`from_event`, `_approval_line`) | The desk may show those lines too |
| The talk with a top post | `backend/app/models/talk.py` (`member_id`), `TalkWindow.vue` | The up thread of a top post is a link to that talk |
| The result views of each kind of work | `frontend/src/components/results/index.js` | Used again on the desk |
| Runs and steps with tokens and cost are shown in a task | `frontend/src/components/TaskRuns.vue`; `backend/app/api/tasks.py:89-110` (`_step`) | The trace part reuses them |
| What a staff login may see: `is_hidden`, `people_work.is_above` | `backend/app/api/tasks.py:55-86`; `backend/app/services/people_work.py` | The desk uses the same rules (D104, D109) |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S26-01 | Plan | Board checked against `sprint-25` | Changes written | 1 |
| S26-02 | Full stack | **The desk page** and its route; the button on the panel and in the list | Opens for AI and people; staff rules (tests) | 4 |
| S26-03 | Full stack | **Work:** open and next, finished with results as documents, a search | Equal to the tasks of the member (tests) | 6 |
| S26-04 | Full stack | **Up and down:** `services/desk.py` makes both threads from saved records only | Every line belongs to a saved task, approval or chat line (test); nothing for staff with an amount | 8 |
| S26-05 | Frontend | **What it may use and never does;** job card link; level; credits this month | Owner sees credits; staff do not | 3 |
| S26-06 | Frontend | **The trace** (owner only) | Steps, model, tokens, time, cost; nothing for staff | 2 |
| S26-07 | Full stack | **Staff:** their own desk and those below them; nothing else | 404 for any other desk (test); no amount anywhere | 3 |
| S26-08 | Review | Report, board, demo script, backlog; the checkpoint in the browser at both widths; all checks | All green | 3 |

## How to build each task

### S26-02 The desk page

`frontend/src/views/DeskView.vue`, route `/office/employee/:memberId` (name `desk`, `needsCompany`), opened from `EmployeePanel.vue` ("Open the desk"), from
`OfficeList.vue` and from the chart's node menu. One read endpoint `GET /api/v1/companies/<company_id>/members/<member_id>/desk` (role `staff`, with the checks of S26-07)
that gives the header and the two threads (S26-04); work comes from the existing task list (`member_id`), the profile from the existing profile route. On a phone the
parts are tabs: Work, With {boss}, With the team, Job, Trace (owner).

### S26-03 Work

The open tasks (status not done or cancelled) first, then the finished ones, newest first, 20 at a time (the cursor of the task list). A finished task opens its result
view inside the desk (`resultViews[task.type]`), else its sentence. A search box filters finished work by title (server side: a `q` on the task list, `ILIKE` on the
title, scoped). Tests: the lists equal the member's tasks; the search finds by title only in this company.

### S26-04 Up and down

`backend/app/services/desk.py` (read-only):
- `up(company_id, member_id, viewer)`: in time order, the tasks of the member with what started them (`input.because`, the parent's leader, the owner's ask, a schedule:
  "Every Monday at 8:00"), its reports (done with the headline), its requests (approvals it asked for, with the state), its problems (needs help, with the reason);
  plus the chat lines with `task_id` of these tasks.
- `down(company_id, member_id, viewer)`: the parts it passed on (tasks whose parent is a task of this member, and people's work it gave), with the answer of each
  (done, handed in with the note, sent back with the note).
- Each line: time, who, what, the task id (the page opens the task drawer). **No line without a saved row behind it**; the test makes rows and checks that every line has
  its row and that no line is made without one.
- For staff: lines with amounts are left out (the rules of `is_hidden`, D109).
- Writing: for a member with `owner_contact` the up part has the button "Talk to {name}" (opens the talk with that member, S18-04); for any other AI employee "Give work"
  (the buttons of `asking.ask_member`, S22-05); for a person, "Give work" for those above them (as `people_work.give_work`).

### S26-05 What it may use and never does

The tools in words (`talk_data/tool_words.json`, S25-03), "What I do / may do / do not do" from the job card (`JobDescription.vue`), the hard limits of the company
(`org.graph.limits`), the level (`ModelLevel.vue`, owner) and the credits this month of this member (`use.company_use` `by_member`, S23-02; owner only).

### S26-06 The trace

For the owner: the runs of the shown task with their steps (`TaskRuns.vue`), and a line for the whole month (calls, tokens, credits) from S23-02. Staff never get it.

### S26-07 Staff

The desk route allows: the owner, the person themself (its own member), and a person above (`people_work.is_above`). Anybody else: 404 (the company answer for "not
yours", conventions). Tests for each case, and that no amount reaches a staff login (the word test of sprint 12 on the desk answer).

## Order of building

S26-01, S26-02, S26-03, S26-04, S26-07, S26-05, S26-06, S26-08.

## Cut first

Only with Mohit's yes: the search of S26-03, then S26-06 (the trace stays in the task drawer as today).

## Not in it

Files of an employee as a folder with a size limit (backlog: a desk with 1 GB, after the competition). Chats between AI employees. Writing to an employee who is not a top
post (D43).
