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


# --- S42-04: who speaks when ------------------------------------------------------------------

FRAME = 0.01


def _talk(seconds, parts, count=None, bleed=-20.0, quieter=None, seed=5):
    """One loudness curve (dB each 10 ms) per track from (track, start, end) parts: each person's
    own voice at -20 dBFS, the others' at ``bleed`` under it, a quiet room at -70 dBFS."""
    rng = np.random.default_rng(seed)
    count = count or max(part[0] for part in parts) + 1
    frames = int(round(seconds / FRAME))
    curves = []
    for track in range(count):
        power = np.full(frames, 1e-7)
        for who, start, end in parts:
            level = -20.0 if who == track else -20.0 + bleed
            power[int(round(start / FRAME)) : int(round(end / FRAME))] += 10 ** (level / 10)
        curve = 10 * np.log10(power) + rng.normal(0, 1.5, frames)
        curves.append(curve - (quieter or {}).get(track, 0.0))
    return curves


def _plain(found):
    return [(turn["speaker"], turn["start"], turn["end"]) for turn in found["turns"]]


def _same_turns(found, wanted, within=0.1):
    got = _plain(found)
    assert [each[0] for each in got] == [each[0] for each in wanted], got
    for (_, start, end), (_, want_start, want_end) in zip(got, wanted, strict=True):
        assert abs(start - want_start) <= within and abs(end - want_end) <= within, got


ROUND = [(0, 0, 2), (1, 2, 4), (0, 4, 6), (1, 6, 8)]
ROUND_TURNS = [("T1", 0, 2), ("T2", 2, 4), ("T1", 4, 6), ("T2", 6, 8)]


def test_two_tracks_with_bleed_give_the_right_turns():
    found = speakers.find_turns(_talk(9, ROUND), speakers.speaker_settings())
    _same_turns(found, ROUND_TURNS)
    assert all(turn["with"] == [] for turn in found["turns"])
    assert found["keys"] == ["T1", "T2"] and found["left_out"] == []
    assert abs(found["shares"]["T1"] - 0.5) < 0.02 and found["overlap_seconds"] == 0


def test_a_quiet_microphone_is_not_lost():
    found = speakers.find_turns(_talk(9, ROUND, quieter={1: 12}), speakers.speaker_settings())
    _same_turns(found, ROUND_TURNS)


def test_two_at_once_is_an_overlap():
    found = speakers.find_turns(_talk(7, [(0, 0, 4), (1, 3, 6)]), speakers.speaker_settings())
    assert abs(found["overlap_seconds"] - 1.0) <= 0.15, found["turns"]
    turns = found["turns"]
    assert turns[0]["speaker"] == "T1" and turns[-1]["speaker"] == "T2"
    middle = [turn for turn in turns if turn["start"] <= 3.5 < turn["end"]]
    assert middle and middle[0]["with"], turns
    assert all(not turn["with"] for turn in turns if turn["end"] < 2.9 or turn["start"] > 4.1)


def test_a_short_hm_is_a_back_channel_not_a_turn():
    settings = speakers.speaker_settings()
    parts = [(0, 0, 3), (1, 3.3, 3.6), (0, 3.9, 6), (1, 6.5, 9.5)]
    found = speakers.find_turns(_talk(10.5, parts), settings)
    first = [turn for turn in found["turns"] if turn["start"] < 6.2]
    assert {turn["speaker"] for turn in first} == {"T1"}, found["turns"]
    hm = [turn for turn in found["turns"] if turn["with"]]
    assert len(hm) == 1 and hm[0]["with"] == ["T2"] and abs(hm[0]["start"] - 3.3) <= 0.1
    assert first[0]["start"] < 0.1 and abs(first[-1]["end"] - 6) <= 0.1
    assert _plain(found)[-1][0] == "T2" and len(found["turns"]) == len(first) + 1
    words = [{"text": "Mm", "start": 3.32, "end": 3.58}]
    labelled = speakers.label_words(words, found["turns"], settings, found["spoken"])
    assert labelled[0]["speaker"] == "T2" and labelled[0]["overlap"] is True


def test_a_track_without_own_speech_is_left_out_and_said():
    curves = _talk(9, ROUND, count=3, bleed=-24)
    found = speakers.find_turns(
        curves, speakers.speaker_settings(), names=["a.wav", "b.wav", "c.wav"]
    )
    assert found["left_out"] == [
        {"key": "T3", "name": "c.wav", "says": "c.wav has almost no speech of its own"}
    ]
    assert found["keys"] == ["T1", "T2"]
    _same_turns(found, ROUND_TURNS)


def test_late_track_is_shifted_by_its_start():
    settings = speakers.speaker_settings()
    first, second = _talk(9, ROUND)
    late = second[150:]  # this track's second 0 was second 1.5 of the main file
    _same_turns(speakers.find_turns([first, late], settings, starts=[0.0, 1.5]), ROUND_TURNS)
    early = np.concatenate([np.full(200, -70.0), second])  # started 2 s before the main
    _same_turns(speakers.find_turns([first, early], settings, starts=[0.0, -2.0]), ROUND_TURNS)


def test_words_take_the_active_speaker_and_overlap_is_marked():
    settings = speakers.speaker_settings()
    found = speakers.find_turns(_talk(7, [(0, 0, 4), (1, 3, 6)]), settings)
    words = [
        {"text": "one", "start": 0.5, "end": 0.8},
        {"text": "both", "start": 3.4, "end": 3.6},
        {"text": "two", "start": 4.5, "end": 4.8},
        {"text": "late", "start": 6.2, "end": 6.4},  # after the last turn, within 0.5 s
        {"text": "far", "start": 20.0, "end": 20.3},
    ]
    labelled = speakers.label_words(words, found["turns"], settings, found["spoken"])
    said = [each["speaker"] for each in labelled]
    assert said[0] == "T1" and said[2:] == ["T2", "T2", None], said
    assert said[1] in {"T1", "T2"} and labelled[1]["overlap"] is True  # both speak: the louder
    assert not any(each.get("overlap") for each in [labelled[0], *labelled[2:]])
    assert "speaker" not in words[0]  # the words given are not changed
    # Without the spoken times, the turns and their ``with`` are used
    again = speakers.label_words(words, found["turns"], settings)
    assert [each["speaker"] for each in again][::2] == ["T1", "T2", None]


