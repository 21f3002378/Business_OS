# Sprint 37 report: The media desk

Built on 2026-12-21 on branch `sprint-37` (from `sprint-36`). Local commits only (D200). Guide: [docs/media-machines.md](../../docs/media-machines.md).

## What was built

- **S37-01, storage.** `MediaFile` (migration `1204686b8e5d`), limits in config, a daily clean-up that warns, then deletes after 7 days; own folder `backend/instance/media`.
- **S37-02, upload.** Files go up in parts of 8 MB and can resume; the order card has a "Files" panel; `flask media-add` for the command line.
- **S37-03, the media queue.** Own queue `media` and own task name, four-hour limit. The normal worker never takes it.
- **S37-04, machines.** A media worker says every minute what it can do. The Machines page (Control) shows it. A job whose machine is not seen for 3 minutes waits with a sentence and is tried again by the tick.
- **S37-05, jobs.** `media.probe`, `proxy`, `audio`, `pauses`, `shots`, `pictures`. Settings are data (`catalog/video/settings.json`).
- **S37-06, words.** faster-whisper on this laptop (ElevenLabs Scribe built from the official reference, never called; needs a key and the owner's yes).
- **S37-07, phrases.** Numbered phrases with times; a repeated take is marked `repeat of`; private things (phone, mail, UPI, card, spoken digits) are marked and hidden in the short form.
- **S37-08, the workflow.** `media_prepare`: the steps run only for the files they fit (for example words only for speech).
- **S37-09, packages.** Extra `media` in `pyproject.toml`, `THIRD_PARTY_NOTICES.md`, CI installs ffmpeg.
- **S37-10, sample.** `scripts/samples/make_talking_sample.py` makes a 194-second made-up talk with planted faults, into the scratch folder only.

## The checkpoint, on this laptop

Media worker `-P solo -Q media -c 1`, started and stopped by me. The `media_prepare` workflow ran on the made-up talk (194 s) and a made-up music file (60 s) in the sample studio.

| Job | Time |
| --- | --- |
| probe | 1.4 s |
| proxy (talk only) | 1.9 s |
| audio | 19 s |
| pauses | 29 s |
| pictures | 30 s |
| words (faster-whisper `small`, CPU, first run includes the model download of about 0.5 GB) | 52 s |
| phrases | under 1 s |

- The machine says it can: read files, render, words (small), shots, pictures, reframe. It cannot yet: words (large, needs a 6 GB NVIDIA card), voice copy, speakers with fixes. The Machines page says so in plain words, at 1366x700 and 390x844.
- The words came out right on the planted faults: the repeated take (three phrases) is marked `repeat of`, the false start and "is it recording" are there; the three long pauses were found.
- **One fault found by the real run:** the speech engine wrote the phone number as `98765 -43210` (a space and a dash), and the private pattern missed it. Test first (it failed), then the pattern was widened; it now passes.
- **A second finding:** `av` 19 does not work with faster-whisper 1.2.1 (`metadata_errors`). The extra pins `av` to 14 or 15 (backlog line to unpin later).
- No engine needed its own Python subprocess (D185): faster-whisper runs in the worker process.
- Browser: the upload of a 10 MB file went as two parts plus finish and showed in the list, with no page error, on both sizes.

## Checks

- Backend: `ruff check` and `ruff format --check` clean. `pytest -n 4`: first full run 2749 passed, 2 failed, 2 skipped. The two were mine: the guard test of deleting did not know the new route that takes back the owner's yes to ElevenLabs, and a test of "every step asks a fixed question" did not know steps without a post (jobs, waits). Both fixed and rerun green.
- Frontend: lint clean, 856 tests passed, build ok.
- Migrations: `tests/core/test_migrations.py` (empty database to head, one step down and up) passed in the full run; the dev database is at `5b0aa1a5b024`.
- Errors table: 4 rows before and after.
- CI: ffmpeg is installed there; media tests skip when ffmpeg is missing. I cannot see CI before push (D200).
- Measuring: no new post, so no Haiku run. Cost so far $0.040 of $1.

## Not done, honestly

- A panel for the owner's yes to ElevenLabs and for the credits it costs (routes and text exist). In the backlog.
- A card on the owner's screen for `media.deletion_soon`. In the backlog.
- Whisper `small` was run only on a computer-made voice, never on a real speaker. The accuracy on real speech is not known yet.
- `scenedetect` pulls in `opencv-python`; only the headless build stays installed.
