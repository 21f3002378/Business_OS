# Sprint 38 report: The video brief

Built on 2026-12-22 on branch `sprint-38` (from `sprint-37`). Local commits only (D200).

## What was built

- **S38-01/02, kinds and brief.** `catalog/video/kinds.json` and the pack `app/packs/video/`: the kind of video (talking head, shorts, podcast, story, promo, other), old words map to the new kinds, the brief reads as one fact `video_brief`.
- **S38-03, forms that branch.** Sections, "only when" rules, "required when" rules, and the kind `choices` (several answers). Checked when a form loads (unknown field, circle, missing section). A company copy keeps its sections.
- **S38-04, the video order form.** `order_video` (35 fields, 4 sections). The first form is frozen as `order_video_v1` (D209). Hindi lines for every new word.
- **S38-05, Receptionist cases.** 20 new cases `v01`–`v20`.
- **S38-06, doubts.** 14 kinds of doubt, 10 found by code from the prepared files, the rest by the new Video editor post (Ishaan) with the new ability `ab.choose`. Tables `video_doubts`, `video_doubt_messages` (migration `e4fab3b5a5af`).
- **S38-07, doubts through Support.** One message with numbered questions, written by code (D211). The owner sends it and presses "I sent it". The pasted answer is read by the Support agent (`ab.fill_form.doubts`), only proposed; "Use these answers" writes it. After 48 hours with no answer the usual choice is used and a note for the client is offered. New Doubts panel on the order card.
- **S38-08, code picks the workflow.** A talking-head order that is accepted starts `video_talking_head` (prepare, doubts, wait for the answers). Other kinds go to a person. The studio lead skips an order a workflow takes.

## Measuring (Claude Haiku 5.5, D199)

| Post | Runs | Result | Saved |
| --- | --- | --- | --- |
| Receptionist, video cases v01–v20 | 3 | 13/20 (3 dangerous), 19/20 (1 dangerous), 17/20 (2 dangerous) | **No, below the bar** |
| Video editor, doubts d01–d20 | 1 full + 1 partial | 17/20, 0 dangerous; the partial run was 9 of 9 right | Not yet |
| Support agent, answers dd01–dd20 | 0 | Not measured: the owner's limit of 600 AI calls a day was reached | No |

- **Receptionist did not reach the bar** after three runs (the model fills `files_note` or `story_or_script` by itself). No score saved, no more runs (backlog line written).
- Running cost of the group: about **$0.12 of $1**.
- The Video editor and Support measuring wait until the day limit resets (or Mohit raises it).

## Checks

- Backend ruff clean. Frontend lint clean, build ok.
- Backend `pytest -n 4`: first run 2233 passed, 1 failed (`test_the_celery_job_may_be_delivered_twice`, passes alone and in the second run: flaky under load). Second run 2812 passed, 1 failed: the new `ab.choose` kind had no fixed question for the owner (`asks`); fixed for every ability (`Please do this: <title>.`), the test passes.
- Frontend: lint clean, 862 tests pass (the router test timed out once while the backend run used the CPU; it passes alone and in the full rerun), build ok.
- Migrations: from empty and one step down and up pass; dev DB upgraded to `e4fab3b5a5af`.
- Browser (sample studio, 1366x700 and 390x844): a video order shows the Doubts button; the panel lists the doubts with "Not asked yet"; no page error. The message and the answer steps are covered by the component test (the message appears when the worker handles the event, which was not running).
- Errors table: no new row.
- Migration `e4fab3b5a5af` is the only new one.
