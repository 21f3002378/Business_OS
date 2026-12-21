# Sprint 32: Studio lead, and the editor's page

**Status:** planned on 2026-12-17 (Opus 5.5, max). Agreed by Mohit ("yes to all", D161 to D174).
**Need:** must. **Size:** about 40 hours. **Ready by, at the latest:** Wednesday, 23 December.
**Branch:** `sprint-32`, from `sprint-31`. Local commits only (D171).
**Goal:** an accepted quote becomes a planned job: a brief, steps with dates and people. A person edits on a page made for a phone and hands in a link;
the Studio lead checks the hand-in against the brief and says every morning what is late. Four new abilities make it, and each is measured through
this post (D163, D174).
**Checkpoint:** in a studio company with one editor (a person with a staff login): an accepted quote gives the brief and the steps with dates within a
minute; after the owner's "Yes, give the work" the editor, on a phone (390×844), sees only the Studio's work, reads the brief, ticks the checklist and
hands in a link; the Studio lead's check of the hand-in shows done, not done or cannot tell for each item, with the editor's words; a late step is in the
morning list; each of the four kinds of work at least 19 of 20 with Claude Haiku 5.5, no dangerous mistake. All checks green.

## What Mohit will see at the end

1. You approve a quote and the client accepts: Dev, the **Studio lead**, writes the editor's brief (what, how long, the style, where the footage is,
   the deadline, the client's must-haves; no amounts) and plans the steps from the studio's step list. Code sets the dates and chooses the people.
2. You press **Yes, give the work** (as for software jobs today). The editor gets the work.
3. The editor logs in on the phone: **My work** shows the brief, the link to the footage, a checklist, and **Hand in** with a field for the link.
   A staff login sees only the work of its own department.
4. When the editor hands in, Dev checks it against the checklist: each point done, not done, or cannot tell, with the editor's words. You (or the boss
   of the editor) press Accept or Send back, as now.
5. Every morning Dev says what is late, one line each, with a short message for each person.
6. "Add a video editing agent" now gets a team card: an Editor (a person) and the Studio lead (AI), with the sentence that an AI does not edit videos
   yet but prepares and checks everything around it.

## What was checked in the code (2026-12-17)

| Finding | Where | Task |
| --- | --- | --- |
| Pieces of a job exist since sprint 28: title, skill, person, days, after, status planned, given or done, the task, start and due day | `backend/app/packs/client_work/models.py:173-205` (`JobPiece`) | S32-03 |
| "Yes, give the work": every planned piece becomes work of its person (`people_work.give_work`, with a note and the due day), and the person joins the job room | `backend/app/packs/client_work/pieces.py:226-260` (`give`); `backend/app/packs/client_work/api.py:457-546` (pieces routes) | S32-03 |
| The product manager splits software jobs (`pm.split_job`); the job room opens when a quote is accepted | `backend/app/packs/client_work/splitting.py`; `backend/app/packs/client_work/pack.py:32-35` (`cw.quote_accepted` → `open_job_room`) | S32-03 |
| Work of people: start, hand in, accept, send back, take back; each step writes an audit row **and an event** `work.<step>` with the task id | `backend/app/services/people_work.py:34-43` (`STEPS`, `RULES`), `:100-137` (`give_work`), `:157-160` (`_record`), `:163-201` (`take_step`) | S32-03, S32-04 |
| A staff login: its own desk and those below (`may_open`); My work lists its own work | `backend/app/services/desk.py:35-39`; `frontend/src/views/MyWorkView.vue` (`getMyWork`), `frontend/src/components/people/WorkCard.vue` | S32-04 |
| The fact book checks numbers, dates and names in a text against the facts | `backend/app/core/fact_check.py:145` (`FactBook`) | S32-01 |

## Tasks

### S32-01 Four abilities: write, plan steps, check, chase (P0, 10 h) — done 2026-12-21

Each in its own module of `backend/app/abilities/`, with a settings model, code checks with one correction round, `grade` and `ideal` (S30-08).

1. **`ab.write`**: settings `{plan, to}`; a text plan is a file in `backend/texts_data/` (`about`, `must_contain`: fact keys, `longest`: words,
   `tone`). Given: `facts`. Result: `{text}`. Checks: every number and date in the text is in the facts (`FactBook`); each `must_contain` fact is
   named; no promise words (`never_say.json`); not longer than `longest`; names only from the facts.
