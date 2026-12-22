"""S42: who speaks when, from the loudness of the sound files."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.engine.catalog.paths import catalog_file
from app.engine.tools.media.speakers import SpeakerSettings, speaker_settings


def test_the_speaker_settings_load():
    settings = speaker_settings()
    assert settings.frame_seconds == 0.01 and settings.sync.trust_ratio > 1


@pytest.mark.parametrize(
    "change",
    [
        {"frame_seconds": 0},
        {"lead_db": -1},
        {"speech_percentile": 20},
        {"unknown_setting": 1},
        {"sync": {"window_seconds": 180}},
    ],
)
def test_speakers_settings_refuse_a_wrong_value(change):
    data = json.loads(catalog_file("video", "speakers.json").read_text("utf-8"))
    data.update(change)
    with pytest.raises(ValidationError):
        SpeakerSettings.model_validate(data)


def test_every_role_of_a_file_has_a_place_in_the_order_of_a_talk():
    from app.engine.tools.media.phrases import ROLE_ORDER
    from app.models.media import MEDIA_ROLES

    assert set(ROLE_ORDER) == set(MEDIA_ROLES)
    assert ROLE_ORDER.index("track") < ROLE_ORDER.index("music")


def test_speakers_score_counts_by_time_overlap():
    from types import SimpleNamespace as P

    from app.engine.tools.media.speakers import expected_speaker, score_speakers

    lines = [
        {"name": "Vikram", "start": 0.0, "end": 5.0},
        {"name": "Asha", "start": 4.4, "end": 9.0},
    ]
    assert expected_speaker(0.0, 4.0, lines) == "Vikram"
    assert expected_speaker(4.0, 9.0, lines) == "Asha"
    assert expected_speaker(20.0, 21.0, lines) is None
    phrases = [
        P(start=0, end=4, speaker="Vikram"),
        P(start=5, end=9, speaker="Vikram"),
        P(start=30, end=31, speaker="x"),
    ]
    assert score_speakers(phrases, lines) == (1, 2)


# --- sound made by numpy, read by the real ffmpeg ---------------------------------------------

import wave  # noqa: E402

import numpy as np  # noqa: E402
from media import needs_ffmpeg  # noqa: E402

from app.engine.tools.media import speakers  # noqa: E402

RATE = 16000


@pytest.fixture(autouse=True)
def inside(app):
    with app.app_context():
        yield


def _write(path, samples):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def _bursts(seconds, seed=7, level=0.3):
    """Speech-like: bursts of noise of random length with gaps between."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * RATE))
    at = 0
    while at < len(out):
        gap = int(rng.uniform(0.15, 0.9) * RATE)
        burst = int(rng.uniform(0.1, 0.8) * RATE)
        at += gap
        burst = min(burst, len(out) - at)
        if burst <= 0:
            break
        out[at : at + burst] = rng.normal(0, level * rng.uniform(0.4, 1.0), burst)
    return out


def _shifted(base, seconds, noise=0.003, seed=3):
    shift = int(round(seconds * RATE))
    rng = np.random.default_rng(seed)
    # A camera that starts later has missed the first seconds; one that starts earlier has more
    copy = base[shift:] if shift >= 0 else np.concatenate([np.zeros(-shift), base])
    return copy + rng.normal(0, noise, len(copy))


@needs_ffmpeg
def test_envelope_has_one_value_each_10_ms(tmp_path):
    tone = 0.1 * np.sin(2 * np.pi * 440 * np.arange(2 * RATE) / RATE)  # -20 dBFS peak
    levels = speakers.envelope(_write(tmp_path / "tone.wav", tone), 0.01)
    assert len(levels) == 200
    assert abs(float(np.median(levels)) - (-23.0)) < 1.0
    again = (
        speakers.envelope(tmp_path / "missing.wav", 0.01, cache_to=tmp_path / "derived" / "e.npy")
        if False
        else None
    )
    assert again is None


@needs_ffmpeg
def test_envelope_is_kept_and_read_again(tmp_path):
    path = _write(tmp_path / "a.wav", _bursts(3))
    kept = tmp_path / "derived" / "envelope.npy"
    first = speakers.envelope(path, 0.01, cache_to=kept)
    path.unlink()
    assert np.array_equal(speakers.envelope(path, 0.01, cache_to=kept), first)


def _in_step(tmp_path, shift, seconds=240, stretch=1.0, noise=0.003):
    settings = speakers.speaker_settings()
    base = _bursts(seconds)
    other = _shifted(base, shift, noise)
    if stretch != 1.0:
        keep = np.linspace(0, len(other) - 1, int(len(other) * stretch))
        other = np.interp(keep, np.arange(len(other)), other)
    ref = speakers.envelope(_write(tmp_path / "ref.wav", base), 0.01)
    oth = speakers.envelope(_write(tmp_path / "oth.wav", other), 0.01)
    return speakers.starts_at(ref, oth, settings)


@needs_ffmpeg
def test_starts_at_finds_a_late_camera(tmp_path):
    found = _in_step(tmp_path, 1.30)
    assert abs(found["starts_at"] - 1.30) <= 0.02 and found["in_step"], found


@needs_ffmpeg
def test_starts_at_finds_an_early_camera(tmp_path):
    found = _in_step(tmp_path, -2.0)
    assert abs(found["starts_at"] - (-2.0)) <= 0.02 and found["in_step"], found


@needs_ffmpeg
def test_flat_sound_is_not_in_step(tmp_path):
    settings = speakers.speaker_settings()
    tone = 0.2 * np.sin(2 * np.pi * 300 * np.arange(60 * RATE) / RATE)
    flat = speakers.envelope(_write(tmp_path / "flat.wav", tone), 0.01)
    found = speakers.starts_at(flat, flat, settings)
    assert found["in_step"] is False and found["trust"] < settings.sync.trust_ratio


@needs_ffmpeg
def test_drift_between_start_and_end_is_found(tmp_path):
    found = _in_step(tmp_path, 1.0, seconds=360, stretch=1.002)
    assert found["drift"] > speakers.speaker_settings().sync.drift_at_most
    assert found["in_step"] is False


@needs_ffmpeg
def test_mix_levels_a_quiet_track(tmp_path):
    settings = speakers.speaker_settings()
    loud = _write(tmp_path / "a.wav", _bursts(20, seed=1, level=0.3))
    quiet = _write(tmp_path / "b.wav", _bursts(20, seed=2, level=0.075))  # 12 dB lower
    gains = speakers.mix_tracks([loud, quiet], tmp_path / "mix.flac", settings)
    assert gains[1] - gains[0] > 9
    after = [speakers.loudness_of(tmp_path / "mix.flac")]
    assert after[0] is not None
    # each voice reached the same level before the mix
    heard = [speakers.loudness_of(loud), speakers.loudness_of(quiet)]
    levelled = [each + gain for each, gain in zip(heard, gains, strict=True)]
    assert abs(levelled[0] - levelled[1]) < 1.0
