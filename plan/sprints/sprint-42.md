# Sprint 42: Podcasts (outline)

**Status:** outline, planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D190, D201).
**Before building:** the build chat writes this board out in full (as sprint 41 says) and commits it.
**Need:** must. **Size:** about 40 hours.
**Branch:** `sprint-42`, from `sprint-41`. Local commits only (D200).
**Goal:** a long talk of 2 to 4 people becomes a clean episode:
- who speaks when;
- pauses shortened but not removed;
- the camera follows the speaker when there are several cameras;
- chapters and show notes;
- short clips made by the shorts workflow.

The last point is the proof that one workflow can call another.
**Checkpoint:**
- A sample 2-person podcast (5 minutes, two Windows voices, made by the sample script of sprint 37) gets:
  - speakers right in more than 90% of phrases with one track per person;
  - chapters and notes;
  - 2 clips made by `video_shorts` as a child run.
- `video.chapters` and `video.notes` pass 19 of 20.
- With one mixed track and no speaker engine, the brief's doubt asks for separate tracks, or says "one voice", and nothing is skipped quietly.

## Tasks (to write out)

1. **Inputs:** one mixed track, or one track per person (the roles from sprint 37). Video is optional, with 1 to 3 cameras.
2. **Who speaks when:**
   - **One track per person:** by loudness, in code (job `media.speakers_tracks`).
   - **One mixed track:**
     - ElevenLabs Scribe speakers, only when its switch is on (D187);
     - pyannote, only if Mohit installs it himself with his own Hugging Face account and accepts its terms. It is off by default, and never in CI;
     - otherwise one speaker, with a doubt (sprint 38).
   - The machine facts report `speakers`.
3. **Clean-up:** pauses longer than the podcast setting (1.2 s) are shortened. Overlaps are kept. Fillers are cut only when the engine marks them (Scribe), and only on a "tight" pace.
4. **Cameras:** code switches to the active speaker's camera, with a wide shot at least every N seconds when there is one (settings). The edit list gains a camera per range.
5. **Ishaan's new kinds of work:**
   - `video.chapters`: `ab.choose` with sections as chapters; titles at most 60 characters;
   - `video.notes`: `ab.write`, show notes from the phrases, facts only, with names from the brief.

   Exams of 20 cases each, measured.
6. **The kind `podcast`:** the workflow `catalog/workflows/video_podcast.json`. Its last step is `workflow` `video_shorts` (subject: a new internal order, `when clips_count above 0`). Loudness −16 LUFS (the kind's setting).
7. **Checks:** loudness −16, speaker switches no faster than 1.5 s, the chapter times exist in the output.
8. Hindi lines. Browser checks. Report.
