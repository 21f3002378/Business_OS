"""S43-04: the voice engines. No real model and no real service is ever called here."""

import json
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest
from media import needs_ffmpeg

from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import machines, voice
from app.engine.tools.media.voice import ConsentedSample, ElevenLabsVoice, Line, LocalVoice


def _sample(tmp_path) -> ConsentedSample:
    path = tmp_path / "sample.wav"
    voice.FakeVoice().speak([Line("S", "hello there my friend")], "en", None, tmp_path / "s")
    path.write_bytes((tmp_path / "s" / "S.wav").read_bytes())
    return ConsentedSample(path=path, speaker="Asha", consent_id="12345678-aaaa")


def test_fake_voice_makes_one_file_a_line_with_a_length_by_letters(tmp_path):
    made = voice.FakeVoice().speak(
        [Line("L1", "abc de"), Line("L2", "abcdefghij")], "en", None, tmp_path
    )
    assert [each.id for each in made.lines] == ["L1", "L2"]
    short, long = (each.seconds for each in made.lines)
    assert long > short > 0.3
    assert made.watermarked is None and made.engine == "fake"
    with wave.open(str(made.lines[0].path)) as handle:
        assert handle.getframerate() == voice.RATE


def test_local_voice_runs_the_script_once_and_reads_its_line(tmp_path):
    calls = []

    def fake_run(command, **more):
        calls.append(command)
        job = json.loads(Path(command[-1]).read_text(encoding="utf-8"))
        lines = []
        for each in job["lines"]:
            made = voice.FakeVoice().speak([Line(each["id"], each["text"])], "en", None, tmp_path)
            lines.append(
                {
                    "id": each["id"],
                    "file": str(made.lines[0].path),
                    "seconds": made.lines[0].seconds,
                }
            )
        out = {"engine": "chatterbox", "model": "repo@v3", "device": "cpu", "lines": lines,
               "watermarked": True}  # fmt: skip
        return SimpleNamespace(returncode=0, stdout="noise\n" + json.dumps(out), stderr="")

    engine = LocalVoice("python-of-the-voice", "cpu", run=fake_run)
    made = engine.speak([Line("L1", "one"), Line("L2", "two two")], "hi", None, tmp_path / "w")
    assert len(calls) == 1 and calls[0][0] == "python-of-the-voice"
    job = json.loads((tmp_path / "w" / "job.json").read_text(encoding="utf-8"))
    assert job["language"] == "hi" and job["sample"] is None and job["device"] == "cpu"
    assert made.watermarked is True and made.model == "repo@v3" and len(made.lines) == 2


def test_standard_voice_passes_no_sample_and_a_copy_passes_the_path(tmp_path):
    seen = []

    def fake_run(command, **more):
        job = json.loads(Path(command[-1]).read_text(encoding="utf-8"))
        seen.append(job["sample"])
        return SimpleNamespace(
            returncode=0, stdout=json.dumps({"lines": [], "watermarked": None}), stderr=""
        )

    engine = LocalVoice("py", "cpu", run=fake_run)
    engine.speak([Line("A", "x")], "en", None, tmp_path / "a")
    sample = _sample(tmp_path)
    engine.speak([Line("A", "x")], "en", sample, tmp_path / "b")
    assert seen == [None, str(sample.path)]


def test_local_voice_failure_says_the_last_error_line(tmp_path):
    def broken(command, **more):
        return SimpleNamespace(returncode=1, stdout="", stderr="Trace\nOutOfMemoryError: no room")

    with pytest.raises(JobFailed, match="OutOfMemoryError: no room"):
        LocalVoice("py", "cpu", run=broken).speak([Line("A", "x")], "en", None, tmp_path)


