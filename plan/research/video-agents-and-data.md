# Research for group 6: video agents, voice copies, analyst data (2026-12-21)

**Who:** Opus 5.5, for [group-6-plan.md](../group-6-plan.md).
**How:**
- Web searches on 2026-12-21.
- One page read in full: the video-use repository (README, LICENSE, SKILL.md, helpers).
- Mohit's own project, read without changing anything.

**Licences:** a licence marked "check" was found only on a mirror or a blog. The build reads the project's own LICENSE file before it adds anything (D193).

## 1. Open-source video editing with AI

| Project | What it is | Licence | Stars | Use for us |
| --- | --- | --- | --- | --- |
| [browser-use/video-use](https://github.com/browser-use/video-use) | A skill for coding agents: "drop footage in a folder, get edit/final.mp4" | MIT (LICENSE file, "Copyright (c) 2026 Browser Use") | about 32,600 | **The method** (below). Small parts with the notice |
| [MakeMyClip/editor](https://github.com/MakeMyClip/editor) | A Claude Code skill and a clip command line | MIT (search result) | ? | Ideas |
| [OpenChatCut](https://raw.githubusercontent.com/0xsline/OpenChatCut/main/README.md) | A timeline editor that an agent drives | AGPL | ? | **Not copied** |
| [OpenEdit (VEED)](https://dhl.veed.io/learn/openedit-by-veed) | Agent pipeline rendering HTML compositions to MP4 | ? | ? | Ideas only |
| [VideoLingo](https://github.com/Huanshere/VideoLingo) | Subtitles, translation and dubbing; voice copies with GPT-SoVITS or CosyVoice | Apache 2.0 (most sources) | about 17,500 | Later: translated captions and dubbing |
| [auto-editor](https://github.com/wyattblue/auto-editor) | Cuts silence by loudness, with margins around the cuts | Public domain (README); released binaries differ | ? | Ideas: thresholds, margins |
| [OpenShorts](https://github.com/mutonby/openshorts) | Long video to shorts | MIT (its `cloud/` folder has its own licence) | ? | Ideas for moments |
| [pyautoflip](https://pypi.org/project/pyautoflip/) | 16:9 to 9:16 crop, inspired by Google's AutoFlip | MIT, but uses InsightFace (models are non-commercial) | ? | **Not used**; we crop with OpenCV faces |
| [AutoFlip (Google)](https://research.google/blog/autoflip-an-open-source-framework-for-intelligent-video-reframing/) | The original crop framework in MediaPipe | Apache 2.0 (MediaPipe) | | Support ended; ideas only |

### The video-use method

- **The core idea is "LLM reasons from raw transcript + on-demand visuals".** The model reads about 12 KB of text and a few pictures instead of millions of tokens of frames.
- **Steps:**
  1. Inventory: ffprobe each file, transcribe the folder, pack the transcripts.
  2. Pre-scan for slips.
  3. Talk with the user: content type, length, style.
  4. Propose a strategy of 4 to 8 sentences and "wait for confirmation".
  5. Write `edl.json`.
  6. Grade, then render.
  7. Preview.
  8. Self-check at each cut (pictures ±1.5 s, loudness), at most 3 passes.
  9. Note in `project.md`.
- **The packed transcript:** phrases broken at silences of 0.5 s or more, or at a change of speaker (`pack_transcripts.py`).
- **The fields of `edl.json`:**
  - `version`;
  - `sources` (name → path);
  - `ranges`: source, start, end, beat, quote, reason;
  - `grade`;
  - `overlays`: file, start_in_output, duration;
  - `subtitles`;
  - `total_duration_s`.
- **The render order:**
  1. Extract each segment with its grade.
  2. Join them losslessly (`-c copy`).
  3. Add the overlays.
  4. Burn the subtitles last.
  5. Add a 30 ms audio fade at each cut.
- **Colour grades:** the presets `warm_cinematic`, `neutral_punch` and `none`, or a custom ffmpeg filter chain.
- **Captions:** the "bold-overlay" style puts about 2 words at a time in capitals.
- **Audio:** music ducked under the speech; loudness −14 LUFS. "You cannot listen": the agent reads ebur128 numbers instead.
- **Rules worth keeping:** "Never touch the cut until the user has approved the plain-English plan". Word-level transcripts. Padding at cuts, because "Scribe timestamps drift 50–100ms".
- **What does not fit us:**
  - It is driven by a coding agent that writes and runs commands (against D122).
  - It needs an ElevenLabs key for transcription.
  - It calls local Whisper on CPU an anti-pattern ("slow and it normalizes fillers"). We accept that on weak machines and offer Scribe as a switch (D187).

## 2. Speech to text

| Engine | Licence or price | Notes |
| --- | --- | --- |
| faster-whisper (SYSTRAN) | MIT (check at build) | Word times; `small` on a CPU, `large-v3` on a GPU; Hindi is supported; drops "um" and similar fillers |
| [WhisperX](https://github.com/m-bain/whisperx) | BSD-2 (mirror, check) | Better word times; speakers through pyannote, whose models are gated (a Hugging Face account and accepting their terms) |
| [ElevenLabs Scribe](https://join.elevenlabs.io/api/speech-to-text) | Paid per hour; [pricing](https://www.elevenlabs.io/pricing) | 90+ languages, speakers, keeps fillers; the per-hour price was not found in the search |
| [Gemini video understanding](https://ai.google.dev/gemini-api/docs/video-understanding) | Paid or free tier | Watches a video at 1 frame a second, with sound; timestamps as MM:SS; the Files API up to 2 GB on the free tier. **Samples only** (D27, D68) |

## 3. Voice copy

| Model | Licence | Notes |
| --- | --- | --- |
| [Chatterbox / Chatterbox Multilingual](https://huggingface.co/ResembleAI/chatterbox) | MIT ([Resemble AI](https://www.resemble.ai/learn/models/chatterbox)) | About 0.5B; 23 languages plus finetunes, Hindi among them; a 5 to 10 s sample; a hidden PerTh watermark in every output. The NVIDIA NIM package has its own terms |
| CosyVoice 2 | Apache 2.0 ([mirror](https://sourceforge.net/mirror/cosyvoice/), check) | An alternative adapter later. Alibaba's hosted service has separate terms |
| OpenVoice V2 | MIT (secondary source, check) | An alternative |
| GPT-SoVITS | MIT code (check the models) | Needs 5 to 15 minutes of audio for a good copy |
| [XTTS-v2](https://huggingface.co/coqui/XTTS-v2) | Coqui Public Model License: **non-commercial**; Coqui closed, so no business licence can be bought | **Not used** |
| F5-TTS | Code MIT, weights **CC-BY-NC** ([summary](https://localaimaster.com/blog/xtts-coqui-commercial-license)) | **Not used** |
| [ElevenLabs voice cloning](https://elevenlabs.io/docs/hi/eleven-creative/voices/voice-cloning/instant-voice-cloning.md) | Instant copy from the Starter plan; professional copy from Creator ($22 a month, $11 the first month) | Instant: 1 to 5 minutes of audio. Professional: 30 minutes at least. Hindi and other Indian languages |

**Consent and law:** a voice licence is one of four layers. The others are the software licence, the model weights, and **the right to copy a real person's voice**. So a recorded consent comes first (D188), and YouTube asks creators to disclose realistic synthetic content.

## 4. Timelines for people

- [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) has a Python package (Apache 2.0, check at build).
- Premiere imports and exports `.otio` ([Adobe](https://community.adobe.com/announcements-732/now-released-otio-import-and-export-311699)), and DaVinci Resolve imports it (File → Import → Timeline).
- If no wheel installs on our Python, a CMX 3600 EDL text file opens in both.

## 5. Social media tools

- [Postiz](https://github.com/gitroomhq/postiz-app) schedules posts to Instagram, YouTube, LinkedIn and more. It is AGPL-3.0, so its **code is not copied**.
- A self-hosted copy needs each platform's app approval. That is why posting by itself waits until after going online.

## 6. Data for the Analyst

- **pandas and DuckDB:** DuckDB complements pandas; pandas is fine for small and medium data ([DigitalOcean](https://www.digitalocean.com/community/tutorials/duckdb-complements-pandas-for-large-scale-analytics)).
- **PostgreSQL and DuckDB:** PostgreSQL is the store for daily work; DuckDB is for local analysis ([overview](https://jalcocert.github.io/JAlcocerT/plug-and-play-data-analytics)).
- **The pattern for AI analysts:** the agent picks the inputs, deterministic engines compute, the agent interprets ([InfoQ](https://infoq.com/articles/ai-changes-data-interface)). An embedded engine is enough when the data is moderate.
- **For BusinessOS:**
  - Postgres stays the one store.
  - pandas and numpy functions are tested once; the AI chooses them from lists (D122).
  - Results are kept.
  - openpyxl handles Excel in and out, and Chart.js the charts.
  - DuckDB comes later if uploads grow.
- Benchmarks seen in the search (for example "DuckDB 4.1 times faster than PostgreSQL") had no method and are not used.

## 7. Mohit's own project (`C:\vscoding\videoediting_company_agentic_workflow`)

- **Size and stack:** about 3,150 lines of agents, app and tests, plus 3,540 lines of skills. Flask, SQLite, one HTML page, a `routes.py` of 722 lines. It runs on port 5055: never touch that process.
- **Departments:** reception, sales, project manager, media management, production, quality assurance, client review, delivery and completion. A catalog of 38 sub-roles; one orchestrator runs every stage end to end.
- **Skills (37 files):**
  - folder ingest, media probe;
  - audio-visual analysis (local CLIP, cropping Zoom toolbars, silencedetect, transcription, removing retakes);
  - a storyboard with 4-frame filmstrips, rendering, video edit;
  - voice-over with edge-tts (Hindi Swara, English Andrew), audio mix, sound effects, motion graphics, brand kit;
  - a critic that scores itself, QA, a quote estimate with prices in code, delivery packaging, subtitles.
- **Problems:**
  - one fixed style ("creator grid") for every video;
  - a self-score;
  - no voice copy;
  - the free Gemini key used with real footage;
  - prices in code;
  - one long run with no waits.
- What we keep and what we leave is in the group plan.
