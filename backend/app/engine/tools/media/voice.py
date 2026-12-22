"""Saying lines aloud in a voice (sprint 43).

This module knows lines, a language and a sample of a voice. It never knows orders, clients or
consents: the pack makes a ``ConsentedSample`` only through its guard (D243), and every engine
takes a sample of that type, or ``None`` for a standard voice that is nobody's copy.
"""

from __future__ import annotations

import json
import math
import subprocess
import uuid
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from flask import current_app

from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import consent, ffmpeg, machines
from app.engine.tools.media.voice_settings import voice_settings

SCRIPT = Path(__file__).with_name("voice_script.py")
ELEVENLABS_BASE = "https://api.elevenlabs.io/v1"
# The fake voice: a tone for each letter, a short gap between words
FAKE_LETTER_SECONDS = 0.065
FAKE_GAP_SECONDS = 0.08
RATE = 24000


@dataclass(frozen=True)
class Line:
    id: str
    text: str


@dataclass(frozen=True)
class Spoken:
    id: str
    path: Path
    seconds: float


@dataclass(frozen=True)
class ConsentedSample:
    """A sample of a voice that its speaker agreed to copy. Made only by the pack's guard
    (``voice_consents.require_valid``); an engine asks for this type, never for a path."""

    path: Path
    speaker: str
    consent_id: str
    # The id of a copy already made at a service, kept on the consent
    voice_id: str | None = None


@dataclass(frozen=True)
class VoiceMade:
    engine: str
    model: str
    device: str
    lines: list[Spoken]
    characters: int
    watermarked: bool | None


class VoiceEngine(Protocol):
    name: str

    def speak(
        self, lines: list[Line], language: str, sample: ConsentedSample | None, folder: Path
    ) -> VoiceMade: ...


def _wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes() / handle.getframerate()


def _seconds_of(path: Path) -> float:
    found = ffmpeg.probe_json(path)
    return float(found.get("format", {}).get("duration") or 0)


# --- The fake voice, for the tests ------------------------------------------------------------


