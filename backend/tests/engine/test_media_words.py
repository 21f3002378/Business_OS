"""S37-06: the words of a speech. The fake, the switch for ElevenLabs, and the choice of model."""

import uuid
from types import SimpleNamespace

import pytest
from media import clip, needs_ffmpeg

from app.core.history import Actor
from app.engine.tools import jobs
from app.engine.tools.media import consent, machines, prepare, store, transcribe, uploads
from app.extensions import db
from app.models.media import MediaTranscript

USER = Actor(kind="user", id="test")
WORDS = [
    transcribe.Word("Hello", 0.1, 0.5, 0.98),
    transcribe.Word("everybody", 0.6, 1.2, 0.91),
]


def _word(text, kind, start, end, logprob, speaker=None):
    return {"text": text, "type": kind, "start": start, "end": end, "logprob": logprob,
            "speaker_id": speaker}  # fmt: skip


SCRIBE_ANSWER = {
    "language_code": "en",
    "language_probability": 0.99,
    "text": "um Hello there",
    "audio_duration_secs": 12.5,
    "words": [
        _word("um", "word", 0.0, 0.2, -0.2, "s0"),
        _word(" ", "spacing", 0.2, 0.3, 0, "s0"),
        _word("(laughter)", "audio_event", 0.3, 0.9, 0),
        _word("Hello", "word", 1.0, 1.4, 0.0, "s1"),
    ],
}


@pytest.fixture
def keyed(app, monkeypatch):
    monkeypatch.setitem(app.config, "ELEVENLABS_API_KEY", "sk-test-not-real")


def test_the_fake_answers_from_its_fixture_and_asks_nobody(tmp_path):
    made = transcribe.FakeTranscriber(WORDS).transcribe(tmp_path / "x.wav", "hi")
    assert (made.engine, made.language, [each.text for each in made.words]) == (
        "fake",
        "hi",
        ["Hello", "everybody"],
    )


def test_scribe_words_keep_fillers_and_speakers_and_leave_out_spacing_and_sounds():
    made = transcribe.ElevenLabsTranscriber("k", "scribe_v2").parse(SCRIBE_ANSWER)
    assert [(each.text, each.speaker) for each in made.words] == [("um", "s0"), ("Hello", "s1")]
    assert made.words[0].confidence == pytest.approx(0.819, abs=0.001)
    assert made.words[1].confidence == 1.0
    assert made.seconds == 12.5 and made.language == "en"


def test_the_request_to_scribe_follows_the_reference_and_is_sent_by_the_fake_here(tmp_path):
    seen = {}

    def post(url, **options):
        seen.update(url=url, **options)
        return SimpleNamespace(status_code=200, json=lambda: SCRIBE_ANSWER)

    sound = tmp_path / "audio.wav"
    sound.write_bytes(b"RIFF")
    transcribe.ElevenLabsTranscriber("secret", "scribe_v2", post=post).transcribe(sound, "en")

    assert seen["url"] == "https://api.elevenlabs.io/v1/speech-to-text"
    assert seen["headers"] == {"xi-api-key": "secret"}
    assert seen["data"]["model_id"] == "scribe_v2" and seen["data"]["no_verbatim"] == "false"
    assert seen["data"]["diarize"] == "true" and seen["data"]["language_code"] == "en"


def test_an_error_from_scribe_is_a_sentence_without_the_key(tmp_path):
    sound = tmp_path / "a.wav"
    sound.write_bytes(b"RIFF")
    bad = transcribe.ElevenLabsTranscriber(
        "sk-secret", "m", post=lambda *a, **k: SimpleNamespace(status_code=401, json=dict)
    )
    with pytest.raises(jobs.JobFailed) as caught:
        bad.transcribe(sound, None)
    assert "401" in str(caught.value) and "sk-secret" not in str(caught.value)


def test_without_a_key_elevenlabs_is_off_and_never_chosen(company_id, app):
    assert not consent.key_is_set()
    with pytest.raises(jobs.JobFailed) as caught:
        transcribe.choose(company_id, "elevenlabs")
    assert "no key" in str(caught.value)
    assert consent.consent_of(company_id).needed is False
    assert consent.consent_of(company_id).line is None


def real(company_id):
    from app.models.company import Company

    company = db.session.get(Company, company_id)
    company.is_sample = False
    db.session.commit()


