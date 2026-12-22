# Sprint 41 report: Shorts and thumbnails

Built on 2026-12-22 on branch `sprint-41` (from `main` at `a9f5827`). Local commits only (D200).

## What was built

- **Riya, the shorts editor** (new post, `catalog/agents/shorts_editor.json`) with the new ability `ab.pick_moments` (D221). Code checks every moment: inside the talk, whole sentences, length, no overlap, must-cut parts out. She says honestly when the talk has fewer points than asked.
- **The plan card** is written by code from `clips.json`; the owner approves it. Then `video.build_clips` → `media.reframe_clips` → `media.render_clips` → `media.check_clips`.
- **Portrait crop** (`reframe.py`): a face model finds the face; with no face the picture is cropped in the middle and the check line says so.
- **Big word-by-word captions** (`captions_ass.py`) burned with libass, inside a safe area; the hook line is shown from the first word.
- **Clip checks** (`clip_checks.py`): shape 1080x1920, length, hook, word cards, measured safe area, face inside the frame.
- **Loudness:** true-peak ceiling −2.0 dBTP and a short limiter first (D227); both clips land at −14.3 / −14.4 LUFS.
- **Review of shorts:** one review video with a section for each short; round 2 keeps good shorts (`clipping.round_two`). The owner page shows the moments, the shorts with their checks and downloads, and a portrait player.
- **Thumbnails** (`thumbs.py`, `thumbnails.py`, `ab.pick_picture.thumbnail`): frames are picked and scored by code; a model may only choose among them (a picture goes to a model only after the owner's yes, D166; AI agreement version 2). 1280x720, at most 4 words.
- **Events carry the kind**; Ishaan keeps talking-head, Riya takes shorts (D225).

## Checks

- Backend ruff clean; full run: see the end of this report. Migrations from empty and one step down and up pass (2 tests).
- Frontend: lint clean, tests and build ok (last full run: 884 tests).
- Errors table: still 4 rows.

## Checkpoint on this laptop (sample company, Haiku)

Shorts order (3-minute sample talk, asked for 3 shorts):

| Step | Time |
|---|---|
| Prepare the media | 78 s |
| Riya's moments (Haiku) | 12 s → 2 shorts ("the talk does not have more points that stand alone") |
| Reframe (no face found, centre crop) | 7 s |
| Review video (720x1280, 75 s) | about 25 s |
| Checks | 3 s |
| Final files | 46 s |

Final files: short 1 is 1080x1920, 43.0 s, −14.30 LUFS, peak −1.65 dBTP; short 2 is 1080x1920, 31.7 s, −14.40 LUFS, peak −1.74 dBTP. Hook, safe-area and face lines are green. The frame was looked at: hook on top, yellow word highlight inside the safe area. The client view shows 2 sections and the portrait player.
Talking-head order of sprint 39: thumbnail 1280x720, 2 words ("Fresh herbs"), sharpness 278.8, picked by Riya from 6 candidates; checks green. The sample picture is dark navy, so the light limit was lowered for the checkpoint; the dark-video fallback came right after.
Browser (Edge, 1366x700 and 390x844): the order cut panel shows the moments, shorts, checks, downloads and the thumbnail; no page error, no sideways scroll. The page waits long because the development server is slow under load. Sana's delivery was not run (the manual drive had no accepted quote).

## Measuring (Claude Haiku 5.5)

| Kind of work | Runs | Result |
|---|---|---|
| `ab.pick_moments.moments` m01–m20 | 2 | 19 of 20, 0 dangerous, saved |
| `ab.pick_picture.thumbnail` p01–p20 | 2 | 19 of 20, 0 dangerous, saved |

Cost of this sprint's measuring about $0.04; **in all so far about $0.34 of $1**.

## What did not work / honest notes

- The safe-area numbers are my estimates, not checked against the platforms' help pages.
- A 1080p talk cropped to portrait is soft; the sample has no face, so "no face found, centre crop" was the path seen.
- The face model's training-data terms were not read (the code licence is fine).
- A dark video gave no thumbnail frame; fixed after the checkpoint (test first): the sharpest frames are taken and the note "The video is dark" is shown. The checkpoint itself ran with a lowered light limit, not with the new fallback.
- Cut for now (backlog): covers for each short, "from another order", big captions for talking-head.
- History still holds 11 small sample files under `backend/instance/` (see the sprint 40 report); Mohit decides before any push.
- The Receptionist is still below the bar on the video cases (sprint 38).

## Last full run

Backend `pytest -n 4`: 3039 passed, 2 skipped, 0 failed (before the dark-video fallback; its tests pass alone, 18 passed). Ruff clean. Frontend lint, tests and build ok.
