# Sprint 40: The client review, then stop C

**Status:** planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D191, D200).
**Need:** must. **Size:** about 40 hours. Then **stop C**.
**Branch:** `sprint-40`, from `sprint-39` after its report is committed. Local commits only. **No push and no merge before Mohit's yes at stop C** (D200).
**Goal:** the client watches the cut section by section and can:
- say OK, or what to change, at the exact second;
- retype a heading.

After the owner's press the changes become round 2. The approved video goes out through the Delivery manager, and its files are deleted 7 days later.
**Checkpoint**, in the sample studio, on the sample cut of sprint 39:
1. The client view shows 4 sections.
2. Section 2 gets "Change something", with two comments at 01:12 and 01:40. Section 3's heading is retyped. **Send my changes** is pressed.
3. A change list appears, mapped to the phrases by time. The owner presses **Give round 2** (rounds of sprint 33).
4. Ishaan's new cut honours the list, and the new heading is in place. It is rendered and checked.
5. Review round 2: **Approve all**, then the owner presses **Write down the client's OK**.
6. The final render, and Sana's delivery message with the files. `keep_until` is set to 7 days later.
7. A round beyond the quote asks the owner first.

The same review also works from comments pasted from WhatsApp, and the page works on a phone (390x844). The three office-panel drafts are ready for stop C.

## What Mohit will see at the end

1. On the order: **Client view**. Open it with the client on a call, or alone, to see what the client will see:
   - the player;
   - "Next section";
   - for each section, **Looks good** or **Change something**;
   - **Comment here**, which takes the exact second;
   - chips: cut this, keep more, wrong word, sound, picture;
   - a field for a new heading;
   - at the end, **Approve all** or **Send my changes**.
2. Comments sent on WhatsApp ("at 2:15 please remove the part about price") can be pasted. They become the same list.
3. **The change list**: each change with its section and second. Then **Give round 2**, or the card for a round beyond the quote. Headings are changed by code, with no AI.
4. When everything is approved: **Write down the client's OK** → the final file → Sana's message with the files:
   - video and subtitles;
   - the timeline;
   - delivery notes (what was done, any AI parts, the day the files are deleted).

   You send it and press "I sent it". The last bill follows, as in sprint 33.
5. In `plan/drafts/`: three drafts of the office's catalog panel and chart. You choose one at stop C (D170).
6. `plan/reports/stop-c-try.md`: what to try in at most 45 minutes.

## What was checked in the code (2026-12-21)

| Finding | Where | Task |
| --- | --- | --- |
| Rounds of changes, `rounds_included`, the card free or charge, "Give round N" | sprint 33: `app/packs/client_work/deliveries.py` (`give_round`, `charge_round`), `cw_quotes.rounds_included` | S40-05 |
| Sorting a client's message (`ab.sort`) and filling fields from it (`ab.fill_form`) | sprint 33, sprint 30 | S40-04 |
| The delivery message and "I sent it" | `deliveries.py`, `catalog/texts/delivery_message.json` | S40-06 |
| A public page switched off until online, with limits (D162) | sprint 31 (S31-08 was not built) | S40-03 |
| Files keep a `keep_until` date | sprint 37 | S40-06 |

## Tasks

### S40-01 Tables (P0, 2 h) — done 2026-12-22

Additive migration, owned by the video pack:
- `video_reviews`: cut, round, state (open, sent, answered, approved), token hash, link_expires_on, opened_on, answered_on.
- `video_review_notes`:
  - review, section, at_second;
  - kind: cut_this, keep_more, words_wrong, sound, picture, heading, other;
  - text, heading_new;
  - by: client or owner;
  - source: page or pasted;
  - state;
  - `data_origin`.

### S40-02 The review page (P0, 8 h) — done 2026-12-22

