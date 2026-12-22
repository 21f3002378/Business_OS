"""Who speaks when, from the loudness of the sound files (S42). Settings: ``speakers.json``."""

from __future__ import annotations

import json
import re
import subprocess
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import AppError
from app.engine.catalog.paths import catalog_file
from app.engine.tools.media import ffmpeg


class SyncSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    window_seconds: float = Field(gt=0)
    search_seconds: float = Field(gt=0)
    trust_ratio: float = Field(gt=1)
    drift_at_most: float = Field(gt=0)


class LevellingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    voice_lufs: float = Field(le=0)
    gain_at_most_db: float = Field(gt=0)


class SpeakerSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frame_seconds: float = Field(gt=0, le=0.1)
    floor_percentile: float = Field(ge=0, le=50)
    speech_percentile: float = Field(ge=50, le=100)
    active_above_floor_db: float = Field(gt=0)
    quietest_speech_db: float = Field(le=0)
    lead_db: float = Field(gt=0)
    smooth_seconds: float = Field(ge=0)
    shortest_turn: float = Field(gt=0)
    join_gap: float = Field(ge=0)
    word_needs_share: float = Field(gt=0, le=1)
    no_own_speech_db: float = Field(gt=0)
    sync: SyncSettings
    levelling: LevellingSettings


@cache
def speaker_settings() -> SpeakerSettings:
    text = catalog_file("video", "speakers.json").read_text(encoding="utf-8")
    return SpeakerSettings.model_validate(json.loads(text))


def expected_speaker(start: float, end: float, lines: list[dict]) -> str | None:
    """Who the made-up talk says spoke most of ``start``..``end`` (by the time that overlaps)."""
    share: dict[str, float] = {}
    for line in lines:
        covered = min(end, line["end"]) - max(start, line["start"])
        if covered > 0:
            share[line["name"]] = share.get(line["name"], 0.0) + covered
    return max(share, key=lambda name: share[name]) if share else None


def score_speakers(phrases: list, lines: list[dict]) -> tuple[int, int]:
    """(right, counted): a phrase counts when the made-up talk has speech in its time."""
    right = counted = 0
    for each in phrases:
        want = expected_speaker(each.start, each.end, lines)
        if want is None:
            continue
        counted += 1
        right += int(each.speaker == want)
    return right, counted


# --- the loudness curve of a file -------------------------------------------------------------

ANALYSIS_RATE = 16000
_TRUST_CAP = 99.0
_NEAR_PEAK_SECONDS = 0.5


def envelope(path: Path, frame_seconds: float, cache_to: Path | None = None) -> Any:
    """One loudness value (dBFS, RMS) for each ``frame_seconds`` of the sound of a file."""
    import numpy as np

    if cache_to is not None and cache_to.exists():
        return np.load(cache_to)
    size = max(1, round(ANALYSIS_RATE * frame_seconds))
    command = [
        ffmpeg.ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
        "-vn", "-ac", "1", "-ar", str(ANALYSIS_RATE), "-f", "s16le", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, check=False)
    if done.returncode != 0:
        raise AppError(
            "The sound of this file could not be read.", code="ffmpeg_failed", status=422
        )
    samples = np.frombuffer(done.stdout, dtype="<i2").astype(np.float64) / 32768.0
    frames = len(samples) // size
    blocks = samples[: frames * size].reshape(frames, size)
    levels = 20 * np.log10(np.sqrt((blocks**2).mean(axis=1)) + 1e-9)
    if cache_to is not None:
        cache_to.parent.mkdir(parents=True, exist_ok=True)
        np.save(cache_to, levels)
    return levels


def floor_and_speech(levels: Any, settings: SpeakerSettings) -> tuple[float, float]:
    """The quiet room of a file and its speech level (two percentiles of its curve)."""
    import numpy as np

    if len(levels) == 0:
        return -90.0, -90.0
    floor, speech = np.percentile(levels, [settings.floor_percentile, settings.speech_percentile])
    return float(floor), float(speech)


def _shape(levels: Any, settings: SpeakerSettings) -> Any:
    """Clipped at the floor, the mean taken off, scaled to one; all zero when it is flat."""
    import numpy as np

    floor, _ = floor_and_speech(levels, settings)
    shaped = np.maximum(levels, floor) - floor
    shaped = shaped - shaped.mean()
    norm = float(np.sqrt((shaped**2).sum()))
    return shaped / norm if norm > 1e-9 else np.zeros_like(shaped)


