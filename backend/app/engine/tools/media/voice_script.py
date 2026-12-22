"""Speaks lines with Chatterbox, in a Python of its own (``VOICE_PYTHON``, D240).

It imports nothing of the app, so it runs in any environment that has chatterbox, torch and
torchaudio. Two ways:

    python voice_script.py --fetch REPO REVISION FILE [FILE ...]   fetch the model once
    python voice_script.py --job job.json                          speak the lines of a job

A job file holds ``lines``, ``language``, ``sample`` (a path, or null for the standard voice),
``folder``, ``device`` and the model settings. It writes one WAV a line and prints one JSON line.
"""

import hashlib
import json
import os
import sys
from pathlib import Path


def fetch(repo: str, revision: str, files: list[str]) -> dict:
    from huggingface_hub import snapshot_download

    folder = Path(snapshot_download(repo, revision=revision, allow_patterns=files))
    return {
        "folder": str(folder),
        "sha256": {
            name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
            for name in files
            if (folder / name).exists()
        },
    }


def speak(job: dict) -> dict:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    import torch
    import torchaudio
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    device = job.get("device", "auto")
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    # The weights were fetched once (``--fetch``); a run never goes to the network
    from huggingface_hub import snapshot_download

    weights = Path(
        snapshot_download(
            job["repo"],
            revision=job["revision"],
            allow_patterns=job["files"],
            local_files_only=True,
        )
    )
    model = ChatterboxMultilingualTTS.from_local(weights, device)
    torch.manual_seed(int(job.get("seed", 0)))
    folder = Path(job["folder"])
    made = []
    for line in job["lines"]:
        wave = model.generate(
            line["text"],
            language_id=job["language"],
            audio_prompt_path=job.get("sample"),
            exaggeration=job.get("exaggeration", 0.5),
            cfg_weight=job.get("cfg_weight", 0.5),
        )
        path = folder / f"{line['id']}.wav"
        torchaudio.save(str(path), wave, model.sr)
        made.append(
            {"id": line["id"], "file": str(path), "seconds": round(wave.shape[-1] / model.sr, 3)}
        )
    marked = None
    try:
        import perth
        import torchaudio as ta

        reader = perth.PerthImplicitWatermarker()
        first, rate = ta.load(made[0]["file"])
        found = reader.get_watermark(first.squeeze(0).numpy(), sample_rate=rate)
        marked = bool(found and float(found) > 0.5)
    except Exception:  # reading the mark back is a bonus; speaking is the work
        marked = None
    return {
        "engine": "chatterbox",
        "model": f"{job.get('repo', 'chatterbox')}@{job.get('t3_model', '')}",
        "device": device,
        "lines": made,
        "watermarked": marked,
    }


if __name__ == "__main__":
    if sys.argv[1] == "--fetch":
        print(json.dumps(fetch(sys.argv[2], sys.argv[3], sys.argv[4:])))
    else:
        print(json.dumps(speak(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))))
