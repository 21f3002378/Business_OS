"""S43-06: the shots, the doubts and the voice of a narrated video. The voice engine is the fake
one; no real model or service is called."""

import wave

import numpy as np
import pytest
from media import clip, needs_ffmpeg, picture
from sqlalchemy import select

from app.core.history import Actor
from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import store, uploads, voice
from app.engine.tools.media.voice import FakeVoice
from app.extensions import db
from app.models.company import CompanyPack
from app.models.history import AuditEntry
from app.packs.client_work.models import OrderDetail
from app.packs.video import cutting, narrated, voice_consents
from app.packs.video.models import VideoCut

USER = Actor(kind="user", id="1")
LINES = [
    {"id": "L01", "text": "A small shop opened on our street."},
    {"id": "L02", "text": "Every morning the tea was ready."},
    {"id": "L03", "text": "Now the street has a story."},
]


def _speech(path, seconds=14, seed=1):
    rng = np.random.default_rng(seed)
    rate = 16000
    samples = np.zeros(int(seconds * rate))
    at = int(0.3 * rate)
    while at < len(samples) - rate:
        burst = int(rng.uniform(0.4, 1.2) * rate)
        samples[at : at + burst] = rng.normal(0, 0.15, burst)
        at += burst + int(rng.uniform(0.15, 0.4) * rate)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes((samples * 32767).astype("<i2").tobytes())
    return path


@pytest.fixture
def desk(studio, app, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(voice, "choose", lambda company_id, wanted_copy=True: FakeVoice())
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="entered"
        )
    )
    enquiry = studio.enquiry()

    def brief(**values):
        details = {
            "kind": "story",
            "narrator": "copy_of_own_voice",
            "narrator_name": "Asha",
            "narration_language": "en",
            "rights_ok": True,
            "story_or_script": "A shop on our street. Tea every morning.",
        } | values
        db.session.add(
            OrderDetail(
                company_id=studio.company_id,
                enquiry_id=enquiry.id,
                form_key="order_video",
                form_version=3,
                details={k: {"words": str(v), "value": v} for k, v in details.items()},
                missing=[],
                questions={},
                state="complete",
                texts_hash="x",
                data_origin="entered",
            )
        )
        db.session.commit()

    def valid_consent():
        path = _speech(tmp_path / "say.wav")
        made = uploads.add_local(
            studio.company_id,
            path,
            owner_type=voice_consents.OWNER_TYPE,
            owner_id=enquiry.contact_id,
            role="voice",
            actor=USER,
        )
        row = voice_consents.recorded(
            studio.company_id, enquiry.contact_id, made.id, "Asha", "en", actor=USER
        )
        voice_consents.check(studio.company_id, row.id, actor=USER)
        return row

    def approved_cut(**plan):
        cut = VideoCut(
            company_id=studio.company_id,
            enquiry_id=enquiry.id,
            round=1,
            version=1,
            state="approved",
            choice={"lines": LINES},
            plan={"text": "3 lines", **plan},
            data_origin="entered",
        )
        db.session.add(cut)
        db.session.commit()
        return cut

    class Desk:
        pass

    found = Desk()
    found.studio, found.enquiry, found.tmp = studio, enquiry, tmp_path
    found.brief, found.valid_consent, found.approved_cut = brief, valid_consent, approved_cut
    found.run = lambda job: job(studio.company_id, None, {"enquiry_id": str(enquiry.id)})
    return found


def _refusals(company_id):
    return [
        each.details["reason"]
        for each in db.session.scalars(
            select(AuditEntry).where(
                AuditEntry.company_id == company_id, AuditEntry.action == "video.voice_refused"
            )
        )
    ]


@needs_ffmpeg
def test_voice_job_without_consent_is_refused_and_audited(desk):
    desk.brief()
    desk.approved_cut(voice="copy")
    with pytest.raises(Exception, match="no voice consent"):
        desk.run(narrated.voice_job)
    assert _refusals(desk.studio.company_id) == ["no_consent"]


@needs_ffmpeg
def test_voice_job_after_withdrawal_is_refused(desk):
    desk.brief()
    row = desk.valid_consent()
    desk.approved_cut(voice="copy", consent_id=str(row.id))
    voice_consents.withdraw(desk.studio.company_id, row.id, "no more", actor=USER)
    with pytest.raises(Exception, match="took back"):
        desk.run(narrated.voice_job)
    assert _refusals(desk.studio.company_id) == ["withdrawn"]


@needs_ffmpeg
def test_withdrawn_while_speaking_keeps_nothing(desk, monkeypatch):
    desk.brief()
    row = desk.valid_consent()
    desk.approved_cut(voice="copy", consent_id=str(row.id))

    class Withdrawing(FakeVoice):
        def speak(self, lines, language, sample, folder):
            made = super().speak(lines, language, sample, folder)
            voice_consents.withdraw(desk.studio.company_id, row.id, "now", actor=USER)
            return made

    monkeypatch.setattr(voice, "choose", lambda company_id, wanted_copy=True: Withdrawing())
    with pytest.raises(Exception, match="took back"):
        desk.run(narrated.voice_job)
    kept = [
        each
        for each in store.files_of(desk.studio.company_id, "order", desk.enquiry.id)
        if each.name == "narration.flac"
    ]
    assert kept == []


