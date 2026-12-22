# Media machines

Video work (probe, cut, words, pictures, voice) is heavy. It does not run in the normal worker.
It runs in a **media worker**, which listens only to the queue `media`, one job at a time.

## Start a media worker

On this laptop, in `backend` with the virtual environment active (Windows needs `-P solo`):

```powershell
celery -A wsgi.celery_app worker -P solo -Q media -c 1 -n media@%h -l INFO
```

The normal worker must name its queues, so that it never takes media jobs:

```powershell
celery -A wsgi.celery_app worker -P solo -Q interactive,background -l INFO
```

## A stronger machine

Another computer with a graphics card does the words about ten times faster. It needs:

1. The same code and the same `.env` (database and Redis addresses of the main machine; the
   databases must be reachable from there).
2. The same `MEDIA_DIR`. For now the files must be on the same machine, or in a folder both machines
   see (a network share). A store in the cloud comes with going online.
3. ffmpeg on the PATH (or `FFMPEG_PATH`), and `pip install -e ".[media]"`.
4. The command above. Give each machine its own name after `-n`.

Each media worker writes a row in the table of machines when it starts and every minute: its
ffmpeg, cores, memory, graphics card, free disk, the engines it has. The page **Machines** in the
control room shows what each machine can and cannot do, and the fix for each "cannot". A job that
no machine can do waits and says why; it is never skipped quietly.

## What the settings are

See the media part of `.env.example`: `MEDIA_DIR`, the limits, `FFMPEG_PATH`, `WHISPER_MODEL`,
`WHISPER_PYTHON`, `VOICE_ENGINE`, `VOICE_PYTHON`. `ELEVENLABS_API_KEY` stays empty until the
owner of the app decides; the key is never shown anywhere.

## Render and checks (sprint 39)

Two jobs of the video pack run on a media machine that can `render` (ffmpeg on the PATH):

- **`media.render`**, settings `{cut_id, quality}`. It cuts each range of the cut's edit list
  (zoom, colour, a 30 ms sound fade at each edge), joins the pieces without encoding them again,
  adds the name line, the music (ducked under the voice, faded out) and, last, the captions when
  they are burned in, then evens the loudness out in two `loudnorm` passes (−14 LUFS, peaks
  −1.5 dBTP). `preview` is 720p (x264 veryfast, crf 28); `final` keeps the source size (crf 20).
  A machine with an NVIDIA card uses `h264_nvenc`. The file is kept beside the order's files
  with `keep_until` empty; the captions are written beside it as `captions.srt`.
- **`media.check`**, settings `{cut_id}`. Code checks the preview: length against the target
  (±15%), no cut inside a word, no piece under 0.4 s, loudness ±1 LUFS and peaks at most
  −1 dBTP, no black over 0.5 s, no silence over the pace's pause + 0.4 s, the captions (two lines
  of 42 letters at most, 1 to 7 seconds), the shape, and that the file plays. Each line is green
  or red with the reason, on the cut. No AI scores anything.

**Fonts.** Text is drawn only after a font is found ("fonts fail silently"). Install Noto Sans
and Noto Sans Devanagari (OFL), or put them in a folder named by `MEDIA_FONT_DIR`. Without them,
a font of the system is used (DejaVu Sans, Arial ...) and the result of the render says so; with
no font at all the render stops with a sentence.

## Shorts (sprint 41)

Two more things a machine may have. The Machines page shows each one and the fix when it is missing.

- **Make a wide video narrow** (`reframe`) needs OpenCV (from `.[media]`) **and** the YuNet face model, a free MIT file of 230 KB. Download `face_detection_yunet_2026may.onnx` from `opencv_zoo/models/face_detection_yunet`, keep it outside the repository (for example `%LOCALAPPDATA%\BusinessOS\models`) and set `MEDIA_FACE_MODEL` to its full path. The code checks the sha256 in `catalog/video/reframe.json`; another file is not used.
- **Burn big captions** (`big_captions`) needs an ffmpeg built with libass (the full builds for Windows, the Ubuntu package). `ffmpeg -filters` must list `ass`.
- **Fonts.** Install Noto Sans and Noto Sans Devanagari (OFL) into a folder and set `MEDIA_FONT_DIR`. Without them the render uses a system font and says so.

## Podcasts (sprint 42)

A talk of two or more people (kind "A talk of two or more people").

- **One sound file for each person** needs only ffmpeg and numpy (`pip install -e ".[media]"`). Add each file with the role "One person's sound" and write who it is. Code mixes them into one main file once, puts them in step, and finds who speaks from the loudness of each file.
- **One mixed sound file with several people** needs the speech engine that tells voices apart: ElevenLabs Scribe, with Mohit's key and the owner's yes (D187). Without it the order asks for one file for each person, or says "one voice" (the doubts say which).
- **A local speaker engine** (`SPEAKERS_PYTHON`, pyannote) was cut from sprint 42 and is in `plan/backlog.md`.
- **Cameras** need their own sound, so that code can put them in step with the main sound. A camera without sound is not used and the owner is told. Give each camera the name of the person it shows, or `wide` for a wide shot.
- **Sound only** makes a video of one plain picture with the chapter titles. The sound alone (MP3) is in `plan/backlog.md`.

## The voice copy (sprint 43)

A story video can be told in a copy of a person's voice, **only** with that person's recorded consent (a row of `voice_consents`, valid after the owner listened and pressed). The engine is a separate program, so our venv never gets torch (D240).

To make the voice environment (only with at least 10 GB free; about 5 to 6 GB in all):

1. Make an environment outside the repository, for example `py -3.13 -m venv %LOCALAPPDATA%\BusinessOS\voice-env`.
2. `voice-env\Scripts\pip install --no-deps chatterbox-tts==0.1.7`, then `voice-env\Scripts\pip install -r backend/voice-requirements.txt`. The GPL package `pykakasi` is never installed.
3. Fetch the weights once (about 3.2 GB, into the Hugging Face cache), with the repo, revision and files of `backend/catalog/video/voice.json`: `voice-env\Scripts\python backend/app/engine/tools/media/voice_script.py --fetch ResembleAI/chatterbox main ve.pt t3_mtl23ls_v2.safetensors s3gen.pt grapheme_mtl_merged_expanded_v1.json conds.pt Cangjie5_TC.json`. If an old Hugging Face token on the machine has expired, the fetch says 401: set `HF_HUB_DISABLE_IMPLICIT_TOKEN=1` for that one command (the repository is public).
4. Set `VOICE_PYTHON` in `.env` to that Python, restart the media worker. The Machines page shows "Make a voice".
5. A machine with an NVIDIA card needs torch with CUDA from pytorch.org instead of PyPI's. On the CPU it works, but slowly.

`VOICE_ENGINE` is `auto`, `local`, `elevenlabs` or `off`. ElevenLabs is used only with the key and the owner's yes (text version 2, D244); it is never called in tests.

## What a machine can do (sprint 41)

Besides `probe`, `render`, `words:*`, `shots`, `pictures` and `voice_copy`, a machine reports:

- `reframe`: OpenCV and the face model are there; the machine can cut a portrait frame around a face (`media.reframe_clips`).
- `big_captions`: ffmpeg has the `ass` filter (libass); the machine can burn word-by-word cards.

Code reads the facts and decides (`derive_can` in `tools/media/machines.py`); nobody types this in. A machine shows on the Machines page after its first heartbeat.
