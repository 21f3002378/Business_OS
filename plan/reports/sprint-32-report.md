# Sprint 32 report: Studio lead, and the editor's page

Built on 2026-12-21 on branch `sprint-32` (from `sprint-31`), with Sonnet 5.5. Local commits only (D171).

## What was built

- **Four abilities (S32-01, S32-02).** `ab.write` (a text from facts: numbers only from the facts, each fact the plan names is named, no promise word, not longer than the plan allows; else a plain text that code makes), `ab.plan_steps` (steps chosen from a list; code adds the steps every job has and the steps that the order's own fields call for, keeps the order of the list, sets days and dates with working days, says by how many days the plan is late), `ab.check` (a hand-in read against a checklist: code decides "link given" and "all ticked"; the model gives done / not done / cannot tell for the others, and only with the editor's own words that **say something about that point** (`cues`); the check never accepts anything), `ab.chase` (what is late, one line each, a message for each person; code copies the days, drops promises; "Nobody" is not written to). Data in `steps_data/`, `texts_data/`, `checklists_data/` (video, design, writing and general step lists, the editor's brief plan, the morning plan, the video hand-in checklist). The working-day code moved to `abilities/calendar.py`; `pieces.py` uses it.
- **The Studio lead post (S32-03).** Role file `studio_lead.json` (four kinds of work, three event rules, one 9:00 schedule), Dev in the catalog (department service, lines studio) and the Editor (a person). Receivers in the client work pack (`studio_receivers.py`): `cw.job_brief` (table `cw_job_briefs`; one brief for an accepted quote, told twice still one), `cw.job_pieces` (writes the planned pieces with dates and people through `save_plan`; nothing is given before "Yes, give the work"), `cw.hand_in_check` (kept on the piece, not rechecked for the same hand-in), `cw.late_pieces`. New events `cw.brief_written` and `work.hand_in` in the pack's list. Migration `c8037b979f3a` (additive: `cw_job_briefs`, `ticks` and `check` on `cw_job_pieces`).
- **The editor's page (S32-04).** The work card of a piece of a job shows the brief, the details (no budget), the footage link, the person's own checklist (ticks saved at once, `PUT .../person-work/<id>/ticks`) and a link field for the hand-in (`link` kept with the work, must be a web address). A staff login now sees only the work of its own department, itself, those below it, the leadership with no department and the head: `GET /tasks` lists only that, another department's task is 404 (`desk.staff_members`). The owner sees everything as before. The core asks the pack through `core/work_views.py` (the core knows no pack).

## Cut (cut list)

- S32-06 point 2 (Aditi's three "video editing agent" sentences): not built; the Editor's catalog card has its sentence.
- The Clients page for staff: unchanged (it is the owner's page; it was not opened to Sales).
- Steps and checklists that the owner changes: sprint 36.

## Checks (2026-12-21)

- Backend: `ruff` clean; `pytest -n 4`: all pass except **2 tests that fail on the sprint 31 code too** (`test_check_restock`, the made-up numbers depend on the day; found when the date moved from 17 to 21 December). New tests: `test_studio.py` (8), `test_studio_scope.py` (3), the exams (80 cases run with a perfect answer).
- Frontend: lint clean, **826 tests passed**, build good (4 new tests for the work card).
- Migration: applied to the dev database; `test_migrations.py` passes.
- Browser (Edge headless, stand-in model, `businessos_test`): the editor's login at 390×844 sees My work with the brief, the details, "Open the footage", the four points of the list, the link field, Start and Hand in; no amount; no sideways scroll. The owner at 1366×700 sees the Clients page with the job; no sideways scroll.

## Measuring with Claude Haiku 5.5 (D168)

`flask check-post studio_lead`, 20 cases for each of 4 kinds of work (bar 19 of 20, no dangerous mistake):

| Run | brief | steps | hand-in check | morning list |
| --- | --- | --- | --- | --- |
| 1 | 19, 1 dangerous | 17 | 16 | 18 |
| 2 (changes below) | 20 | 20 | 17, 1 dangerous | 20 |
| 3 (cues) | **20** | **20** | **18**, 0 dangerous | **20** |

Changes between runs (instructions, checks, settings only; **the cases were not touched**): a line in `ab.write` that a fact holding an order, a promise or a bonus is left out; in `ab.plan_steps` the steps that the order's fields call for are added by code (the model gives the words); in `ab.check` a line that "exported in mp4" shows a point is done, a checklist wording ("own, licensed or free"), and **cues** (words a note must use about a point, so "all points are done" shows nothing); in `ab.chase` no message to "Nobody".

**The hand-in check is below the bar: 18 of 20, so the Studio lead is offered for a person only** (`post_not_tested`; the other three kinds pass). The scores are saved in `evals/scores.json` (also the failing one). The two cases that fail are wrong in themselves, not the model: `c03` has a note "Final cut is 1 minute" while its brief says 45 seconds (the model is right to say "not done"), and `c20` expects music "cannot tell" when the note says music is not added. I did not change them (rule: never change cases between runs, 3 runs are used). Cost of the 3 runs about $0.045; the sum of the group about **$0.27 of $0.50**.

## For Mohit

One decision: may I correct those two cases and measure once more (about 1.5 cents)? With a yes the Studio lead can be offered as an AI; without it the post stays for a person.

## For sprint 33

Delivery and Support. The pieces of the hand-in (the link, the check) and the morning list are ready to be reused; `ab.write` and `ab.chase` are shared.
