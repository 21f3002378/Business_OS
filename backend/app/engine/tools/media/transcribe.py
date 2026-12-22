"""The words of a speech, with their times: three engines behind one small interface.

- ``FakeTranscriber``: answers from a fixture. The tests use it; nothing is downloaded or sent.
- ``WhisperTranscriber``: faster-whisper (MIT) on this machine, in this process or, when the
  package does not install here, in a Python of its own (``WHISPER_PYTHON``, D185).
- ``ElevenLabsTranscriber``: the Scribe service, built from the official API reference. It is off
  without the key and without the owner's yes, and no test ever calls it (D187).

Which engine to use is chosen by code (``choose``), never by a model.
"""

from __future__ import annotations

import json
import math
import subprocess
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

from flask import current_app
from sqlalchemy import select

from app.core.transaction import transaction
from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import consent, machines, store
from app.engine.tools.media.settings import video_settings  # noqa: F401  (settings of the desk)
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript

SCRIPT = Path(__file__).with_name("whisper_script.py")
ELEVENLABS_URL = "https://api.elevenlabs.io/v1/speech-to-text"
# faster-whisper models by machine: the small one on a processor, the large one on a big card
CPU_MODEL, GPU_MODEL = "small", "large-v3"


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float
    confidence: float | None = None
    speaker: str | None = None


@dataclass(frozen=True)
class Transcript:
    engine: str
    model: str
    language: str | None
    words: list[Word]
    # Audio seconds that were handled, for the credits when a service charges by the minute
    seconds: float = 0.0


class Transcriber(Protocol):
    engine: str
    model: str

    def transcribe(self, audio: Path, language: str | None) -> Transcript: ...


class FakeTranscriber:
    engine, model = "fake", "fixture"

    def __init__(self, words: list[Word], language: str = "en") -> None:
        self._words, self._language = words, language

    def transcribe(self, audio: Path, language: str | None) -> Transcript:
        return Transcript(self.engine, self.model, language or self._language, list(self._words))


def _words_of(found: dict[str, Any]) -> list[Word]:
    return [
        Word(
            each["text"],
            float(each["start"]),
            float(each["end"]),
            each.get("confidence"),
            each.get("speaker"),
        )
        for each in found["words"]
    ]


class WhisperTranscriber:
    engine = "whisper"

    def __init__(self, model: str, python: str | None = None) -> None:
        self.model, self._python = model, python

    def transcribe(self, audio: Path, language: str | None) -> Transcript:
        wanted = language or "auto"
        if self._python:
            done = subprocess.run(
                [self._python, str(SCRIPT), str(audio), self.model, wanted],
                capture_output=True,
                text=True,
                check=False,
            )
            if done.returncode != 0:
                last = (done.stderr.strip().splitlines() or ["it stopped"])[-1]
                raise JobFailed(f"The words could not be written: {last}")
            found = json.loads(done.stdout.strip().splitlines()[-1])
        else:
            found = self._in_process(audio, wanted)
        words = _words_of(found)
        seconds = words[-1].end if words else 0.0
        return Transcript(self.engine, self.model, found.get("language"), words, seconds)

    def _in_process(self, audio: Path, language: str) -> dict[str, Any]:
        try:
            from faster_whisper import WhisperModel
        except ImportError as error:
            raise JobFailed("The word writer is not installed: pip install -e .[media].") from error
        model = WhisperModel(self.model, device="auto", compute_type="auto")
        segments, info = model.transcribe(
            str(audio),
            language=None if language == "auto" else language,
            word_timestamps=True,
            vad_filter=True,
        )
        return {
            "language": info.language,
            "words": [
                {
                    "text": word.word.strip(),
                    "start": word.start,
                    "end": word.end,
                    "confidence": word.probability,
                    "speaker": None,
                }
                for segment in segments
                for word in (segment.words or [])
                if word.word.strip()
            ],
        }


