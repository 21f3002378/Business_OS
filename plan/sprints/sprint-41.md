# Sprint 41: Shorts and thumbnails (outline)

**Status:** outline, planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D190, D201).
**Before building:** the build chat writes this board out in full, in the form of sprints 34 to 40, with an Opus helper for the hardest part, and commits it. It checks the code as it is after stop C. Mohit's findings from stop C come first.
**Need:** must. **Size:** about 40 hours.
**Branch:** `sprint-41`, from `sprint-40` (after stop C, or from `main` if stop C was merged). Local commits only (D200).
**Goal:** short vertical videos from a long one:
- the AI finds the moments that stand alone, each with a hook in the first seconds;
- code crops 16:9 to 9:16 around the face and adds big word-by-word captions inside the safe area;
- a thumbnail is picked from real frames.

**Checkpoint:**
- From the 3-minute sample talk (or a finished talking-head order through an internal order), 3 shorts of 15 to 60 seconds, each with:
  - 1080x1920;
  - the face kept in frame;
  - captions inside the safe area;
  - −14 LUFS;
  - a hook line.
- A 1280x720 thumbnail from a sharp frame, with at most 4 words.
- The Shorts editor passes 19 of 20 for `moments` and for `thumbnail`.
- The checks are green, and the review of sprint 40 works for shorts (one section a short).

## Tasks (to write out)

1. **The Shorts editor.**
   - The post `catalog/agents/shorts_editor.json`: **Riya**, Studio, under Dev, AI.
   - Kind of work `video.moments` (`ab.choose`, rules in `catalog/video/rules/shorts.json`):
     - each moment 15 to 60 s and self-contained;
     - a hook in the first 3 s;
     - it ends on a point;
     - no private detail;
     - the brief's count.
   - Per moment, a hook line and a title (`ab.write`).
   - Exam of 20 cases, measured.
2. **The kind `shorts`.**
   - The workflow `catalog/workflows/video_shorts.json`: from an upload, or from another order's finished cut. The second becomes an internal order when another team or workflow asks (sprint 36).
   - Steps: prepare → moments (the owner's OK through policies) → crop → captions → render → check → review → final.
3. **The 9:16 crop** (job `media.reframe`, needs `reframe`).
   - Faces with OpenCV's `FaceDetectorYN` (the YuNet model from opencv_zoo; **read its licence first**, D193), every 0.5 s.
   - One crop centre per shot, smoothed between shots.
   - No face: a centre crop, or a blurred background fit (a setting).
   - Tests with ffmpeg-made frames that have a drawn box as the "face".
4. **Big captions.**
   - Word by word, the current word highlighted, as ASS subtitles.
   - Styles in `catalog/video/caption_styles.json`.
   - Fonts are checked to exist: Noto Sans and Noto Sans Devanagari, OFL.
   - The safe area of Reels and Shorts (bottom and right edges) is a setting; code places the captions inside it.
5. **Thumbnails** (for talking-head too).
   - Code picks candidates: sharp (Laplacian variance), a face present, eyes open if possible.
   - Riya picks one by number: `ab.choose` over the candidates' **pictures**. This is the first use of pictures, so it happens only after the owner's yes (D68, D166). On the sample company it is allowed.
   - Riya chooses one of the editor's three thumbnail texts.
   - Code makes 1280x720 with the brand colours (Pillow; check that it is installed and its licence, HPND).
6. **Checks for shorts:**
   - 1080x1920;
   - length at most 60 s (a setting);
   - captions inside the safe area;
   - the hook in the first 3 s (the moment's first phrase starts in time);
   - loudness.
7. Notices for every new package. Hindi lines. Browser checks. Report.

## Risks to look at first

- MediaPipe is not needed. If the YuNet model's licence does not allow business use, use OpenCV's Haar cascade (BSD) as a weaker fallback, and say so.
- Burning ASS captions needs ffmpeg built with libass. The machine facts (sprint 37) must report it.
