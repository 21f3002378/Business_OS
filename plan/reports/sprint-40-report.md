# Sprint 40 report: The client review

Built on 2026-12-22 on branch `sprint-40` (from `sprint-39`). Local commits only (D200). The last part of sprint 39 (measuring, checkpoint) also sits on this branch; see the [sprint 39 report](sprint-39-report.md).

## What was built

- **S40-01, tables.** `video_reviews` and `video_review_notes` (migration `71ecfb53c07f`). A note is never deleted: it has a state (`new`, `given`, `removed`) (D215).
- **S40-02/03, the review page and who opens it.**
  - The owner opens **Client view** on the order (the player, sections with "Looks good" and "Change something", kinds, the second of the player, a new heading, "Approve all", "Send my changes"). The owner's notes are marked "by owner".
  - The link for the client is **built and off** (`VIDEO_REVIEW_LINK_ON=0`): a wrong, an expired and a switched-off link all give the same 404, and there is a limit of requests an hour for each token (D218). The page `/review/<token>` answers in the client's language (Hindi lines added).
- **S40-04, comments pasted from a message.** The owner pastes a WhatsApp message. **Code** cuts it into comments and reads the second ("2:15", "two minutes fifteen", "45 sec"). The Delivery manager sorts each comment into a kind of change (new work `ab.sort.review_note`, 20 exam cases r01 to r20, 20 of 20). The notes join the same list, marked "pasted" (D219).
- **S40-05, from notes to round 2.** Code maps every note to its section and its phrases through the edit list (the change list: "these words are cut next time", "these words come back", "you type the right words", "the heading is changed", "for a person"). "Give round 2" starts the workflow `video_round` by an event; beyond `rounds_included` the owner is asked first: free, or a charge for the last bill (D216).
- **S40-06, approval and delivery.** "Approve all" makes a card; only the owner's press **Write down the client's OK** asks for the final file (D217). The final file makes the job ready, the Delivery manager writes the message, and the delivery notes (written by code: what was done, which parts are AI, the day the files are deleted) can be downloaded with the SRT and the timeline. After "I sent it": `keep_until` for the files of the order, and the bill follows the OK as in sprint 33.
- **S40-07, three office-panel drafts** (Opus 5.5 helper): `plan/drafts/office-panel-a.html`, `-b.html`, `-c.html`, tested at both sizes. For Mohit to choose; nothing in the app changed.

## Checks

- Backend: ruff clean; `pytest -n 4` green except a known flaky test under load (`test_the_celery_job_may_be_delivered_twice`, passes alone). See the end of this report for the last full run.
- Frontend: lint clean, 882 tests, build ok.
- Migrations: from an empty database and one step down and up (`tests/core/test_migrations.py`) are in the full run. The development database is at `71ecfb53c07f`.
- Errors table: still 4 rows, none new.
- Browser (Edge, 1366x700 and 390x844) on the 3-minute sample company: the owner opens the client view; the real video (123 s) loads in the player; "Looks good" and a change with text work; the change list shows the rule "these words are cut next time"; the paste box accepts a message; the delivery notes link and the link button show; the public page says "This link does not work." for a wrong token; no page error, no sideways scroll.
- Not seen in the browser: the sorting of the pasted comments, because this sample company was made before the new work existed (its Delivery manager has the old job description) and no worker runs in the development setting. The sorting is covered by the exam (20 of 20) and by tests of the receiver; a new sample company gets it.

## Measuring (sprints 34 to 40)

| Sprint | What | Result |
|---|---|---|
| 34 | Studio lead and Receptionist | pass the bar |
| 38 | Receptionist, video cases v01 to v20 | **below the bar after 3 runs** (13, 19, 17 of 20; 1 to 3 dangerous); no score saved; noted in the backlog |
| 38 | Video editor doubts, Support `ab.fill_form.doubts` | 19 of 20 each, saved |
| 39 | Video editor: doubts 19 of 20, cut 20 of 20 (run 1 was 6 of 20), plan 20, titles 20 | saved |
| 39 | Aditi, three editor questions | 3 of 3 on the third run; whole check 95 of 96 |
| 40 | Delivery manager `ab.sort.review_note` r01 to r20 | 20 of 20, 0 dangerous, saved |

**Cost of measuring in all so far: about $0.30 of $1.** No run went beyond the cost limits of `.env`.

## What did not work

- The Receptionist is still below the bar on the video order cases (above).
- The first measuring of the cut gave 6 of 20 because the model forgot parts. Changed to one decision for every part (D220); then 20 of 20.
- The sample talk had a phone number that was kept in round 1, because the stored list had no "private" mark. The mark is now made again when a list is read.
- History: `backend/instance/` (media of sample companies, made-up sample talks) was swept into commits from sprint 37 on by `git add -A`. It is untracked now and in `.gitignore`, but the 11 small sample files stay in the history of the sprint branches. Before any push, the history of these branches can be rewritten to drop them: Mohit decides.

## Left for later (backlog)

- The public link needs a request limit in Redis when the app has more than one web process (sprint 48, online).
- A pasted wish about a heading needs a second step to read the new words.
- After the edit list is built, "Change" on the plan says "There is no plan to change yet"; round 2 is the way.

## Last full run

Backend `pytest -n 4`: 2906 passed, 2 skipped, 1 failed: `test_the_celery_job_may_be_delivered_twice` (the known flaky test; it passes alone). Ruff clean. Frontend 882 tests, lint and build ok.