class ElevenLabsTranscriber:
    """Scribe. Fillers are kept (``no_verbatim`` off), speakers are told apart (``diarize``)."""

    engine = "elevenlabs"

    def __init__(self, api_key: str, model: str, post: Callable | None = None) -> None:
        self.model, self._key = model, api_key
        self._post = post

    def transcribe(self, audio: Path, language: str | None) -> Transcript:
        post = self._post
        if post is None:
            import httpx

            post = httpx.post
        data = {
            "model_id": self.model,
            "diarize": "true",
            "tag_audio_events": "false",
            "timestamps_granularity": "word",
            "no_verbatim": "false",
        }
        if language:
            data["language_code"] = language
        with audio.open("rb") as handle:
            answer = post(
                ELEVENLABS_URL,
                headers={"xi-api-key": self._key},
                data=data,
                files={"file": (audio.name, handle)},
                timeout=3600,
            )
        if answer.status_code != 200:
            raise JobFailed(f"ElevenLabs did not write the words (error {answer.status_code}).")
        return self.parse(answer.json())

    def parse(self, found: dict[str, Any]) -> Transcript:
        """Words only: spacing and sounds that are not speech are left out."""
        words = [
            Word(
                each["text"].strip(),
                float(each["start"]),
                float(each["end"]),
                round(math.exp(each["logprob"]), 3) if each.get("logprob") is not None else None,
                each.get("speaker_id"),
            )
            for each in found.get("words", [])
            if each.get("type") == "word" and each.get("start") is not None and each["text"].strip()
        ]
        seconds = float(found.get("audio_duration_secs") or (words[-1].end if words else 0))
        return Transcript(self.engine, self.model, found.get("language_code"), words, seconds)


# --- Which engine -----------------------------------------------------------------------------


def whisper_model_here() -> str:
    """``WHISPER_MODEL``, or by this machine: large on a big card, small otherwise."""
    chosen = current_app.config.get("WHISPER_MODEL", "auto")
    if chosen and chosen != "auto":
        return chosen
    gpu = machines._gpu() or {}
    return GPU_MODEL if gpu.get("memory_mb", 0) >= machines.GPU_MB_FOR_LARGE else CPU_MODEL


def choose(
    company_id: uuid.UUID, wanted: str = "auto", media: MediaFile | None = None
) -> Transcriber:
    """ "whisper" writes the words on this machine. "auto" does too, except for a file that is
    marked ``speakers_wanted`` (one mixed sound of several people): that goes to ElevenLabs when
    the key is set and the owner said yes (D187). ElevenLabs by name: the same, or the job stops
    and says what is missing."""
    config = current_app.config
    if (
        wanted == "auto"
        and media is not None
        and (media.attributes or {}).get("speakers_wanted")
        and consent.may_send_sound(company_id)
    ):
        wanted = "elevenlabs"
    if wanted == "elevenlabs":
        if not consent.key_is_set():
            raise JobFailed("ElevenLabs is off: there is no key.")
        if not consent.may_send_sound(company_id):
            raise JobFailed("This needs the owner's yes before the sound goes to ElevenLabs.")
        model = config.get("ELEVENLABS_STT_MODEL", "scribe_v2")
        return ElevenLabsTranscriber(config["ELEVENLABS_API_KEY"], model)
    if wanted not in ("auto", "whisper"):
        raise JobFailed("This kind of word writer is not known.")
    return WhisperTranscriber(whisper_model_here(), config.get("WHISPER_PYTHON"))


# --- The job ----------------------------------------------------------------------------------


def words(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    """Write down the words of a file from its 16 kHz sound (made by ``media.audio``)."""
    try:
        media = store.get_media(company_id, uuid.UUID(str(settings["file_id"])))
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which file to work on.") from error
    sound = store.derived_dir(media) / "audio.wav"
    if not sound.exists():
        raise JobFailed("The sound of this file is not made yet.")
    transcriber = choose(company_id, str(settings.get("engine") or "auto"), media)
    made = transcriber.transcribe(sound, settings.get("language") or None)
    with transaction():
        row = MediaTranscript(
            company_id=company_id,
            file_id=media.id,
            engine=made.engine,
            model=made.model,
            language=made.language,
            words=[asdict(each) for each in made.words],
            seconds=made.seconds,
            data_origin="system",
        )
        db.session.add(row)
        db.session.flush()
    return {
        "transcript_id": str(row.id),
        "engine": made.engine,
        "model": made.model,
        "language": made.language,
        "words": len(made.words),
        "seconds": made.seconds,
    }


def latest(company_id: uuid.UUID, file: MediaFile) -> MediaTranscript | None:
    """The newest words of a file."""
    return db.session.scalar(
        select(MediaTranscript)
        .where(MediaTranscript.company_id == company_id, MediaTranscript.file_id == file.id)
        .order_by(MediaTranscript.created_at.desc(), MediaTranscript.id.desc())
        .limit(1)
    )
