# Third-party notices

BusinessOS uses open source only when its licence is MIT, Apache 2.0, BSD or public domain, and the
licence was read first (decision D193). No AGPL or GPL code is in our files. This list says what
we use or took an idea from, and under which licence.

## Ideas, written again by us

| Source | Licence | What we took |
| --- | --- | --- |
| [browser-use/video-use](https://github.com/browser-use/video-use), copyright (c) 2026 Browser Use | MIT | The method of working from words and pictures: the numbered phrase list with marks (`app/engine/tools/media/phrases.py`, after `pack_transcripts.py`) and the strip of pictures with the shape of the sound under it (`prepare.py`, after `timeline_view.py`). No file was copied; the code is ours. |

## Packages (the extra `media`, `pip install -e ".[media]"`)

| Package | Licence | Used for |
| --- | --- | --- |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | Writing down the words of a speech, on this machine |
| [OpenTimelineIO](https://opentimelineio.readthedocs.io) | Apache 2.0 | The file that opens a cut in DaVinci Resolve or Premiere |
| [CTranslate2](https://opennmt.net), [tokenizers](https://github.com/huggingface/tokenizers), [onnxruntime](https://onnxruntime.ai), [PyAV](https://pyav.basswood.io) (needed by faster-whisper) | MIT, Apache 2.0, MIT, BSD-3-Clause | Running the model |
| [huggingface_hub](https://github.com/huggingface/huggingface_hub) | Apache 2.0 | Fetching the model once |
| [PySceneDetect](https://www.scenedetect.com) | BSD-3-Clause | Finding the shots of a video |
| [opencv-python-headless](https://github.com/opencv/opencv-python) | Apache 2.0 (the wheel carries FFmpeg under the LGPL) | Pictures of a video, faces and sharpness (S41) |
| [numpy](https://numpy.org) | BSD-3-Clause | Loudness curves of sound files, to tell who speaks and to put files in step (S42) |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | BSD-2-Clause | Only a development fallback when ffmpeg is not installed. Its ffmpeg binary is a separate program and is not part of our code or our image |

## Programs we run, not link

| Program | Licence | Note |
| --- | --- | --- |
| [FFmpeg](https://ffmpeg.org) and ffprobe | LGPL or GPL, by build | Run as a separate program with arguments. No code of it is in ours, and we do not ship it. |

## Models and services

| What | Note |
| --- | --- |
| faster-whisper models (`small`, `large-v3`) | Downloaded once to the machine that uses them (MIT, from the OpenAI Whisper release). Never put in this repository |
| ElevenLabs (speech to text) | A paid service. Built from its public API reference, off without a key, and never used for a real company without the owner's yes (D187) |

## Added in sprint 41 (shorts and thumbnails)

| What | Licence | Use |
| --- | --- | --- |
| YuNet face model (`face_detection_yunet_2026may.onnx`, [opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)) | MIT, Copyright (c) 2020 Shiqi Yu | Finds faces to make a wide video narrow. A downloaded file of 230 KB, **not in the repository**; the sha256 is in `catalog/video/reframe.json`. The model was trained on the WIDER FACE pictures, whose own terms were not read |
| Noto Sans and Noto Sans Devanagari | SIL Open Font License 1.1 | Captions. Installed in a folder outside the repository (`MEDIA_FONT_DIR`) |
| libass (inside the ffmpeg of the machine) | ISC | Burns the word-by-word captions. A separate program, not linked |

## Added in sprint 43 (the voice copy)

All of this runs as a separate program in its own Python (`VOICE_PYTHON`); nothing of it is in our environment or copied into our files (D239, D240).

| What | Licence | Use |
| --- | --- | --- |
| [Chatterbox](https://github.com/resemble-ai/chatterbox) (chatterbox-tts 0.1.7) and its weights | MIT | Speaks a line in a copy of a voice, or in its standard voice |
| [resemble-perth](https://pypi.org/project/resemble-perth/) | MIT | The hidden watermark Chatterbox adds to its sound |
| torch, torchaudio | BSD-3-Clause | The engine's runtime |
| transformers, diffusers | Apache 2.0 | Parts of the engine |
| librosa | ISC | Imported by Chatterbox |
| soxr | LGPL-2.1-or-later | Used as it is, by librosa |
| Pillow | MIT-CMU | Imported by diffusers; never used in our own code (D223) |
| certifi, tqdm | MPL-2.0 (tqdm also MIT) | Helpers |
| safetensors, conformer, s3tokenizer, omegaconf, pyloudnorm, einops, huggingface_hub, tokenizers, numpy, scipy, soundfile | MIT, Apache 2.0, BSD | Helpers |
| setuptools (below version 81) | MIT | resemble-perth imports `pkg_resources` from it; without it the watermark cannot load and Chatterbox stops |
| ElevenLabs (text to speech, voice copy) | A paid service | Built from its public API reference, off without a key, never used for a real company without the owner's yes (D187, D244) |

pykakasi (GPL-3.0) is never installed.

## Added in sprint 44 (the analyst's toolbox)

| What | Licence | Use |
| --- | --- | --- |
| [pandas](https://pandas.pydata.org/) | BSD-3-Clause | The tables of the analysis: datasets and functions |
| [numpy](https://numpy.org/) (now in the main list, it was in the extra `media`) | BSD-3-Clause | Numbers under pandas, the straight line of the rough guess |
| [openpyxl](https://openpyxl.readthedocs.io/) | MIT | Excel sheets in and out, with a native chart |
| [et_xmlfile](https://pypi.org/project/et-xmlfile/) | MIT | Used by openpyxl |
| [chart.js](https://www.chartjs.org/) | MIT | The charts on the Numbers page (loaded by PrimeVue's Chart when a chart is shown) |
| [@kurkle/color](https://github.com/kurkle/color) | MIT | Used by chart.js |

Sheets are read with Python's own XML reader; no formula or macro of an uploaded file is run. `defusedxml` is not used (its licence is PSF, not on our list); the size limits of an uploaded file do the work (D261).