def test_a_real_company_needs_the_owners_yes_before_elevenlabs(company_id, keyed):
    real(company_id)
    state = consent.consent_of(company_id)
    assert state.needed and not state.agreed and "ElevenLabs" in state.line
    with pytest.raises(jobs.JobFailed) as caught:
        transcribe.choose(company_id, "elevenlabs")
    assert "owner's yes" in str(caught.value)

    consent.agree(company_id, state.version, actor=USER)
    assert isinstance(transcribe.choose(company_id, "elevenlabs"), transcribe.ElevenLabsTranscriber)

    consent.withdraw(company_id, actor=USER)
    assert not consent.may_send_sound(company_id)


def test_a_yes_to_an_old_text_is_refused(company_id, keyed):
    real(company_id)
    with pytest.raises(Exception) as caught:
        consent.agree(company_id, 99, actor=USER)
    assert "changed" in str(caught.value)


def test_a_sample_company_needs_no_yes_but_still_needs_the_key(company_id, keyed):
    assert consent.may_send_sound(company_id) is True


def test_the_model_follows_the_machine(app, ctx, monkeypatch):
    monkeypatch.setitem(app.config, "WHISPER_MODEL", "auto")
    monkeypatch.setattr(machines, "_gpu", lambda: None)
    assert transcribe.whisper_model_here() == "small"
    monkeypatch.setattr(machines, "_gpu", lambda: {"name": "x", "memory_mb": 12000})
    assert transcribe.whisper_model_here() == "large-v3"
    monkeypatch.setattr(machines, "_gpu", lambda: {"name": "x", "memory_mb": 2000})
    assert transcribe.whisper_model_here() == "small"
    monkeypatch.setitem(app.config, "WHISPER_MODEL", "medium")
    assert transcribe.whisper_model_here() == "medium"


def test_the_whisper_choice_uses_the_python_of_its_own_when_one_is_set(
    company_id, app, monkeypatch
):
    monkeypatch.setitem(app.config, "WHISPER_PYTHON", "C:/other/python.exe")
    chosen = transcribe.choose(company_id)
    assert isinstance(chosen, transcribe.WhisperTranscriber) and chosen._python.endswith(
        "python.exe"
    )


@needs_ffmpeg
def test_the_job_keeps_the_words_of_a_file(app, company_id, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    media = uploads.add_local(
        company_id,
        clip(tmp_path / "a.mp4", seconds=1),
        owner_type="order",
        owner_id=uuid.uuid4(),
        role="main",
        actor=USER,
    )
    settings = {"file_id": str(media.id)}
    with pytest.raises(jobs.JobFailed) as early:
        transcribe.words(company_id, uuid.uuid4(), settings)
    assert "not made yet" in str(early.value)

    prepare.audio(company_id, uuid.uuid4(), settings)
    monkeypatch.setattr(transcribe, "choose", lambda *_: transcribe.FakeTranscriber(WORDS))
    done = transcribe.words(company_id, uuid.uuid4(), settings)

    assert (done["words"], done["engine"]) == (2, "fake")
    saved = db.session.get(MediaTranscript, uuid.UUID(done["transcript_id"]))
    assert saved.words[0]["text"] == "Hello" and saved.file_id == media.id
    assert transcribe.latest(company_id, media).id == saved.id
    assert store.derived_dir(media).exists()


def test_auto_takes_elevenlabs_only_for_a_file_that_wants_speakers_and_may_be_sent(
    company_id, keyed
):
    real(company_id)
    wanting = SimpleNamespace(attributes={"speakers_wanted": True})
    plain_file = SimpleNamespace(attributes={})
    # No yes of the owner: the words are written here, as always
    assert isinstance(transcribe.choose(company_id, "auto", wanting), transcribe.WhisperTranscriber)
    state = consent.consent_of(company_id)
    consent.agree(company_id, state.version, actor=USER)
    assert isinstance(
        transcribe.choose(company_id, "auto", wanting), transcribe.ElevenLabsTranscriber
    )
    assert isinstance(
        transcribe.choose(company_id, "auto", plain_file), transcribe.WhisperTranscriber
    )
    assert isinstance(transcribe.choose(company_id, "auto"), transcribe.WhisperTranscriber)