@needs_ffmpeg
def test_the_narration_has_each_line_at_its_time_and_the_pauses(desk):
    desk.brief(narrator="standard_ai_voice")
    desk.approved_cut(voice="standard")
    answer = desk.run(narrated.voice_job)
    assert len(answer["lines"]) == 3
    cut = cutting.latest_cut(desk.studio.company_id, desk.enquiry.id)
    narration, _ = narrated.narration_of(desk.studio.company_id, desk.enquiry.id)
    timing = cut.choice["narration"]["lines"]
    assert [each["id"] for each in timing] == ["L01", "L02", "L03"]
    assert timing[0]["start"] == pytest.approx(narration.lead_in, abs=0.01)
    gap = timing[1]["start"] - timing[0]["end"]
    assert gap == pytest.approx(narration.pause_between, abs=0.01)
    file = next(
        each
        for each in store.files_of(desk.studio.company_id, "order", desk.enquiry.id)
        if each.name == "narration.flac"
    )
    assert file.duration == pytest.approx(timing[-1]["end"] + narration.tail, abs=0.15)
    assert file.attributes["made_by"] == "voice" and file.attributes["speaker"] is None


@needs_ffmpeg
def test_standard_voice_needs_no_consent_and_sends_no_sample(desk, monkeypatch):
    desk.brief(narrator="standard_ai_voice")
    desk.approved_cut(voice="standard")
    seen = []

    class Watching(FakeVoice):
        def speak(self, lines, language, sample, folder):
            seen.append(sample)
            return super().speak(lines, language, sample, folder)

    monkeypatch.setattr(voice, "choose", lambda company_id, wanted_copy=True: Watching())
    desk.run(narrated.voice_job)
    assert seen == [None] and _refusals(desk.studio.company_id) == []


@needs_ffmpeg
def test_a_copy_passes_the_consented_sample(desk, monkeypatch):
    desk.brief()
    row = desk.valid_consent()
    desk.approved_cut(voice="copy", consent_id=str(row.id))
    seen = []

    class Watching(FakeVoice):
        def speak(self, lines, language, sample, folder):
            seen.append(sample)
            return super().speak(lines, language, sample, folder)

    monkeypatch.setattr(voice, "choose", lambda company_id, wanted_copy=True: Watching())
    desk.run(narrated.voice_job)
    assert seen[0] is not None and seen[0].speaker == "Asha"
    audit = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "video.voice_made")
    ).all()
    assert audit and audit[0].details["consent_id"] == str(row.id)


def test_a_script_that_is_not_approved_makes_no_voice(desk):
    desk.brief(narrator="standard_ai_voice")
    cut = desk.approved_cut(voice="standard")
    cut.state = "planned"
    db.session.commit()
    with pytest.raises(JobFailed, match="not approved"):
        desk.run(narrated.voice_job)


def test_the_voice_job_waits_for_a_machine_that_can_make_a_voice():
    job = next(each for each in narrated.JOBS if each.key == "media.voice")
    assert job.queue == "media" and job.needs == ("voice_copy",)


def test_story_with_no_doubts_goes_on(desk):
    desk.brief(narrator="standard_ai_voice")
    answer = desk.run(narrated.story_doubts)
    assert answer == {"doubts": 0}
    from app.models.history import Event

    sent = db.session.scalars(select(Event).where(Event.type == "video.doubts_answered")).all()
    assert len(sent) == 1


def test_each_doubt_of_a_story_is_found_and_only_when_it_applies(desk):
    desk.brief(narrator="copy_of_own_voice", rights_ok=False, story_or_script="")
    found = {
        each.key for each in narrated.find_story_doubts(desk.studio.company_id, desk.enquiry.id)
    }
    assert {"no_voice_consent", "rights_not_sure", "no_story"} <= found
    desk.valid_consent()
    again = {
        each.key for each in narrated.find_story_doubts(desk.studio.company_id, desk.enquiry.id)
    }
    assert "no_voice_consent" not in again


@needs_ffmpeg
def test_story_files_lists_shots_and_photos_with_small_frames(desk):
    desk.brief(narrator="standard_ai_voice")
    company = desk.studio.company_id
    a = clip(desk.tmp / "a.mp4", seconds=3)
    p = picture(desk.tmp / "p.png", size="640x360")
    for path, role in ((a, "extra"), (p, "extra")):
        uploads.add_local(
            company, path, owner_type="order", owner_id=desk.enquiry.id, role=role, actor=USER
        )
    answer = desk.run(narrated.story_files)
    shots = narrated.shots_of(company, desk.enquiry.id)
    assert answer["shots"] == len(shots) >= 2
    assert [each["id"] for each in shots][:2] == ["S01", "S02"]
    assert shots[-1]["kind"] == "photo" and shots[0]["kind"] == "clip"
    folder = narrated.order_folder(company, desk.enquiry.id)
    for each in shots:
        thumb = folder / each["frame"]
        assert thumb.exists() and thumb.stat().st_size < 30_000