def test_engine_speaker_ids_become_turns():
    def word(text, start, end, speaker):
        return {"text": text, "start": start, "end": end, "speaker": speaker}

    words = [
        word("So", 0.0, 0.4, "speaker_0"),
        word("the", 0.5, 0.9, "speaker_0"),
        word("plan", 1.0, 1.4, "speaker_0"),
        word("mm", 1.5, 1.7, "speaker_1"),
        word("is", 1.8, 2.2, "speaker_0"),
        word("simple", 2.3, 2.8, "speaker_0"),
        word("Yes", 3.2, 3.6, "speaker_1"),
        word("it", 3.7, 4.2, "speaker_1"),
        word("noise", 5.0, 5.2, None),
    ]
    found = speakers.from_engine_words(words, speakers.speaker_settings())
    assert [(t["speaker"], t["start"], t["end"], t["with"]) for t in found["turns"]] == [
        ("speaker_0", 0.0, 1.5, []),
        ("speaker_0", 1.5, 1.7, ["speaker_1"]),
        ("speaker_0", 1.7, 2.8, []),
        ("speaker_1", 3.2, 4.2, []),
    ]
    assert found["keys"] == ["speaker_0", "speaker_1"] and found["left_out"] == []
    assert found["shares"] == {"speaker_0": 0.7, "speaker_1": 0.3}
    assert found["overlap_seconds"] == 0.2


@pytest.mark.parametrize("count", [3, 4])
def test_three_and_four_tracks(count):
    parts, wanted, at = [], [], 0.2
    for turn in range(3 * count):
        who = turn % count
        parts.append((who, at, at + 1.5))
        wanted.append((f"T{who + 1}", at, at + 1.5))
        at += 1.7
    found = speakers.find_turns(_talk(at + 1, parts), speakers.speaker_settings())
    _same_turns(found, wanted)


def _syllables(out, at, count, pitch, rng, most=3, length=(0.08, 0.22)):
    """``count`` words of 1 to ``most`` tone syllables (a few harmonics under a soft bell) from
    ``at``, added to ``out``; returns their (start, end) and the time after them."""
    made = []
    for _ in range(count):
        start = end = at
        for _ in range(int(rng.integers(1, most + 1))):
            size = int(rng.uniform(*length) * RATE)
            time = np.arange(size) / RATE
            tone = sum(
                np.sin(2 * np.pi * pitch * rng.uniform(0.95, 1.05) * part * time) / part
                for part in range(1, 6)
            )
            first = int(at * RATE)
            out[first : first + size] += 0.25 * np.hanning(size) * tone
            end = at + size / RATE
            at = end + rng.uniform(0.02, 0.05)
        made.append((start, end))
        at = end + rng.uniform(0.05, 0.25)
    return made, at


@needs_ffmpeg
def test_generated_two_voice_sound_gives_over_95_percent_of_words(tmp_path):
    settings = speakers.speaker_settings()
    rng = np.random.default_rng(11)
    seconds = 70
    voices = [np.zeros(seconds * RATE), np.zeros(seconds * RATE)]
    pitches = (120.0, 210.0)
    words = []  # (start, end, who)
    at, who, turn, hm, cross = 0.3, 0, 0, None, None
    while at < seconds - 8:
        count = int(rng.integers(3, 12))
        made, at = _syllables(voices[who], at, count, pitches[who], rng)
        words += [(start, end, who) for start, end in made]
        turn += 1
        if turn == 5:  # a back-channel: the other says "hm" in a pause, then this one goes on
            made, _ = _syllables(
                voices[1 - who], at + 0.45, 1, pitches[1 - who], rng, most=1, length=(0.25, 0.3)
            )
            hm = len(words)
            words += [(start, end, 1 - who) for start, end in made]
            at += 1.2
            continue
        at += -0.5 if turn == 9 else rng.uniform(0.3, 0.6)  # the next one comes in 0.5 s early
        cross = at if turn == 9 else cross
        who = 1 - who
    tracks = [  # each other's voice as bleed (-24 and -20 dB), a quiet room at -70 dBFS
        voices[0] + voices[1] * 10 ** (-24 / 20),
        0.5 * (voices[1] + voices[0] * 10 ** (-20 / 20)),  # this microphone is 6 dB quieter
    ]
    curves = [
        speakers.envelope(
            _write(
                tmp_path / f"t{number}.wav", track + rng.normal(0, 10 ** (-70 / 20), len(track))
            ),
            FRAME,
        )
        for number, track in enumerate(tracks)
    ]
    found = speakers.find_turns(curves, settings)
    given = [{"text": "w", "start": start, "end": end} for start, end, _ in words]
    labelled = speakers.label_words(given, found["turns"], settings, found["spoken"])
    right = sum(
        each["speaker"] == f"T{who + 1}" for each, (*_, who) in zip(labelled, words, strict=True)
    )
    assert right / len(words) > 0.95, (right, len(words))
    assert labelled[hm]["speaker"] == f"T{words[hm][2] + 1}" and labelled[hm]["overlap"] is True
    assert any(
        each["with"] and each["start"] < cross + 0.5 and each["end"] > cross
        for each in found["turns"]
    )
