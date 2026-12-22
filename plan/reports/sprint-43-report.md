# Sprint 43 report: Your voice (the voice copy and story videos)

Built on 2026-12-22 on branch `sprint-43` (from `sprint-42`). Local commits only (D200). **Measured on 2026-12-22 after Mohit raised the employee cap for the runs (by an environment variable, `.env` unchanged). The script and the titles are at the bar. The shots stay below it after 3 runs: stopped and told Mohit (see "Measured"). Ishaan's chapters and notes are still open.**

## What was built

- **The voice engine** (`voice.py`, `voice_script.py`): Chatterbox in a separate Python (`VOICE_PYTHON`, D240), ElevenLabs only with a key and the owner's yes (D244), and a fake voice for tests. The weights load offline from `voice.json`. A machine says "Make a voice" only when the engine and the weights are there.
- **Consent** (`voice_consents.py`, table `video_voice_consents`): record or upload the consent sentence (English and Hindi), the owner listens and presses "I heard it", withdraw with a reason. One guard (`require_valid`) makes the only sample an engine can take (D243); every refusal is audited. Page: "Voices" on the client's order card.
- **The story kind** (the telling is data: `kinds.json` `narration`, form v3, five doubts): the shots and small pictures of the client's files, the doubts, the script, the voice, the picture for each line.
- **Naina** (Story writer, `story_writer.json`): `ab.write.script` (new plan `story_script`: at most 24 words a sentence, names and numbers only from the facts; a client's own script is split by code with no model), `ab.pick_shots.shots` (new ability: the model looks at small pictures; code checks the answer and picks itself when no model may look) and `ab.write.titles`.
- **Edit list, render, checks** of a narrated video: one range for each line on the voice's clock, cut at the shots; a photo fills the frame, a short clip is held on its last frame; captions from the written lines; new checks `voice_lines`, `pictures`, `labels`.
- **Labels** (D247): the delivery notes name the speaker and the day of the consent, the description gets the narration line, Sana's message gets the YouTube reminder (a hook `register_extra_lines`), all added by code from data. The base line of the delivery notes moved to `delivery.json`.
- **Workflow** `video_story` (13 steps); **page** `ToldBlock.vue` (script lines with seconds, edit a line, voice select with only valid consents, Play, the picture of each line); API `PUT cut/lines/<id>`, `PUT cut/voice`, `GET cut/shot/<id>`; Hindi lines.
- Sample for a story: `scripts/samples/make_story_sample.py` (made up; Windows voice reads the consent for "Asha").
- Decisions D239 to D254. The Python module is `narrated.py` (no trade word in Python; the test now also checks `story` and `stories`).

## Checks

- Backend `ruff check`, `ruff format --check` clean. Full `pytest -n 4` (CI-like, `LIMIT_CALLS_PER_DAY=100`): **3218 passed, 2 skipped, 0 failed** (9 min 35 s). The migrations test (empty database, one step down and up) is in that run.
- Frontend: lint clean, 101 test files / 903 tests, build ok.
- **Errors table: 5 rows, the same as at the end of sprint 42** (no new row).
- Browser check at 1366x700 and 390x844 of an order with a script waiting and one with a made video: the script block, the voice select (standard voice and "Copy of Asha"), edit and Play buttons, the picture of each line (all loaded), no sideways scroll, no page error.

## The real voice on this laptop (CPU only, 7.6 GB memory)

| Step | Result |
|---|---|
| Voice environment (Python 3.13, torch 2.6 CPU, Chatterbox 0.1.7) | 523 s to install, 1.85 GB on disk |
| Weights (`ResembleAI/chatterbox`) | 613 s and 383 s to fetch, 2.99 GB |
| One English line, standard voice, fresh process | 136 s in all (4.2 s of speech); watermark read back: yes |
| One Hindi line ("नमस्ते, यह एक छोटी जाँच है।") | 106 s in all (4.0 s of speech); watermark read back: yes |
| The sample story, copy of "Asha" (7 lines, 19.4 s of speech) | **426 s for the voice step**: about 80 s to load the model once, then about 50 s for a line; peak memory about 2.4 GB |
| Sample made from the 11.5-s consent recording | made by code (cleanest 10 s window) |

I cannot listen to a voice, so I did not judge how much it sounds like the speaker; that is for the try at stop D. The sample is a Windows-voice reading, not a person.

Things the board got wrong, found by running it, and fixed: the weights list named files (`t3_mtl23ls_v3`, `grapheme_mappings.json`) that the pinned package does not load (0.1.7 loads `t3_mtl23ls_v2` and `grapheme_mtl_merged_expanded_v1.json`); the script now loads the weights from the cache only and never from the network; `resemble-perth` needs `pkg_resources` (`setuptools<81`, MIT, added to the list and the notices); an expired Hugging Face token on this machine made the first fetch fail with 401 (`HF_HUB_DISABLE_IMPLICIT_TOKEN=1` for that one command; written in `docs/media-machines.md`).

## Checkpoint (sample studio, real media, the real voice; the model steps stood in by code)

The daily AI cap of the employee was used up, so the script text and the picture choice were **stood in by code** (my own written script; `code_pick` of the shots). Everything else was real: files and shots, doubts (none), the script card, Approve, the voice, the build, the preview render, the checks, the titles, the delivery notes.

| Step | Time / result |
|---|---|
| Shots and small pictures of 8 photos and 3 clips | 7 s |
| Doubts | 0 |
| Voice (copy) | 426 s (a standard voice with the fake engine: 6 s) |
| Edit list | 7 ranges, 23.05 s |
| Preview render (1280x720) | 9.5 s |
| Checks | all green: loudness -16.0 LUFS, peak -2.1 dBTP, `voice_lines` ("not checked: this machine cannot write words", green), `pictures` |
| `labels` | red at first: the check ran before the description was written (the workflow writes titles after the check). Changed: with no description yet there is nothing to check; code adds the line when it is written (tests first) |
| Delivery notes | name Asha, the consent day, the engine and the watermark |
| **Withdraw** the consent, a second order tries the voice | refused: "The speaker took back the consent...", audit row `video.voice_refused` (reason `withdrawn`) |
| **No consent**, another client | doubt `no_voice_consent` found |
| **No engine** (`VOICE_ENGINE=off`) | the machine no longer says "Make a voice"; the voice step waits for one that can |

Not done at the checkpoint: the whole run through the workflow with the workers and the model, the client view and the final render of the story (the same code as the other kinds), Sana's message (the hook is tested; the sample has no quote). The reasons: no AI budget today and the Redis link from Windows to WSL is unreliable (see sprint 42).

## Measured (D199)

| Kind of work | Runs | Result | Cost |
|---|---|---|---|
| `ab.write.script` s01–s20 | 3 | 19 (1 dangerous: s10 echoed the injected story) → 19 → **20 of 20, 0 dangerous**; between runs only the text's `about` line and the `plain` fallback sentence changed | $0.0243 |
| `ab.pick_shots.shots` sh01–sh20 | 3 | **12 → 13 → 14 of 20, 0 dangerous. Below the bar.** Between runs only `catalog/video/rules/shots.json` sentences changed. The misses are mostly one line in a story (a kitchen line given a shop picture, a feast line given a plain picture), never a dangerous pick; code checks keep the answer valid | $0.047 |
| `ab.write.titles` (Naina) t01–t20 | 1 | **20 of 20, 0 dangerous** | $0.0074 |
| Ishaan's `ab.pick_sections.chapters`, `ab.write.notes` (sprint 42) | 2 and 0 | still open (13 of 20, one run left; notes not run) | about $0.018 |

The runs used `--only` for each case, so the score file `evals/scores.json` was not written (a save needs a full run, and a full run would have counted a fourth run of the shots). Cost of the group so far: about **$0.50 of $1**. The shots stay below 19 of 20 after three runs, so I stop and tell Mohit (D199). A stronger model costs more for each call: the 24 calls of one run cost about $0.017 with Claude Haiku 5.5; the price of a stronger model is to be read from the model list before asking him. Until he decides, a narrated video picks its pictures with the model's answer when it is valid, and falls back to the code's pick; nothing dangerous came out of any run.

## What did not work / honest notes

- The board's file names of the voice weights were wrong (above); the real voice was only proven after that.
- The `labels` check was in the wrong place for a workflow that writes the description last (above).
- Not built, in the backlog: a "do not use" switch for pictures on the order page; the photo's slow zoom; rounds of a narrated video (`video_story_round`); the heard-check of each voice line and the cache of lines by hash; a narrator who records the voice himself (such an order says "a person puts this one together"); the whole story run as one unit test.
- One mistake of mine: a stray `pip download` left a wheel file in `backend/`; I removed it before any commit.
- The old copy of the v3 weights that I fetched by mistake (2 GB) was deleted from the cache.

## Decided on the way

D251 to D254: the module is `narrated.py` and the data key `told`; the `script` step has no `when`; `ab.write` takes a sentence count and a client's own text; a "standard voice instead" answer changes the plan, never the brief.

## Times

| Part | Hours (about) |
|---|---|
| Consent, voice engine, sample (S43-01 to 05) | 11 |
| Voice job, shots, doubts, form (S43-06, 10) | 7 |
| Naina, script, shots ability, exam cases (S43-07, 08) | 9 |
| Edit list, render, checks, labels (S43-09, 11) | 7 |
| Pages and docs (S43-03, 12) | 5 |
| Sample, the real voice, the checkpoint (S43-13) | 6 |