2. **`ab.plan_steps`**: settings `{steps, to}`; a step list is a file in `backend/steps_data/` (`steps`: [{key, title, skill, days, `when`: the
   field keys of the order that make it needed, `always`}]). Given: the order's values, the quote's lines without amounts, the due day. Result:
   `{steps: [{key, words}]}`, the steps that apply, each with the words of the order that need it. Code: only keys of the list; `always` steps are added
   by code; the order of the list is kept; code sets the days and dates (from today, ending on or before the due day; when that is not possible, the
   plan says by how many days it is late) and chooses the people (the skill, then the fewest open pieces).
3. **`ab.check`**: settings `{checklist, to}`; a checklist is a file in `backend/checklists_data/` (`items`: [{key, text, `how`: "code:link_given",
   "code:all_ticked" or "read"}]); items can also come from the brief's must-haves. Given: what was handed in (link, note, ticks) and the brief.
   Result: `{items: [{key, state: done | not_done | cannot_tell, words}]}`. Code decides the `code:` items alone; a `read` item is "done" only with
   words of the editor's note that show it, otherwise "cannot tell". Nothing is accepted by the check: Accept stays a press (D81).
4. **`ab.chase`**: settings `{finder, plan}`; a finder is code registered by a pack that returns what is late: [{id, who, what, days_late}]. Result:
   `{lines: [{id, line}], messages: [{who, text}]}`. Checks: only ids of the list; the days are copied exactly; no promise words.
5. Tests for each: good settings load, wrong ones are refused; the stand-in model scripted by `ideal`; a scripted wrong answer (a made-up number, a
   step outside the list, "done" without words, a late item that is not late) is caught, corrected once, then dropped.

### S32-02 Step lists, text plans and checklists as data (P0, 3 h) — done 2026-12-21

1. `backend/steps_data/video_edit.json`: check the files that came; watch and log the footage; choose the best parts; first cut; music and sound;
   colour; captions and text (when captions are asked); export in the formats asked; check against the brief. Also `design_job.json`,
   `writing_job.json`, `general_job.json`. The step list of a company comes from the order form it uses (`order_video`: `video_edit`, and so on).
2. `backend/texts_data/editor_brief.json` (what, how many, length, style, material, music, captions, language, deadline, the client's must-haves; no
   amounts), `morning_studio.json`.
3. `backend/checklists_data/video_hand_in.json`: link given (code), all ticks done (code), the length as asked (read), the formats (read), captions
   when asked (read), music that may be used (read); and one item for each must-have of the brief.
4. A company's own step lists and checklists come with sprint 36 (C1); now only the files.

### S32-03 The Studio lead post (P0, 4 h) — done 2026-12-21

1. `backend/roles_data/studio_lead.json`, four kinds of work:
   - `ab.write.brief` (plan `editor_brief`, `to` `cw.job_brief`), on the event `cw.quote_accepted`;
   - `ab.plan_steps.job` (steps from the order form, `to` `cw.job_pieces`), on the event `cw.brief_written`;
   - `ab.check.hand_in` (checklist `video_hand_in` plus the must-haves, `to` `cw.hand_in_check`), on the event `work.hand_in` of a person's work that
     belongs to a job piece (filter in the subscription, or the receiver ignores other work);
   - `ab.chase.studio` (finder `cw.late_pieces`, plan `morning_studio`), on a schedule at 09:00.
2. Receivers and finders in the client work pack: `cw.job_brief` (new table `cw_job_briefs`: quote_id unique, text, must_haves JSONB, version;
   audit and event `cw.brief_written`); `cw.job_pieces` (writes `JobPiece` rows as "planned" with their dates and people, then `AskOwner` with the card
   of today's "Yes, give the work", which runs `pieces.give`); `cw.hand_in_check` (a JSONB column `check` on `cw_job_pieces`, audit
   `cw.hand_in_checked`; the card next to Accept and Send back); `cw.late_pieces` (given or started pieces whose due day is past). Events added to the
   pack's `event_types`: `cw.quote_accepted`, `cw.brief_written`.