class FakeVoice:
    """A tone for each letter, a short gap between words. Nobody's voice, no watermark."""

    name = "fake"

    def speak(
        self, lines: list[Line], language: str, sample: ConsentedSample | None, folder: Path
    ) -> VoiceMade:
        folder.mkdir(parents=True, exist_ok=True)
        made = []
        for line in lines:
            samples = bytearray()
            for word in line.text.split():
                count = int(len(word) * FAKE_LETTER_SECONDS * RATE)
                for index in range(count):
                    value = int(9000 * math.sin(2 * math.pi * 220 * index / RATE))
                    samples += value.to_bytes(2, "little", signed=True)
                samples += bytes(2 * int(FAKE_GAP_SECONDS * RATE))
            path = folder / f"{line.id}.wav"
            with wave.open(str(path), "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(RATE)
                out.writeframes(bytes(samples))
            made.append(Spoken(line.id, path, round(_wav_seconds(path), 3)))
        return VoiceMade(
            self.name, "fake", "none", made, sum(len(each.text) for each in lines), None
        )


# --- The local engine, a separate Python (D240) -----------------------------------------------


class LocalVoice:
    """Runs ``voice_script.py`` once for all lines in the Python of ``VOICE_PYTHON``. Our own
    process never imports torch."""

    name = "chatterbox"

    def __init__(self, python: str, device: str = "auto", run: Callable | None = None) -> None:
        self.python, self.device = python, device
        self._run = run or subprocess.run

    def speak(
        self, lines: list[Line], language: str, sample: ConsentedSample | None, folder: Path
    ) -> VoiceMade:
        folder.mkdir(parents=True, exist_ok=True)
        local = voice_settings().local
        job = {
            "lines": [{"id": each.id, "text": each.text} for each in lines],
            "language": language,
            "sample": str(sample.path) if sample else None,
            "folder": str(folder),
            "device": self.device,
            "repo": local.repo,
            "revision": local.revision,
            "files": local.files,
            "t3_model": local.t3_model,
            "exaggeration": local.exaggeration,
            "cfg_weight": local.cfg_weight,
            "seed": local.seed,
        }
        job_file = folder / "job.json"
        job_file.write_text(json.dumps(job), encoding="utf-8")
        done = self._run(
            [self.python, str(SCRIPT), "--job", str(job_file)],
            capture_output=True,
            text=True,
            timeout=6 * 3600,
            check=False,
        )
        if done.returncode != 0:
            last = (done.stderr or "").strip().splitlines()[-1:] or ["no message"]
            raise JobFailed(f"The voice engine on this machine stopped: {last[0][:300]}")
        try:
            found = json.loads((done.stdout or "").strip().splitlines()[-1])
        except (ValueError, IndexError) as error:
            raise JobFailed("The voice engine on this machine gave no answer.") from error
        spoken = [
            Spoken(each["id"], Path(each["file"]), float(each["seconds"]))
            for each in found["lines"]
        ]
        return VoiceMade(
            found.get("engine", self.name),
            found.get("model", "unknown"),
            found.get("device", "unknown"),
            spoken,
            sum(len(each.text) for each in lines),
            found.get("watermarked"),
        )


# --- ElevenLabs, only with the key and the owner's yes (D187, D244). Never called in tests --------


class ElevenLabsVoice:
    name = "elevenlabs"

    def __init__(
        self,
        api_key: str,
        *,
        tts_model: str = "",
        standard_voice_id: str = "",
        post: Callable | None = None,
        remember: Callable[[str, str], None] | None = None,
    ) -> None:
        self._key, self.model = api_key, tts_model
        self.standard_voice_id = standard_voice_id
        self._post = post
        self._remember = remember

    def _http(self) -> Callable:
        if self._post is not None:
            return self._post
        import httpx

        return httpx.post

    def make_copy(self, sample: ConsentedSample) -> str:
        """A copy of the voice, once for a consent (the id is kept on the consent)."""
        if sample.voice_id:
            return sample.voice_id
        with sample.path.open("rb") as handle:
            answer = self._http()(
                f"{ELEVENLABS_BASE}/voices/add",
                headers={"xi-api-key": self._key},
                data={"name": f"copy-{sample.consent_id[:8]}", "remove_background_noise": "false"},
                files=[("files", (sample.path.name, handle))],
                timeout=600,
            )
        if answer.status_code != 200:
            raise JobFailed(
                f"ElevenLabs did not make the copy of the voice (error {answer.status_code})."
            )
        voice_id = str(answer.json()["voice_id"])
        if self._remember:
            self._remember(sample.consent_id, voice_id)
        return voice_id

    def speak(
        self, lines: list[Line], language: str, sample: ConsentedSample | None, folder: Path
    ) -> VoiceMade:
        folder.mkdir(parents=True, exist_ok=True)
        if sample is not None:
            voice_id = self.make_copy(sample)
        elif self.standard_voice_id:
            voice_id = self.standard_voice_id
        else:
            raise JobFailed(
                "A standard voice is not set on this machine (ELEVENLABS_STANDARD_VOICE_ID)."
            )
        settings = voice_settings().elevenlabs
        post, made, characters = self._http(), [], 0
        for index, line in enumerate(lines):
            body: dict[str, Any] = {
                "text": line.text,
                "voice_settings": {
                    "stability": settings.stability,
                    "similarity_boost": settings.similarity_boost,
                },
            }
            if self.model:
                body["model_id"] = self.model
            if index:
                body["previous_text"] = lines[index - 1].text
            if index + 1 < len(lines):
                body["next_text"] = lines[index + 1].text
            answer = post(
                f"{ELEVENLABS_BASE}/text-to-speech/{voice_id}",
                params={"output_format": settings.output_format},
                headers={"xi-api-key": self._key},
                json=body,
                timeout=600,
            )
            if answer.status_code != 200:
                raise JobFailed(
                    f"ElevenLabs did not speak line {line.id} (error {answer.status_code})."
                )
            raw = folder / f"{line.id}.mp3"
            raw.write_bytes(answer.content)
            path = folder / f"{line.id}.wav"
            ffmpeg.run_ffmpeg(["-i", str(raw), "-ar", str(RATE), "-ac", "1", str(path)])
            made.append(Spoken(line.id, path, round(_seconds_of(path), 3)))
            characters += len(line.text)
        return VoiceMade(self.name, self.model or "default", "service", made, characters, None)


def remove_elevenlabs_copy(voice_id: str, *, post: Callable | None = None) -> bool:
    """Take a copied voice away from ElevenLabs (a withdrawn consent). False: it did not work."""
    import httpx

    send = post or httpx.delete
    answer = send(
        f"{ELEVENLABS_BASE}/voices/{voice_id}",
        headers={"xi-api-key": current_app.config.get("ELEVENLABS_API_KEY") or ""},
        timeout=60,
    )
    return answer.status_code == 200


# --- Which engine -----------------------------------------------------------------------------

WHICH_OFF = "The voice engine is switched off on this machine (VOICE_ENGINE=off)."
NEEDS_YES = "This needs the owner's yes before a voice sample goes to ElevenLabs."
NOTHING_HERE = "No voice engine is set up on this machine."


def choose(company_id: uuid.UUID, *, wanted_copy: bool = True) -> VoiceEngine:
    """By the setting ``VOICE_ENGINE``: ``off``, ``local``, ``elevenlabs`` or ``auto`` (the local
    engine when it is here, else ElevenLabs with the key and the owner's yes)."""
    config = current_app.config
    setting = config.get("VOICE_ENGINE", "auto")
    if setting == "off":
        raise JobFailed(WHICH_OFF)
    here = machines.gather_info()
    if setting in ("local", "auto") and here.get("voice_local"):
        return LocalVoice(config["VOICE_PYTHON"], config.get("VOICE_DEVICE", "auto"))
    if setting in ("elevenlabs", "auto") and consent.key_is_set():
        if not consent.may_send_voice(company_id):
            raise JobFailed(NEEDS_YES)
        return ElevenLabsVoice(
            config["ELEVENLABS_API_KEY"],
            tts_model=config.get("ELEVENLABS_TTS_MODEL") or "",
            standard_voice_id=config.get("ELEVENLABS_STANDARD_VOICE_ID") or "",
        )
    raise JobFailed(NOTHING_HERE)


# --- The sample for a copy: the cleanest 10 to 20 seconds of the speaker -------------------------

ANALYSIS_RATE = 16000
FRAME_SECONDS = 0.01
ACTIVE_ABOVE_FLOOR_DB = 10.0
EDGE_FRAMES = 5
NOT_CLEAN = "The sample is not clean: a quieter room gives a better copy."
TOO_SHORT = "The recording is too short or too loud to make a voice from. Please record it again."


@dataclass(frozen=True)
class SamplePick:
    start: float
    end: float
    clean: bool
    note: str | None = None


def levels_and_peaks(path: Path) -> tuple[Any, Any]:
    """The loudness (RMS, dBFS) and the highest peak of each 10 ms of a file's sound."""
    import numpy as np

    size = round(ANALYSIS_RATE * FRAME_SECONDS)
    command = [
        ffmpeg.ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
        "-vn", "-ac", "1", "-ar", str(ANALYSIS_RATE), "-f", "s16le", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, check=False)
    if done.returncode != 0:
        raise JobFailed("The sound of this recording could not be read.")
    samples = np.frombuffer(done.stdout, dtype="<i2").astype(np.float64) / 32768.0
    frames = len(samples) // size
    blocks = samples[: frames * size].reshape(frames, size)
    levels = 20 * np.log10(np.sqrt((blocks**2).mean(axis=1)) + 1e-9)
    peaks = 20 * np.log10(np.abs(blocks).max(axis=1) + 1e-9)
    return levels, peaks


def pick_sample(levels: Any, peaks: Any) -> SamplePick:
    """The cleanest window of ``least_seconds`` to ``most_seconds``: speech well above its own quiet
    room, no clipping, mostly speech with small pauses (music and noise have almost none), and
    starting and ending in a pause. Pure numpy; no model."""
    import numpy as np

    rules = voice_settings().sample
    frames = len(levels)
    seconds = frames * FRAME_SECONDS
    if seconds < rules.least_seconds:
        raise JobFailed(TOO_SHORT)
    step = max(1, round(rules.step_seconds / FRAME_SECONDS))
    shortest = round(rules.least_seconds / FRAME_SECONDS)
    longest = round(rules.most_seconds / FRAME_SECONDS)
    best: tuple[float, int, int] | None = None
    for first in range(0, frames - shortest + 1, step):
        for length in range(shortest, min(longest, frames - first) + 1, step):
            window = levels[first : first + length]
            floor = float(np.percentile(window, 5))
            speech = float(np.percentile(window, 90))
            if speech < rules.speech_least_db or speech - floor < rules.above_floor_least_db:
                continue
            if float(peaks[first : first + length].max()) > rules.peak_most_db:
                continue
            active = window > floor + ACTIVE_ABOVE_FLOOR_DB
            share = float(active.mean())
            quiet = 1 - share
            if (
                share < rules.speech_share_least
                or not rules.gap_share[0] <= quiet <= rules.gap_share[1]
            ):
                continue
            if active[:EDGE_FRAMES].any() or active[-EDGE_FRAMES:].any():
                continue
            score = float((window[active] - floor).sum())
            if best is None or score > best[0] or (score == best[0] and length > best[2]):
                best = (score, first, length)
    if best is not None:
        return SamplePick(best[1] * FRAME_SECONDS, (best[1] + best[2]) * FRAME_SECONDS, True)
    # No clean window: the whole recording, when it has no clipping and is long enough
    if float(peaks.max()) <= rules.peak_most_db:
        end = min(seconds, rules.most_seconds * 3)
        return SamplePick(0.0, end, False, NOT_CLEAN)
    raise JobFailed(TOO_SHORT)


def cut_sample(source: Path, pick: SamplePick, target: Path) -> Path:
    """The window as 24 kHz mono WAV with a short fade at both ends."""
    length = pick.end - pick.start
    fade = 0.02
    ffmpeg.run_ffmpeg(
        [
            "-ss", f"{pick.start:.3f}", "-t", f"{length:.3f}", "-i", str(source), "-vn",
            "-af", f"afade=t=in:d={fade},afade=t=out:st={max(0.0, length - fade):.3f}:d={fade}",
            "-ar", str(RATE), "-ac", "1", str(target),
        ]
    )  # fmt: skip
    return target
