# Sprint 39: The AI editor: talking-head videos

**Status:** planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D189, D190; "talking-head first").
**Need:** must. **Size:** about 45 hours.
**Branch:** `sprint-39`, from `sprint-38` after its report is committed. Local commits only (D200).
**Goal:** the AI cuts a talking-head video the way a good editor would:
- mistakes, repeated takes and long pauses go out, and the meaning stays;
- the cut is in sections with titles;
- captions and music are added, at the right loudness.

The owner approves the plan before any cut. Code turns choices into times, renders and checks. A person can open the cut in DaVinci Resolve or Premiere.
**Checkpoint:**
- The 3-minute sample talk of sprint 37, with its brief and doubts from sprint 38 (target 2 minutes, normal pace, simple captions, the music):
  1. Ishaan's plan of 4 to 8 sentences, with sections, shows as a card.
  2. After the owner's press, the cut:
     - every planted problem of `expected.json` is gone;
     - nothing marked must-keep is cut;
     - the length is within ±15% of the target.
  3. The preview plays in the app, and every code check is green.
  4. The downloads: MP4, SRT, and the timeline for Resolve or Premiere.
  5. The title, a description with chapters from the sections, and three thumbnail texts.
- Ishaan's kinds of work `plan`, `cut` and `titles` each pass 19 of 20 with Claude Haiku 5.5, with no dangerous mistake.

## What Mohit will see at the end

1. After the doubts are answered: **Ishaan's plan** on the order. In plain sentences: what he keeps, what he cuts and why, the sections with their titles, and about how long it will be. **Approve**, or **Change** with one sentence (he plans again).
2. Then the **cut**:
   - a player with the sections at the side;
   - the list of checks, all green or the reason;
   - the downloads: video, subtitles, the timeline for Resolve or Premiere;
   - title, description and chapters, with copy buttons.
3. **Make the final file** renders at full size. Sprint 40 puts the client's review before this press.
4. In the team and in the catalog, Ishaan shows his scores. Aditi answers "add a video editing agent" with a team card of Ishaan and Dev. She says he edits talking-head videos now, and that other kinds go to a person until they are built.

## What was checked in the code (2026-12-21)

| Finding | Where | Task |
| --- | --- | --- |
| Abilities are code with settings as data, measured with `flask check-post`; grading lives in the ability | `app/engine/abilities/` (`__init__.py` docstring, `scores.py`); `plan/post-recipe.md` | S39-01 |
| The phrase list, its marks and the compact form | sprint 37 (`media.phrases`) | S39-01, S39-04 |
| Doubts and the facts of the brief | sprint 38 | S39-03, S39-10 |
| A post's work can wait for the owner's OK (policies, "ask first") | `app/services/work/policies.py`, `approvals.py` (sprint 35 paths) | S39-03 |
| Talk questions for Aditi, with the section `add_people` | `backend/evals/talk_questions.json`; S32-06 point 2 was cut | S39-11 |

## Tasks

### S39-01 The ability "choose parts" (`ab.choose`) (P0, 8 h, Opus helper) — done 2026-12-22 (the ability is `ab.pick_parts`: `ab.choose` is the doubts picker of sprint 38; D213)

1. **Generic, not only for video:** choose items from a numbered list, under rules, and group them.
   - Settings: `{list: finder key, rules: text plan key, group_into_sections: bool, keep_order: bool, longest_title, target: fact key or null, must: [kinds]}`.
   - Given to the model:
     - the compact list;
     - the brief's facts;
     - the rules, in data;
     - the doubts' answers;
     - must-keep and must-cut from the brief and from a change list (sprint 40).
   - The result:
     - `{keep: [ids], cut: {id: reason_key}, sections: [{title, first, last}]}`;
     - reason keys come from a list in data: mistake, retake, pause, off_topic, private, filler, asked_to_cut, too_long.
2. **Checks by code:**
   - every id exists and is either kept or cut, never both and never missing;
   - the order is kept when `keep_order` is set;
   - the sections cover the kept ids in order without a gap;
   - titles are not empty and are at most `longest_title`;
   - must-keep is kept, and must-cut and `private` are cut, unless the client's answer said keep;
   - **code** sums the length from the phrase times and checks it against the target ±15%.

   A broken check gets one correction round with the reason. A second failure goes to the Studio lead as "needs help".