@needs_ffmpeg
def test_elevenlabs_makes_a_copy_once_and_counts_characters(ctx, tmp_path):
    sample = _sample(tmp_path)
    mp3 = tmp_path / "say.mp3"
    from app.engine.tools.media import ffmpeg

    ffmpeg.run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=300", "-t", "1", str(mp3)])
    posts, remembered = [], []

    def post(url, **more):
        posts.append((url, more))
        if url.endswith("/voices/add"):
            return SimpleNamespace(status_code=200, json=lambda: {"voice_id": "V9"})
        return SimpleNamespace(status_code=200, content=mp3.read_bytes())

    engine = ElevenLabsVoice(
        "KEY", tts_model="m1", post=post, remember=lambda consent, vid: remembered.append(vid)
    )
    made = engine.speak([Line("L1", "Hello"), Line("L2", "World")], "en", sample, tmp_path / "out")
    urls = [each[0] for each in posts]
    assert urls[0].endswith("/voices/add") and urls[1].endswith("/text-to-speech/V9")
    assert posts[0][1]["headers"] == {"xi-api-key": "KEY"} and posts[0][1]["files"]
    assert (
        posts[1][1]["json"]["next_text"] == "World" and "previous_text" not in posts[1][1]["json"]
    )
    assert (
        posts[2][1]["json"]["previous_text"] == "Hello" and posts[2][1]["json"]["model_id"] == "m1"
    )
    assert made.characters == 10 and remembered == ["V9"]
    # A copy already made is not made again
    again = ConsentedSample(sample.path, "Asha", sample.consent_id, voice_id="V9")
    posts.clear()
    engine.speak([Line("L1", "Hello")], "en", again, tmp_path / "out2")
    assert all("/voices/add" not in each[0] for each in posts)


def test_elevenlabs_standard_voice_needs_its_id(tmp_path):
    engine = ElevenLabsVoice("KEY", post=lambda *a, **k: None)
    with pytest.raises(JobFailed, match="ELEVENLABS_STANDARD_VOICE_ID"):
        engine.speak([Line("A", "x")], "en", None, tmp_path)


def test_voice_engine_off_refuses_with_a_sentence(app, studio, monkeypatch):
    monkeypatch.setitem(app.config, "VOICE_ENGINE", "off")
    with pytest.raises(JobFailed, match="switched off"):
        voice.choose(studio.company_id)


def test_elevenlabs_needs_the_key_and_the_owners_yes_to_text_2(app, studio, monkeypatch):
    monkeypatch.setitem(app.config, "VOICE_ENGINE", "elevenlabs")
    monkeypatch.setitem(app.config, "ELEVENLABS_API_KEY", "KEY")
    monkeypatch.setattr(machines, "gather_info", lambda: {"voice_local": False})
    company = studio.company
    company.is_sample = False
    company.settings = {**company.settings, "elevenlabs_agreement": {"version": 1}}
    from app.extensions import db

    db.session.commit()
    with pytest.raises(JobFailed, match="owner's yes"):
        voice.choose(studio.company_id)
    company.settings = {**company.settings, "elevenlabs_agreement": {"version": 2}}
    db.session.commit()
    assert voice.choose(studio.company_id).name == "elevenlabs"


def test_nothing_set_up_says_so(app, studio, monkeypatch):
    monkeypatch.setitem(app.config, "VOICE_ENGINE", "auto")
    monkeypatch.setitem(app.config, "ELEVENLABS_API_KEY", "")
    monkeypatch.setattr(machines, "gather_info", lambda: {"voice_local": False})
    with pytest.raises(JobFailed, match="No voice engine"):
        voice.choose(studio.company_id)


def test_voice_local_needs_the_package_and_the_weights(app, ctx, tmp_path, monkeypatch):
    from app.engine.tools.media.voice_settings import voice_settings

    local = voice_settings().local
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    monkeypatch.setitem(app.config, "VOICE_PYTHON", "py")
    monkeypatch.setattr(machines, "_python_has", lambda python, module: module == "chatterbox")
    assert machines.gather_info()["voice_local"] is False
    snap = tmp_path / "hub" / f"models--{local.repo.replace('/', '--')}" / "snapshots" / "abc"
    snap.mkdir(parents=True)
    for name in local.files:
        (snap / name).write_text("x")
    assert machines.gather_info()["voice_local"] is True
    assert "voice_copy" in machines.derive_can({"voice_local": True, "ffmpeg": "x"})
    assert "voice_copy" not in machines.derive_can(
        {"voice_local": True, "ffmpeg": "x", "voice_engine": "off"}
    )


