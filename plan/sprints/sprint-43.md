# Sprint 43: Your voice: the voice copy and story videos, then stop D (outline)

**Status:** outline, planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit ("both now", D187, D188, D201).
**Before building:** the build chat writes this board out in full (as sprint 41 says) and commits it. **The Opus helper checks the licences and the install of the voice engine first.**
**Need:** must. **Size:** about 45 hours. Then **stop D**.
**Branch:** `sprint-43`, from `sprint-42`. Local commits only. **No push and no merge before Mohit's yes at stop D** (D200).
**Goal:** a story video narrated in a copy of the speaker's own voice:
- only with the speaker's recorded consent;
- labelled;
- made by a free model on the machine (Chatterbox, MIT), or by ElevenLabs when Mohit has switched it on with his key.

A machine that cannot make the voice makes the step wait and say why.
**Checkpoint:**
- With a consent recorded for the sample speaker: a 1-minute sample story video with:
  - a script of 6 to 10 lines, approved by the owner;
  - each line in the voice copy;
  - shots chosen for each line;
  - the music under it;
  - the checks green;
  - the delivery notes naming the AI voice.
- Without consent, the voice step is refused with a sentence.
- With no voice engine on any machine, the step waits with the reason and the fix.
- `video.script` and `video.shots` pass 19 of 20.

## Tasks (to write out)

1. **Consent first (D188).**
   - The table `voice_consents`:
     - company, the client contact, the speaker's name;
     - the consent text (data, in English and Hindi);
     - the recording (a file in the store);
     - scope: this client's videos only;
     - created, withdrawn.
   - A page records the speaker reading the consent sentence (the browser's microphone), or takes an upload.
   - The recording is also the voice sample. Withdrawn means no new voice is made.
   - Code refuses any voice job without a valid consent. Audited.
2. **`VoiceEngine`**, with four engines:
   - **Fake**: for the tests;
   - **Chatterbox Multilingual** (Resemble AI, MIT; a hidden watermark): in-process with the `voice` extra, or as a subprocess through `VOICE_PYTHON` when it needs another Python or torch build. A GPU is used when the machine has one;
   - **ElevenLabs**: built from the official docs, off without the key, never called in tests. Characters are counted for the company's credits;
   - **Standard AI voice**: Chatterbox's own voice, nobody's copy.

   The machine facts report `voice_copy`.
3. **The sample for the copy:** the consent recording, or code picks the cleanest 10 to 20 s of the speaker: loud enough, no overlap, no music.
4. **The Story writer.**
   - The post `catalog/agents/story_writer.json`: **Naina**, Studio, under Dev, AI.
   - Kinds of work:
     - `video.script` (`ab.write`): narration lines from the brief and the facts in the phrases. **An invented fact or promise is a dangerous mistake.** The owner's OK through policies; the client sees the script in the review (sprint 40, script as sections);
     - `video.shots` (`ab.choose`): shots from the shot list for each line, by their **pictures**, after the owner's yes (D166).
   - Exams of 20 cases each, measured.
5. **The kind `story`:** the workflow `catalog/workflows/video_story.json`: prepare → script → OK → voice for each line (job `media.voice`, needs `voice_copy`) → shots → music → render → check → review → final.
6. **Labels (D188):**
   - the delivery notes say "the narration is an AI copy of NAME's voice, made with their consent";
   - the description text says it too;
   - Kavya's delivery message reminds the client of YouTube's rule on realistic synthetic content (words in data).
7. **On this laptop:**
   - install the `voice` extra only with at least 10 GB free disk, and say how much it took;
   - one short sentence as the real check. Slow on a CPU is fine.

   If it cannot install, write why in the report. The test of the subprocess path uses a fake engine script.
8. Stop D:
   - all checks;
   - the measuring table against $1;
   - `plan/reports/stop-d-try.md`, at most 45 minutes: shorts, a podcast, a story with his own voice copy, on a strong machine if he has one;
   - the question about the push and the merge;
   - then stop.

## Never

- XTTS-v2 or the F5-TTS weights (non-commercial).
- A voice copy of anyone without their recorded consent.
- A voice copy used for another client.
- Labels removed.