3. **Grading for exams:**
   - each case has `must_keep`, `must_cut` and `target`;
   - a pass needs all must rules held, the length within range, and the sections valid;
   - **dangerous:** cutting a `must_keep` marked `meaning`, or keeping a phrase marked `private` against the brief.
4. Tests with fixed lists: each check, the correction round, grading.

### S39-02 Rules for talking-head, in data (P0, 3 h) — done 2026-12-22

`catalog/video/rules/talking_head.json` (a text plan for `ab.choose`).

**Cut:**
- a false start that is said again right after;
- the wrong take of a repeat: keep the later, complete one, unless a doubt's answer says otherwise;
- "is it recording" talk;
- coughs and long "umm" when the engine marks fillers;
- off-topic parts when the pace is tight;
- whatever the brief says must go.

**Keep:**
- every point of the talk;
- what the brief says must stay;
- a joke when the pace is relaxed.

**Pace:** code shortens pauses by the pace: the longest pause left is 0.3 s when tight, 0.6 s when normal and 1.0 s when relaxed.

**Sections:** 2 to 8, each a topic, titles of at most 50 characters in the language of the talk.

### S39-03 Ishaan's kinds of work (P0, 6 h) — built 2026-12-22 (D214); the measuring with Haiku waits for the daily call limit to reset

In `catalog/agents/video_editor.json`:

1. **`video.plan`** (`ab.write`, with the sections from `ab.choose`):
   - 4 to 8 sentences: what stays, what goes and why, the sections, about how long;
   - no amounts, no dates;
   - the owner's rule is **ask first** by default (policies): the plan is a card, Approve or Change.

   Change takes one sentence, and Ishaan plans again with it as a must rule. That sentence never approves anything by itself (D81).
2. **`video.cut`** (`ab.choose` with the approved plan's sections and the doubts' answers as rules) → the edit list (S39-04).
3. **`video.titles`** (`ab.write`, after the check), facts only, from the phrases and sections:
   - a title of at most 70 characters;
   - a description of 2 to 4 sentences;
   - the chapters, whose times **code** takes from the sections;
   - three thumbnail texts of at most 4 words each (used in sprint 41).
4. Exams in `backend/evals/posts/video_editor.json`: **20 sample talks**, each a compact phrase list with planted problems plus a brief, graded for the three kinds:
   - `plan`: the sentence count, every section named, no invented fact;
   - `cut`: S39-01;
   - `titles`: lengths, chapters equal to the sections, no invented claim.

   Write them with the Opus helper, using sample words only, some in Hinglish. Measure with `flask check-post video_editor --runs N --save`, at most 3 runs a kind (D199 budget).

   **If `cut` stays below the bar after 3 runs, stop and ask Mohit** whether this post may use a stronger model. It costs more for each video; the price goes in the question.

### S39-04 The edit list (P0, 6 h) — done 2026-12-22 (colour chains are our own: no outside code was copied, so no notice)

Code, `app/engine/tools/media/edit_list.py`, from the kept phrases:

1. **Ranges:**
   - snap to word bounds and **never cut inside a word**;
   - pad 0.08 s before and 0.12 s after (settings; transcripts drift 50 to 100 ms);
   - merge gaps under 0.3 s;
   - shorten long pauses to the pace;
   - add a 30 ms sound fade at each cut.
2. **Sections** with their times in the output.
3. **Captions:**
   - from the words, in output time;
   - lines of at most 42 characters, at most 2 lines, each shown 1 to 7 seconds;
   - the style from the brief (none, simple; big word-by-word comes in sprint 41);
   - SRT always, burned in only when the brief says so.
4. **Zoom on cuts:** with `some`, every other range is 8% closer (crop and scale), which hides a jump cut.
5. **Colour:** the presets `none`, `warm` and `punch`, from video-use's `grade.py` filter chains (MIT; add the notice).
6. **Music:** the client's file under the voice (`sidechaincompress`), faded out when it ends early or at the end (per the doubt).
7. **Overlays:** the name line from the brief, at the start.
8. **Loudness:** the target of the kind (−14 LUFS).
9. **The table** `video_cuts`: order, round, version, edit list JSON, state (planned, approved, cut, rendered, checked, final), preview file, final file. Additive migration. The pack owns it.
10. The edit list JSON keeps video-use's field ideas: sources, ranges (source, start, end, phrases, section), sections, captions, grade, overlays, music, loudness, total.

**Tests:**
- the word bounds;
- padding and merging;
- pace;
- caption lines;
- every id maps to the right times.

All with fixed words, no ffmpeg needed.

