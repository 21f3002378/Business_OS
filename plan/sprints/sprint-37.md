# Sprint 37: The media desk

**Status:** planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D185, D186, D187).
**Need:** must. **Size:** about 40 hours.
**Branch:** `sprint-37`, from `sprint-36` after its report is committed. Local commits only (D200).
**Goal:** the app takes a client's video files and turns them into data: length, format, loudness, words with times, pauses, numbered phrases, shots and pictures. This runs on this laptop or on a stronger machine. The app says plainly what each machine can and cannot do.
**Checkpoint:**
- On this laptop: a 3-minute sample talk is made by `scripts/samples/make_talking_sample.py`. It uses Windows speech and an ffmpeg picture, and has planted mistakes, a repeated take, long pauses and a spoken phone number.
- The sample is added to an order of the sample studio with `flask media-add`, and also uploaded once in parts on the page.
- The run shows the steps done: probe, proxy, audio, words (faster-whisper `small`), pauses, phrases, pictures.
- In the phrase list, the repeated take is marked `repeat of`, and the phone number is marked private.
- The Machines page shows this laptop:
  - **can:** cut and render, words (small), shots, pictures;
  - **cannot:** voice copy, with the reason and the fix.
- In CI, everything runs with tiny ffmpeg-made files and a fake transcriber. No model is downloaded there.

## What Mohit will see at the end

1. On an order: **Files**. Drop video, sound, music or a logo. You see the progress, even for big files, and you choose what each file is (main talk, extra shots, music, voice-over, logo).
2. After a short wait, for each file: length, shape, sound level, and the words with times. You can open the phrases with their marks.
3. **Machines** (Control): this laptop and any other media machine, when it was last seen, what it can do, and what it cannot do with the fix.
4. For very big files on the same machine: `flask media-add ORDER FILE...` (Mohit runs it, or the chat does in a check).

## What was checked in the code (2026-12-21)

| Finding | Where | Task |
| --- | --- | --- |
| Celery is configured from `app.config["CELERY"]`; there is already a `background` queue for the tick, and the beat schedule lives there | `app/config.py:229-230`, `app/worker/__init__.py:19-23` | S37-03 |
| Files of a company are kept in the database and only their text is read (D145); videos cannot live there | `app/services/files.py` | S37-01 |
| The run of sprint 36 can do job steps on a queue | `app/engine/workflows.py`, `app/engine/tools/jobs.py` (sprint 36) | S37-08 |
| The engine never imports a pack | `app/engine/packs.py` docstring | all |

## Rules for this sprint

- **Words (D194).** Code in `app/engine/tools/media/` uses technical words of media: video, audio, frame, subtitle, caption, clip, stream. The words a client reads stay in data: reel, shorts, podcast, footage, the names of kinds of video.
- **No real footage** goes into the repo, the tests or the reports. The sample is made by the script, kept in the scratchpad, and never committed.
- Transcribing on the laptop downloads the faster-whisper `small` model once. That is free, about 0.5 GB.
- **ElevenLabs** is built as a switch but **never called**: there is no key (D187). Tests use fakes.
- **A package that does not install on our Python** (3.13): run that engine as a subprocess with its own Python, set by `<ENGINE>_PYTHON` in `.env`. Write down which, and why. Never change the app's Python version for it.

## Tasks

### S37-01 Settings and the file store (P0, 4 h) — done 2026-12-21

1. Add to `.env.example`, with comments:

   | Key | Default |
   | --- | --- |
   | `MEDIA_DIR` | `instance/media` |
   | `MEDIA_MAX_FILE_MB` | 4096 |
   | `MEDIA_MAX_COMPANY_GB` | 20 |
   | `MEDIA_KEEP_DAYS` | 7 |
   | `MEDIA_MAX_DAYS_OPEN` | 60 |
   | `FFMPEG_PATH` | empty: found on PATH, else the `imageio-ffmpeg` binary in development |
   | `WHISPER_MODEL` | `auto` |
   | `WHISPER_PYTHON` | empty |
   | `ELEVENLABS_API_KEY` | empty |
   | `VOICE_ENGINE` | `auto` |
   | `VOICE_PYTHON` | empty |

2. Add the model `media_files`, generic so the engine does not know orders. Additive migration. Fields:
   - `company_id`;
   - `owner_type`, `owner_id`: what the file belongs to, for example an order;
   - `name`;
   - `role`: unknown, main, extra, music, voice, logo, other;
   - `size`, `sha256`;
   - `kind`: video, audio, picture;
   - `duration`;
   - `probe` (JSON);
   - `state`;
   - `keep_until`;
   - `created_at`, `data_origin`.
3. `app/engine/tools/media/store.py`:
   - paths are `MEDIA_DIR/<company>/<owner_type>/<owner_id>/<file id>.<ext>`;
   - a name is never trusted, and nothing is ever written outside `MEDIA_DIR`;
   - the limits are checked before an upload starts: the file and the company's total;
   - `delete_for(owner_type, owner_id)` deletes a thing's files.