def _best_lag(ref: Any, other: Any, frame: float, settings: SpeakerSettings) -> tuple[float, float]:
    """(lag in seconds, trust): ``ref[i + lag] ~ other[i]``, within the search window."""
    import numpy as np

    if len(ref) < 4 or len(other) < 4 or not ref.any() or not other.any():
        return 0.0, 0.0
    size = 1 << (len(ref) + len(other) - 1).bit_length()
    spectrum = np.fft.rfft(ref, size) * np.conj(np.fft.rfft(other, size))
    full = np.fft.irfft(spectrum, size)
    reach = int(settings.sync.search_seconds / frame)
    lags = np.arange(-reach, reach + 1)
    values = np.array([full[lag % size] for lag in lags])
    best = int(values.argmax())
    near = int(_NEAR_PEAK_SECONDS / frame)
    far = np.abs(lags - lags[best]) > near
    second = float(values[far].max()) if far.any() else 0.0
    trust = _TRUST_CAP if second <= 1e-9 else min(_TRUST_CAP, float(values[best]) / second)
    shift = float(lags[best])
    if 0 < best < len(values) - 1:  # a parabola through the peak and its two neighbours
        left, mid, right = values[best - 1], values[best], values[best + 1]
        bend = left - 2 * mid + right
        if abs(bend) > 1e-12:
            shift += 0.5 * (left - right) / bend
    return shift * frame, trust if values[best] > 0 else 0.0


def starts_at(reference: Any, other: Any, settings: SpeakerSettings) -> dict[str, Any]:
    """When the second 0 of ``other`` happened on the clock of ``reference``, and how sure we are.

    Two windows are compared, at the start and at the end; a camera that runs a little too fast or
    too slow shows as drift between the two.
    """
    frame = settings.frame_seconds
    window = int(settings.sync.window_seconds / frame)
    start_lag, start_trust = _best_lag(
        _shape(reference[:window], settings), _shape(other[:window], settings), frame, settings
    )
    end_lag, end_trust = _best_lag(
        _shape(reference[-window:], settings), _shape(other[-window:], settings), frame, settings
    )
    # The end windows begin at different places of their files
    end_start = end_lag + (len(reference) - min(window, len(reference))) * frame
    end_start -= (len(other) - min(window, len(other))) * frame
    drift = abs(end_start - start_lag)
    trust = min(start_trust, end_trust)
    in_step = trust >= settings.sync.trust_ratio and drift <= settings.sync.drift_at_most
    return {
        "starts_at": round(float(start_lag), 3),
        "trust": round(float(trust), 2),
        "drift": round(float(drift), 3),
        "in_step": bool(in_step),
    }


# --- levelling and the mix --------------------------------------------------------------------

_INTEGRATED = re.compile(r"^\s*I:\s*(-?[\d.]+)\s*LUFS", re.MULTILINE)


def loudness_of(path: Path) -> float | None:
    """The gated loudness of a file in LUFS (silence does not count), or None when it has none."""
    done = ffmpeg.run_ffmpeg(["-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"])
    found = _INTEGRATED.findall(done.stderr)
    return float(found[-1]) if found else None


def gains_for(loudness: list[float | None], settings: SpeakerSettings) -> list[float]:
    """Each track's gain in dB to reach ``voice_lufs``; never more than ``gain_at_most_db``."""
    most = settings.levelling.gain_at_most_db
    return [
        0.0
        if each is None
        else round(max(-most, min(most, settings.levelling.voice_lufs - each)), 2)
        for each in loudness
    ]


def mix_tracks(tracks: list[Path], target: Path, settings: SpeakerSettings) -> list[float]:
    """One file from each person's track, each brought to one level first. Returns the gains."""
    gains = gains_for([loudness_of(each) for each in tracks], settings)
    inputs: list[str] = []
    parts = []
    for number, (each, gain) in enumerate(zip(tracks, gains, strict=True)):
        inputs += ["-i", str(each)]
        parts.append(f"[{number}:a]aresample=48000,pan=mono|c0=c0,volume={gain}dB[t{number}]")
    joined = "".join(f"[t{number}]" for number in range(len(tracks)))
    graph = ";".join(parts) + f";{joined}amix=inputs={len(tracks)}:normalize=0:duration=longest[o]"
    ffmpeg.run_ffmpeg(
        [*inputs, "-filter_complex", graph, "-map", "[o]", "-c:a", "flac", str(target)]
    )
    return gains
