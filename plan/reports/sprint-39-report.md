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