1. One player that streams with range requests (sprint 37). Sections on the side (title, length, state), and "Next section".
2. **For each section:**
   - **Looks good**;
   - **Change something**, which opens **Comment here** (the player's current second), the kind chips, a short text, and a field for the new heading.
3. **At the end:** **Approve all** (only when no section waits) or **Send my changes**.
4. Design and language:
   - calm design (D107): large, one main button;
   - the client's own language: English or Hindi from the order (D148);
   - built for a phone first.
5. The client's words are only data. They never write anything down by themselves (D81).
6. Vitest tests. The browser check at 1366x700 and 390x844.

### S40-03 Who opens it (P0, 3 h) — done 2026-12-22

1. **Inside the app** for the owner: **Client view** on the order. The owner's notes are marked "by owner".
2. **A public link** for each review: a long random token, stored hashed, that expires (14 days, a setting). Limits: requests per hour, no uploads, and no data beyond this review.

   It is **built but switched off** until the app is online (D191, like D162). A setting switches it on locally for a test. The check tries it once, switched on, then switches it off.
3. Tests:
   - the token gives access to this review only;
   - an expired token is refused;
   - the link is switched off by default;
   - the limits hold.

### S40-04 Comments pasted from a message (P1, 4 h) — built 2026-12-22; measuring waits for the daily call limit

The client's message on WhatsApp, pasted by the owner on the order, goes through two steps:
1. `ab.sort`: is it changes, OK, or a question for Support?
2. `ab.fill_form` over a small note form: the time (spoken forms such as "2:15" or "two minutes fifteen", read by code where possible), the kind and the text.

The notes join the same list, marked "pasted". Add 20 exam cases (sample words, some Hinglish) in `backend/evals/posts/delivery_manager.json`, a new kind of work `review_notes`. Measure, at most 3 runs.

### S40-05 From notes to round 2 (P0, 6 h) — done 2026-12-22

1. **Code maps each note** to its section and phrases through the edit list: the phrase under the second, plus the phrase around it for "cut this". The change list:
   - **cut**: the phrases become must-cut;
   - **keep more**: the neighbouring cut phrases are offered as must-keep;
   - **words wrong**: the caption words are listed for the owner to correct by typing. No AI changes words;
   - **heading**: the new section title, applied by code;
   - **sound** and **picture**: free notes for Dev, or for a person.
2. The owner sees the change list and presses **Give round 2**. This uses sprint 33's rounds: within `rounds_included` it is given at once; beyond, the card free or charge comes first.
3. Round 2 of the workflow: `video.cut` with the change list as must rules → render preview → check → review round 2. Steps marked `only_once` are not repeated.
4. Tests:
   - a second maps to the right phrase;
   - each kind of note becomes the right rule;
   - a heading is changed without a model call;
   - round 3 of 2 asks first.

### S40-06 Approval and delivery (P0, 4 h) — done 2026-12-22

1. **Approve all** on the review → a card for the owner: **Write down the client's OK** (D81).
2. The press makes the final render if not done yet, then the job is ready (`cw.job_ready`, sprint 33). Sana's delivery message comes with the files:
   - the final MP4;
   - the SRT;
   - the timeline;
   - `delivery-notes.txt`, written by code from data: what was done (the sections), which parts are AI (none in talking-head, except captions), and the day the files are deleted.
3. The owner sends it and presses "I sent it". Then:
   - `keep_until` = today + `MEDIA_KEEP_DAYS` for every file of the order;
   - the client's OK → the last bill, as in sprint 33.
4. The workflow's last steps: wait `video.review_done` → final render → done.
5. Tests: no final without the owner's press; `keep_until` is set; the bill follows the OK as before.

### S40-07 Three office-panel drafts (P1, 4 h, Opus helper) — done 2026-12-22 (three drafts in plan/drafts)

D170 and D172. Three clickable HTML drafts in `plan/drafts/office-panel-a.html`, `-b.html` and `-c.html`, with no build step. They show the office with:
- a catalog panel on the left: teams and posts, with search;
- drag a team or a post onto a room → its card opens (what it does, AI or person, its scores, credits a month), and **Add** is a press (D81);
- the chart of who leads whom, with zoom.

The three differ in how the panel and the chart sit:
- **A** has the panel always open;
- **B** opens the panel from a button, with the chart as a tab;
- **C** has the chart as the main view, with the panel inside it.

Groww-like and calm (D107), with sample names only. Mohit chooses at stop C; sprint 45 builds his choice.

### S40-08 Checks, report and stop C (P0, 4 h) — done 2026-12-22 (stop C next)

1. All checks as in S34-12. The browser check of the whole video chain in the sample studio: message → brief → files → doubts → plan → cut → review → round 2 → approve → delivery → bill.
2. The measuring results of sprints 34 to 40 in one table, with the cost against $1.
3. `plan/reports/sprint-40-report.md`.
4. `plan/reports/stop-c-try.md` for Mohit, at most 45 minutes, step by step:
   - restart the backend, the worker and the media worker;
   - make or open his own video company. It is real, so the AI question gets his own yes first (D68);
   - one of his own talking-head videos, 5 to 30 minutes, added with `flask media-add` or the Files section;
   - the brief, the doubts, the plan, the cut, the client view, round 2, the final file;
   - open the timeline in Resolve or Premiere, if he has one;
   - open the three drafts and choose one.
5. Then **stop** (see the prompt): three lines, the try list, the cost, and the question about the push and the merge.
