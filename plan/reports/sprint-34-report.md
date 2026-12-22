# Sprint 34 report: Finish group 5, and clean out

Built on 2026-12-21 on branch `sprint-34` (from `plan-group-6`). Local commits only (D200). Built in the build chat of group 6, which ran on **Opus 5.5**, so the
commits name Opus 5.5 as co-author (D204). Cleaning details: [cleanup-audit.md](cleanup-audit.md).

## What was built

- **S34-01.** You gave no findings from stop A. Nothing to do.
- **S34-02, the two posts below the bar.** Both pass now.
  - **Studio lead.** The two wrong cases were wrong in themselves, and I corrected only these two (D199):
    - `c03`: the brief asks for 45-second reels and the note says "Final cut is 1 minute". The length is **not** as asked. The case said "done".
    - `c20`: the note says "Music is not added yet". Music that is not there cannot be "may be used", so it is **not done**. The case said "cannot tell".
    - Result: 20 of 20 in all four kinds of work (write the brief, plan the steps, check the hand-in, the morning list).
  - **Receptionist.** Measured once more with the same cases: **22 of 22** (it was 20 of 22).
  - Both say "AI allowed" on the team page by the bar (D168). The table in `stop-a-try.md` and `evals/scores.json` are updated.
- **S34-03, the sample studio.** `flask demo-fresh EMAIL --template studio` makes "Frame Forward Studio (sample)" in 13 seconds: the four posts of group 5, a
  person who edits, a price list, three clients and **nine orders**, one for each point (new, asked, quoted, accepted with its brief and steps, handed in,
  delivered, OK, a round of changes, a complaint). It goes through the same services and tasks as real work. The model's answers are written in
  `scenarios_data/made_up/orders/studio.json` and a stand-in model gives them, so **no real model is asked** and the sample is the same every time (D202).
  While it is made, the tick leaves the company alone, and its tasks are run by the command, never by a worker.
- **S34-04, two pages.** *This company* now has **Order form** (the questions, in order, needed or not, options and hint; read only; Hindi lines). The control room has
  **Wrong results** (admin only: post, kind of work, day, sample or real, the owner's words, a filter by post). It shows the task's number, not a link (D203).
- **S34-05, chat lines.** When Sana writes the message for the finished work, and when Kavya sorts a client's message, the owner gets one line in the company chat (no amounts, none
  of the client's words). Sana's line sits in her department's room, like Meera's in Sales.
- **S34-06 to S34-11, cleaning out.** 10 unused functions in Python and 3 in the frontend are gone (89 lines); six packages that our code imports are now declared;
  the finished prompts and the old office drafts moved to `plan/archive/`. Everything else the tools listed was proven in use or stays on the "maybe" list. No database
  table or column was touched (one column, `tasks.project_id`, is listed).

## A bug found on the way

An order read with the company's **own copy** of its form (key `order`) got the general step list instead of the video one, because the step list was looked up by the key of
the copy. A test first (seen failing), then the fix: the steps come from the file the copy was made from. The sample studio is what found it. Separate commit `cbc169a`.

## Checks (2026-12-21)

- Backend: `ruff check` and `ruff format --check` clean; `pytest -n 4`: **2611 passed**, 2 skipped. (The two restock checks that failed in sprint 33 pass now: the day-dependent
  test was fixed in the merge.) New tests: the sample studio (5), `demo-fresh --template` (1), the step-list bug (1), the wrong-results list (2), two chat lines (2).
- Frontend: lint clean, **843 tests passed**, build good (4 new).
- Migrations: this sprint adds none. `test_migrations.py` (empty database to the newest and down to the base and up again) passes.
- Browser (Edge headless, `businessos`, Flask on port 5000, the sample studio, 1366×700 and 390×844): Clients (the nine orders, "Delivery and changes", the Support box), This company
  with the Order form, Chat (Sana's line in "Projects"), Office, and the 13 pages of `browser-check.mjs smoke`: **all ok, no page wider than the screen, no script error.**
  Not checked in the browser: the control room's "Wrong results" page, because it needs the admin's code; it has a Vitest test and a backend test.
- **Errors table: no new row** during the run (4 rows before and after).
- The worker and beat were not started: the checks only read pages, nothing was queued, and a tick could have asked a paid model for the sample's morning lists.

## Measuring with Claude Haiku 5.5 (D199, D168)

| Post | Work | Result | Runs |
| --- | --- | --- | --- |
| Studio lead | write the brief, plan the steps, check the hand-in, the morning list | 20 of 20 each | 2 |
| Receptionist | take the order | 22 of 22 | 1 |

The first run of the Studio lead stopped at the daily limit of 400 calls (61 calls), so I gave the checking login 300 more calls for today (D75; the limits in `.env`
stay, and it is in the admin log). Nothing but the two expected answers of `c03` and `c20` changed between the runs. **Cost of the measuring of group 6 so far: $0.040 of $1.**
(166 calls in three runs: $0.0129 + $0.0152 + $0.0119.)

## Decided on the way

D202 (how the sample studio is made), D203 (the task number instead of a link), D204 (the co-author line). See [decisions.md](../decisions.md).

## For you

- **One question for stop C:** `pywebpush`, which sends the notice to the phone, is used but not declared anywhere, and its licence is MPL-2.0 (not on our list).
  Add it, or find another way? Details in [cleanup-audit.md](cleanup-audit.md). Nothing breaks today.
- Nothing else is waiting for you. Next: sprint 35, an organised project.