4. Deletion, once a day:
   - files whose `keep_until` has passed (a pack sets it, for example 7 days after delivery, sprint 40);
   - files of things still open after `MEDIA_MAX_DAYS_OPEN`, with a card to the owner 7 days before;
   - orphans in the folder.

   Each deletion is audited.
5. Tests: a path cannot escape the folder, the limits hold, deletion follows `keep_until`.

Built: `media_files` (migration `1204686b8e5d`), `app/engine/tools/media/store.py`, a daily beat task `businessos.media_cleanup`. The "card to the owner 7 days before" is built as the event and audit row `media.deletion_soon`, and the file is deleted only a week after that warning; the card on a screen waits for the Files section (S37-02) and is in the backlog.

### S37-02 Upload in parts, and the command (P0, 5 h) — done 2026-12-21

1. The API (owner and studio staff with a login; the company is checked; the public page has no uploads, D162):
   - `POST /api/media/uploads` with name, size, owner and role;
   - `PUT .../parts/<n>` with at most 8 MB each;
   - `GET ...` returns the parts received, so an upload can resume;
   - `POST .../finish` checks the size and sha256, runs ffprobe, and makes the file row.

   A file ffprobe cannot read is refused with a sentence. The parts wait in `MEDIA_DIR/.uploads/`.
2. `GET /api/media/files/<id>` streams a file with range requests, so the player can jump. Only the company's own files are served.
3. `flask media-add OWNER_TYPE OWNER_ID FILE... [--role main]` copies local files in, with the same checks and limits.
4. The page: a **Files** section on the order:
   - drop files, with a progress bar for each;
   - resume after a broken connection;
   - choose the role of each file;
   - see length, shape and state.

   Calm design (D107), Hindi lines, at 1366x700 and 390x844.
5. Tests: resuming after a missing part, the checksum, the limits, a refused file, range requests.

### S37-03 The media queue and its worker (P0, 4 h, Opus helper) — done 2026-12-21

1. Add the Celery queue `media` (task routes). `app/worker/media_tasks.py` runs job parts of sprint 36 whose job has `queue="media"`.
2. The normal worker never takes media jobs. A media worker is started with `celery -A ... worker -Q media -c 1 -n media@%h`.
3. Write `docs/media-machines.md`: how to start a media worker on another, stronger machine that shares Postgres, Redis and the files. For now the files must be on the same machine or a shared folder; a store in the cloud comes with going online.
4. On this laptop, the chat starts one media worker for its checks and stops only what it started.

Built without the helper (it was a small change): the media task has its own name (`businessos.execute_media`, four-hour limit) so no other worker can take it; `_send` picks the name by the queue. Starting the worker for the checks is part of S37-11.

### S37-04 Machines (P0, 5 h) — done 2026-12-21

1. Add the model `media_machines` (name, last_seen, info JSON, `can` JSON). Additive migration.
2. Each media worker writes its row when it starts and every 60 seconds:
   - ffmpeg version;
   - CPU cores, RAM;
   - GPU name and memory (from `nvidia-smi`, if present);
   - free disk in `MEDIA_DIR`;
   - engines found: faster-whisper and the cached model sizes, the voice engine in-process or through `VOICE_PYTHON`, OpenCV;
   - the ElevenLabs key present yes or no. **Never the key itself.**
3. Code derives `can` from that: `probe`, `render`, `words:small`, `words:large`, `shots`, `pictures`, `reframe`, `voice_copy`, `speakers`.
4. A job with `needs` (sprint 36) is sent only when a machine seen in the last 3 minutes can do it. Otherwise the part waits with the reason in plain words (D185): "No media machine can make a voice copy: install the voice model, or add an ElevenLabs key." **Never skipped quietly.**
5. The **Machines** page (Control; the owner sees it, without secrets):
   - each machine, last seen, can and cannot;
   - for each "cannot", the fix: "pip install -e .[media]", "add a key", "a machine with an NVIDIA card makes this about ten times faster".

   Hindi lines.
6. Tests: what `can` is derived from the facts; a job waits without a machine and goes when one appears.

### S37-05 Probe and prepare (P0, 6 h) — done 2026-12-21

The jobs, registered with `register_job`, in `app/engine/tools/media/`:

| Job | Does | Needs |
| --- | --- | --- |
| `media.probe` | ffprobe JSON: duration, streams, fps (a variable frame rate is flagged), size, rotation, audio channels and rate; loudness with `ebur128` (integrated LUFS, true peak) | probe |
| `media.proxy` | 720p H.264 for previews and pictures; a hardware encoder when the machine has one | render |
| `media.audio` | 16 kHz mono WAV for the words | render |
| `media.pauses` | `silencedetect`, with the threshold and minimum length from `catalog/video/settings.json` | render |
| `media.shots` | PySceneDetect (content detector) on files with the role "extra": a shot list and one frame for each shot | shots |
| `media.pictures` | A filmstrip PNG of a range: 4 to 8 frames with their times, and a waveform strip under them (the idea of video-use's `timeline_view.py`, MIT, written by us with the notice) | pictures |

`catalog/video/settings.json` starts the folder `catalog/video/`:
- the pause threshold (−30 dB);
- the minimum pause (0.5 s);
- the pause that splits a phrase (0.5 s);
- the number of pictures;
- the proxy size.

Tests with tiny files made by ffmpeg in the test (lavfi: `testsrc2`, `sine`, `anullsrc` for silence): length, a found pause, a picture of the right size, the variable-frame-rate flag.

### S37-06 Words (P0, 6 h) — done 2026-12-21

1. The `Transcriber` interface: `transcribe(audio_path, language) -> words`. Each word has text, start, end, confidence and speaker.
   - **Fake**: reads a JSON fixture. Used by the tests.
   - **Whisper** (faster-whisper, MIT):
     - the model by machine: `small` on a CPU, `large-v3` on a GPU, or `WHISPER_MODEL`;
     - `word_timestamps=True`, with the VAD filter;
     - the language from the brief, else found automatically (hi, en);
     - in-process, or a subprocess through `WHISPER_PYTHON`.
   - **ElevenLabs Scribe**:
     - built from the official API docs, read online at build time;
     - word times, speakers, fillers kept;
     - **switched off without the key, never called in tests**;
     - minutes are counted for the company's credits.
2. Add `media_transcripts` (file, engine, model, language, words JSON, created_at). Additive migration.
3. **The owner's yes (D68, D187).** A real company's audio goes to ElevenLabs only after its owner's yes. The text of that yes gets one line naming ElevenLabs, shown only when the key is set. Words in `catalog/talk/`.
4. Tests: the fake; the switch off without the key; the yes is needed for ElevenLabs; the choice of model by machine.

### S37-07 The phrase list (P0, 5 h) — done 2026-12-21

1. `media.phrases` (the idea of video-use's `pack_transcripts.py`, MIT, written by us):
   - phrases split at pauses of 0.5 s or more, or at a change of speaker;
   - numbered P001, P002 and so on, across the files of the thing in the order of the roles;
   - each with file, start, end, text and speaker.
2. **Marks** on each phrase:
   - `pause_before` (seconds);
   - `repeat_of` (a likely retake: `difflib` ratio of at least 0.8 on the first 12 words against the three phrases before; no new dependency);
   - `unsure` (mean confidence under a setting);
   - `filler` (only when the engine keeps fillers);
   - `private`: phone numbers, e-mails, UPI ids and card-like numbers. The patterns are in `catalog/video/private_patterns.json`.
3. A compact text form for the model, one line a phrase:

   `P012 01:02.4–01:05.9 [repeat of P010] And today we talk about…`

4. Tests: splitting, numbering across two files, each mark, the compact form.

### S37-08 The steps in a workflow (P1, 2 h) — done 2026-12-21

1. Add `catalog/workflows/media_prepare.json`. Its steps, one set for each file: probe → proxy → audio → words → pauses → phrases → pictures, and shots for extra footage.
2. The video workflows of the next sprints start it as a `workflow` step with the subject `same`.
3. The run view shows progress for each file.
4. A test with fake jobs runs the whole workflow.

### S37-09 Dependencies and notices (P1, 2 h) — done 2026-12-21

1. Add the extra `media` to `pyproject.toml`:
   - `faster-whisper`;
   - `scenedetect`;
   - `opencv-python-headless`;
   - `imageio-ffmpeg` (development fallback only).

   Read each LICENSE before adding it (D193).
2. Write `THIRD_PARTY_NOTICES.md` (repo root): each package or copied idea, its link, licence, and what we took. Start with video-use (MIT, the methods named above).
3. CI: install ffmpeg (`sudo apt-get install -y ffmpeg`) and `pip install -e ".[dev,media]"` in the backend job. **No model is downloaded:** the Whisper tests are faked or marked and skipped in CI.

### S37-10 The sample talk (P1, 3 h) — done 2026-12-21

1. `scripts/samples/make_talking_sample.py OUTDIR` (Windows; uses `System.Speech` through PowerShell, and ffmpeg). It writes:
   - a 3-minute 1080p talk: a calm picture with a shape and the text "Sample speaker", and the speech;
   - a 60-second music file (soft chords from `sine`), shorter than the talk on purpose;
   - `expected.json`: which sentences are planted problems.
2. The planted problems:
   - a false start ("Today I will show you how… sorry, let me start again.");
   - a sentence said twice, the first time wrong;
   - three pauses of 3 to 5 seconds;
   - "is it recording? okay";
   - a sample phone number spoken (98765 43210).
3. The words are made up and live in the script's data file. **The output goes to the scratchpad, never into the repo.**
4. The same script makes the 2-person podcast sample in sprint 42, with two voices of Windows speech.

### S37-11 Checks and report (P0, 2 h) — done 2026-12-21

- The checks as in S34-12.
- The checkpoint on this laptop, with the media worker started by the chat.
- The CI run of the media tests: ffmpeg is installed there.
- `plan/reports/sprint-37-report.md`: what this laptop can do, the time each job took on the 3-minute sample, and any engine run as a subprocess.
- Update the board, roadmap, backlog and README.