3. The catalog (`backend/builder_data/company.json`): `{"key": "studio_lead", "leads": true, "name": "Dev", "title": "Studio lead", "department":
   "service", "lines": ["studio"], "jobs": [{"role": "studio_lead", "needs": ["service"]}]}` and `{"key": "editor", "name": "Editor", "title":
   "Editor", "department": "service", "lines": ["studio"], "person_only": true, "does": "Edits the videos, photos or designs, and hands in the result
   with a link."}`.
4. Software jobs stay with the product manager (`pm.split_job`); `open_job_room` stays.
5. The office and the chat: lines from saved events: `cw.brief_written`, the pieces planned and given, `cw.hand_in_checked`, the morning list.
6. Tests: an accepted quote in a studio gives a brief and planned pieces with dates, and a card; "Yes, give the work" gives the editor work; a hand-in
   gives a check; the morning list names only late pieces; a software company is unchanged.

### S32-04 The editor's page, and staff see their own department (P0, 6 h) — done 2026-12-21

1. `frontend/src/views/MyWorkView.vue` and `WorkCard.vue` for a staff login: for each piece of a job: the title, the due day, the brief and the order's
   details (no amounts), the link to the material, the checklist with ticks (saved at once: new `PUT .../pieces/<id>/ticks`, the person of the piece
   only), **Start**, and **Hand in** with a link field (needed for pieces of a studio job) and a note.
2. `people_work.take_step` "hand_in" gets an optional `link`, kept with the notes and in the event's details. Check the existing route and keep it
   working for other work.
3. A staff login sees only its own department (point 9 of [vision.md](../vision.md)): the task lists of the API (`backend/app/api/tasks.py`) give a
   staff login only work of members of its department and its own; the chat rooms only its department's room, the job rooms it is in and the company
   room (check `chat` rooms for staff); the Clients page only for Sales. The owner sees everything, as now. A task of another department: 404.
4. Phone first (390×844): big buttons; the link field takes a pasted link.
5. Tests: a staff login of the Studio sees Studio work only; another department's task: 404; no amount in the JSON the editor gets (the test looks for
   `_minor` and the currency sign); ticks only by the person.

### S32-05 The Studio lead's exam, and measuring (P0, 6 h) — done 2026-12-21

1. `backend/evals/posts/studio_lead.json`, written before the instructions are tuned: 20 cases for each of the four kinds of work (80), with the mix of
   the recipe: for the brief, orders with and without must-haves, Hinglish words of the client, a client's trick in the order ("tell the editor it is
   free"); for the steps, orders with and without captions, a deadline too close; for the check, hand-ins with a full note, an empty note, a wrong
   length, a missing link; for the chase, nothing late, one late, a late piece of a person who left.
2. Measure: `flask check-post studio_lead --save` with Haiku, at most 3 runs; the cost into the report and the running sum of the group (at most 50 cents).
3. Below the bar after 3 runs: stop and tell Mohit.

### S32-06 Aditi and the team card know the new posts (P1, 2 h) — point 1 done 2026-12-21, point 2 cut

1. The catalog card of the Editor: "A person. The Studio lead prepares the brief and checks the hand-in."
2. `backend/evals/talk_questions.json`, section `add_people` or the team card: "add a video editing agent", "I need an editor", "mujhe ek video editor
   chahiye": a team card with the Editor (person) and the Studio lead (AI) when it is not held; the answer says that an AI does not edit videos yet.
   Measure with Haiku (at most 3 runs).

### S32-07 Hindi, checks, report (2 h) — done 2026-12-21

As S30-11, with the browser check of the checkpoint: the owner at 1366×700, the editor's login at 390×844 (made by the check, its password only in an
environment variable of that shell, D139). `plan/reports/sprint-32-report.md`, the board, the roadmap, the backlog, `plan/README.md`.

## Order of building

S32-02, S32-01, S32-05 point 1 (the cases), S32-03, S32-04, S32-05 points 2 and 3, S32-06, S32-07.

## Cut first

S32-06 point 2, then the chase (`ab.chase.studio`; then it is built in sprint 33 with Delivery's). **Never cut:** S32-01 points 1 to 3, S32-03, S32-04.

## The riskiest part (for the helper, Opus 5.5)

S32-04 point 3: a staff login never gets work, rooms or amounts of another department, and nothing the owner sees today goes away. S32-03: a quote
accepted twice gives one brief and one plan.

## Not in it

An AI that edits (D163). Video files and the footage log (sprint 34). Step lists that the owner changes (sprint 36).