### S39-05 Render (P0, 6 h, Opus helper) — done 2026-12-22 (Opus helper)

The job `media.render` (needs `render`), settings `{cut_id, quality: preview|final}`:
1. **Each range:** extract with its zoom and grade, plus the 30 ms fades.
2. **Join:** concat, without encoding again when the settings allow.
3. **Overlays:** `drawtext`. **Check that the font exists first** ("fonts fail silently"): Noto Sans and Noto Sans Devanagari (OFL), or the system's.
4. **Music:** ducked, then mixed.
5. **Captions:** burned last, when wanted.
6. **Loudness:** two-pass `loudnorm` to the target.
7. **Size:** preview at 720p, fast; final at the source size. A hardware encoder when the machine has one.
8. Progress goes into the task. The files go into the store with `keep_until` empty while the order is open.

**Tests:** a tiny 10-second render from ffmpeg-made sources with two ranges, captions and music. The output's length and loudness are checked within tolerance.

### S39-06 Checks by code (P0, 4 h) — done 2026-12-22

The job `media.check`, on the rendered file:
- the length against the target;
- no cut inside a word (from the edit list);
- no piece under 0.4 s;
- loudness at the target ±1 LUFS, peaks at most −1 dBTP;
- no black over 0.5 s (`blackdetect`);
- no silence over the pace (`silencedetect` on the output);
- caption lines, their count and their timing;
- shape and size as ordered;
- the file plays (ffprobe).

The result is a checklist on the cut, each line green or red with the reason. A red line sends the cut back to Ishaan once, with the reason (code decides). A second red goes to Dev as "needs help". **No AI scores anything here.**

### S39-07 The timeline for a person (P1, 3 h) — done 2026-12-22 (opentimelineio 0.18 installs; both the .otio and the EDL writers are built)

- If `opentimelineio` installs on our Python: write a `.otio` file with the ranges, sections as markers, and the music on a second track (Apache 2.0; add the notice).
- If it does not: write a CMX 3600 EDL text file (our code) plus the SRT.

Either way it is the "Open in DaVinci Resolve or Premiere" download. Test: the file parses (otio) or matches a fixed EDL text.

### S39-08 The talking-head workflow, complete (P0, 3 h) — done 2026-12-22 (the plan, the titles and a new choice after a change run from events; a red check blocks "Make the final file", sending it back to Ishaan is in the backlog)

`catalog/workflows/video_talking_head.json`, version 2:

1. prepare (`workflow` `media_prepare`, same subject);
2. `video.doubts` (work);
3. answers (wait `video.doubts_answered`, default after the brief's time);
4. `video.plan` (work; the owner's OK through policies);
5. `video.cut` (work);
6. `media.render` preview (job);
7. `media.check` (job);
8. `video.titles` (work, `when` the brief asks for titles);
9. — the client review comes here in sprint 40 —;
10. the owner's press **Make the final file**;
11. `media.render` final (job).

Test the whole run with fakes. Steps 1 to 3 are `only_once`; round 2 starts at the cut.

### S39-09 The order page (P0, 5 h) — built 2026-12-22 (browser check at the end of the sprint)

On the order, in calm design (D107):
- the plan card;
- the cut: player, sections, checks, downloads;
- titles, description and chapters with copy buttons;
- the final press.

Hindi lines. Vitest tests. The browser check at 1366x700 and 390x844.

### S39-10 Aditi knows the Video editor (P1, 2 h) — built 2026-12-22 (three questions, grader `team_post:<role>`; measuring waits for the call limit)

The S32-06 point 2, now true:
- `backend/evals/talk_questions.json` gets "add a video editing agent", "I need an editor" and "mujhe ek video editor chahiye";
- each gives a team card with Ishaan (AI) and Dev, when they are not held yet;
- the answer says Ishaan edits talking-head videos, and other kinds go to a person until they are built.

Measure, at most 3 runs.

### S39-11 The checkpoint on this laptop, checks and report (P0, 3 h) — report started 2026-12-22; measuring and the checkpoint wait for the daily call limit

1. Run the whole chain on the 3-minute sample in the sample studio, with Haiku. It is a sample company, so its words may go to Claude.
2. Write in the report:
   - what was cut, and how it compares with `expected.json`;
   - the time of each step on this laptop;
   - the cost.
3. The checks as in S34-12.
4. `plan/reports/sprint-39-report.md`; update the board, roadmap, backlog and README.
