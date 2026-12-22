# Sprint 39 report: The AI editor, talking-head videos

Built on 2026-12-22 on branch `sprint-39` (from `sprint-38`). Local commits only (D200).

## What was built

- **S39-01/02, `ab.pick_parts` and the rules.** A new ability chooses which numbered parts of a talk stay and which go (a reason for every cut), and groups what stays into sections with titles. Code checks every id, the order, the sections, the must rules, private parts, and adds up the length itself (D213). The rules are data: `catalog/video/rules/talking_head.json`.
- **S39-03, Ishaan's three kinds of work.** `ab.pick_parts.cut`, `ab.write.plan`, `ab.write.titles` and the service that moves a cut from planned to approved to cut (D214). Text plans can now have a sentence count and a fixed layout. 60 new exam cases (20 for each kind).
- **S39-04, the edit list.** Ranges on word bounds with pads, merging, pauses shortened to the pace, 30 ms fades, sections, caption lines, zoom, colour, music, name line, loudness. SRT. Table `video_cuts` (migration `db3654a068db`).
- **S39-05/06, render and checks** (Opus helper). `media.render` (pieces, ducked music, two-pass loudness, fonts checked first) and `media.check` (ten lines, all by code).
- **S39-07, the timeline.** An OTIO file (`opentimelineio`, Apache 2.0) and an EDL, for DaVinci Resolve or Premiere.
- **S39-08, the workflow, version 2.** Doubts, answers, the cut, Approve, build, preview, check, the final press, final. The plan, the titles and a new choice after a change start from events.
- **S39-09, the order page.** "The cut" panel: the plan card (Approve, Change), the player, sections, checks, downloads, title and words, and "Make the final file".
- **S39-10, Aditi.** Three talk questions and a grader for the team card.

## Checks so far

- Backend: ruff clean, `pytest -n 4`: 2871 passed, 2 skipped. Frontend: lint clean, 867 tests pass.
- Browser (1366x700 and 390x844): the plan card shows with Approve and Change; no page error, no sideways scroll.

## Measuring (Claude Haiku 5.5, 2026-12-22)

The daily limit of AI calls came back on 2026-12-22 (UTC day). Measuring was done on the owner's wallet with the bonus of calls that the control room already has for this (D75); the cost limits were not changed.

| Kind of work | Run | Result | Note |
|---|---|---|---|
| Video editor, doubts (`ab.choose.doubts`) | 1, 2 | 20 of 20, 19 of 20, 0 dangerous | saved: 19 of 20 |
| Video editor, cut (`ab.pick_parts.cut`) | 1 | **6 of 20**, 0 dangerous | the model left parts out of both lists ("Neither kept nor cut") |
| | 2 | **20 of 20**, 0 dangerous | after the change below; saved |
| Video editor, plan, titles | 1, 2 | 20 of 20 each, 0 dangerous | saved |
| Support, `ab.fill_form.doubts` (dd01 to dd20) | 1 | 19 of 20, 0 dangerous | saved; the miss is dd06 (one field left empty) |
| Support, sort and answer | 1 | 20 of 20 and 19 of 20 | saved |
| Delivery manager, sort of a comment about a video (`ab.sort.review_note`, r01 to r20, sprint 40) | 1 | 20 of 20, 0 dangerous | saved |
| Aditi, the three editor questions | 1 | 0 of 3 | she took the question for a list of people |
| | 2 | 2 of 3 | router words changed |
| | 3 | 3 of 3, whole section 13 of 13; whole check 95 of 96 | the miss is `jobs_firm` (Hindi), not touched by this work |

What changed between runs (only instructions, never the cases): for the cut, the answer is now **one decision for every part** (`decisions`: id, keep or cut, reason) and code makes the two lists from it, so a part cannot be forgotten (`from_decisions`). For Aditi, the router now says that "an AI agent for a kind of work" and "an editor" are `plan_team` (posts), and the team reader chooses the video editing post for "an editor".

**Cost of measuring so far: about $0.35 of $1** (this stretch about $0.23).

## The checkpoint (S39-11): the 3-minute sample

Sample talk of 194 s with eight planted problems (`expected.json`). Brief: talking head, "one to three minutes", normal pace. Ishaan (Haiku 5.5) chose the parts, code built the edit list, the machine rendered and checked it, on this laptop.

| Planted problem | What happened |
|---|---|
| "Is it recording? Okay." | cut (the word "Okay." stayed, one short part) |
| False start and "let me start again" | both cut |
| Said twice, wrong take (78 s) | cut as a retake; the right take (89 s) stayed |
| Three long pauses | shortened by the pace (code) |
| Phone number said aloud | **found a gap:** the stored phrase list of this sample had no "private" mark, so round 1 kept it. Fixed: the mark is now made again from the text whenever a list is read (`phrase_list`), with a test. Round 2 cut it with the reason "private" |

- Length: 194 s to 123.6 s (target about 2 min). 8 sections with titles, 25 captions.
- Time: choosing the parts 21 s (round 1), 37 s (round 2); plan and titles 12 s; edit list under 1 s; **preview render 35 s, check 1.6 s (all green), final render 60 s**.
- The plan text, titles (a title, chapters, three thumbnail texts) and the edit list were made from counted facts. Nothing was sent anywhere.
- Not done: a change of the plan after the edit list is built says "There is no plan to change yet" (a new round is the client review's round 2; wording noted in the backlog).

Note: the S39 commits of this stretch (scores, `from_decisions`, router words, the private-mark fix) sit on the branch `sprint-40`, because sprint 40 was already started from sprint 39; one merge takes both.