# --- The sample for a copy (S43-05) ----------------------------------------


def _speechlike(seconds, seed, level=0.15, gaps=True):
    import numpy as np

    rng = np.random.default_rng(seed)
    rate = voice.ANALYSIS_RATE
    out = np.zeros(int(seconds * rate))
    at = int(0.3 * rate)
    while at < len(out) - rate:
        burst = int(rng.uniform(0.4, 1.2) * rate)
        out[at : at + burst] = rng.normal(0, level, burst)
        at += burst + (int(rng.uniform(0.15, 0.4) * rate) if gaps else 0)
    return out


def _levels(samples):
    import numpy as np

    size = round(voice.ANALYSIS_RATE * voice.FRAME_SECONDS)
    frames = len(samples) // size
    blocks = samples[: frames * size].reshape(frames, size)
    return (
        20 * np.log10(np.sqrt((blocks**2).mean(axis=1)) + 1e-9),
        20 * np.log10(np.abs(blocks).max(axis=1) + 1e-9),
    )


def test_the_clean_window_is_picked_over_a_noisy_one():
    import numpy as np

    clean = _speechlike(14, 1)
    # A noisy room: the same speech on top of steady noise that fills the pauses
    noise = np.random.default_rng(9).normal(0, 0.05, 16000 * 14)
    noisy = _speechlike(14, 2) * 0.5 + noise
    samples = np.concatenate([noisy, clean])
    levels, peaks = _levels(samples)
    pick = voice.pick_sample(levels, peaks)
    assert pick.clean and pick.start >= 13.5
    assert voice_least() <= pick.end - pick.start <= voice_most() + 0.01


def voice_least():
    from app.engine.tools.media.voice_settings import voice_settings

    return voice_settings().sample.least_seconds


def voice_most():
    from app.engine.tools.media.voice_settings import voice_settings

    return voice_settings().sample.most_seconds


def test_a_clipped_window_is_never_picked():
    samples = _speechlike(14, 3)
    samples[8000:8100] = 1.0
    levels, peaks = _levels(samples)
    pick = None
    try:
        pick = voice.pick_sample(levels, peaks)
    except JobFailed:
        return  # refused with a sentence: also right
    assert not (pick.start <= 0.5 <= pick.end and pick.clean)


def test_music_without_gaps_is_not_clean():
    import numpy as np

    steady = 0.3 * np.sin(2 * np.pi * 220 * np.arange(16000 * 14) / 16000)
    levels, peaks = _levels(steady)
    pick = voice.pick_sample(levels, peaks)
    assert not pick.clean and pick.note == voice.NOT_CLEAN


def test_a_short_recording_is_refused_with_a_sentence():
    levels, peaks = _levels(_speechlike(4, 4))
    with pytest.raises(JobFailed, match="too short"):
        voice.pick_sample(levels, peaks)


@needs_ffmpeg
def test_a_sample_is_cut_from_a_real_file(ctx, tmp_path):
    import numpy as np

    source = tmp_path / "say.wav"
    samples = (_speechlike(16, 5) * 32767).astype("<i2")
    with wave.open(str(source), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(voice.ANALYSIS_RATE)
        out.writeframes(np.asarray(samples).tobytes())
    levels, peaks = voice.levels_and_peaks(source)
    pick = voice.pick_sample(levels, peaks)
    made = voice.cut_sample(source, pick, tmp_path / "sample.wav")
    assert made.exists() and abs(voice._seconds_of(made) - (pick.end - pick.start)) < 0.1
