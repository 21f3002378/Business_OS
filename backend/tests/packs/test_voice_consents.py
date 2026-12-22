"""S43-02: a speaker's consent to a copy of their voice. Valid only after the owner's press, for
one client only, never deleted, and one guard in front of every voice (D241 to D243)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from flask import g
from media import needs_ffmpeg, tone
from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.tools.media import store, uploads
from app.engine.tools.media.voice import ConsentedSample
from app.extensions import db
from app.models.company import CompanyPack
from app.models.history import AuditEntry
from app.models.media import MediaFile
from app.packs.video import voice_consents
from app.packs.video.models import VoiceConsent
from conftest import csrf_headers, login, make_staff, make_user

USER = Actor(kind="user", id="1")


@pytest.fixture
def desk(studio, app, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="entered"
        )
    )
    db.session.commit()

    class Desk:
        pass

    found = Desk()
    found.studio, found.tmp = studio, tmp_path
    found.enquiry = studio.enquiry()
    found.contact_id = found.enquiry.contact_id

    def record(speaker="Asha", language="en", seconds=6.0):
        path = tone(tmp_path / f"{speaker}.wav", seconds=seconds)
        made = uploads.add_local(
            studio.company_id,
            path,
            owner_type=voice_consents.OWNER_TYPE,
            owner_id=found.contact_id,
            role="voice",
            actor=USER,
        )
        return voice_consents.recorded(
            studio.company_id, found.contact_id, made.id, speaker, language, actor=USER
        )

    found.record = record
    return found


def _switch(client, email=None):
    """Log out, and in as someone else. The test's own app context would keep the old user."""
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    g.pop("_login_user", None)
    if email:
        login(client, email)
    else:
        login(client)
    g.pop("_login_user", None)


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
def test_a_consent_is_valid_only_after_the_owners_press(desk):
    row = desk.record()
    assert row.state == "recorded"
    assert "Asha" in row.text and "Green Leaf Cafe" in row.text
    with pytest.raises(AppError) as refused:
        voice_consents.require_valid(desk.studio.company_id, row.id, desk.enquiry.id)
    assert refused.value.code == "voice_not_checked"
    voice_consents.check(desk.studio.company_id, row.id, actor=USER)
    sample = voice_consents.require_valid(desk.studio.company_id, row.id, desk.enquiry.id)
    assert isinstance(sample, ConsentedSample) and sample.speaker == "Asha"


@needs_ffmpeg
def test_require_valid_refuses_each_case_with_a_sentence_and_an_audit_row(desk):
    company = desk.studio.company_id
    cases = {}
    with pytest.raises(AppError) as error:
        voice_consents.require_valid(company, None, desk.enquiry.id)
    cases["no_consent"] = error.value
    row = desk.record()
    with pytest.raises(AppError) as error:
        voice_consents.require_valid(company, row.id, desk.enquiry.id)
    cases["not_checked"] = error.value
    with pytest.raises(AppError) as error:
        voice_consents.require_valid(company, row.id, desk.enquiry.id, wants_copy=False)
    cases["not_a_copy"] = error.value
    voice_consents.check(company, row.id, actor=USER)
    other = desk.studio.enquiry(client="Other Client")
    with pytest.raises(AppError) as error:
        voice_consents.require_valid(company, row.id, other.id)
    cases["other_client"] = error.value
    media = db.session.get(MediaFile, row.recording_file_id)
    store.path_of(media).unlink()
    with pytest.raises(AppError) as error:
        voice_consents.require_valid(company, row.id, desk.enquiry.id)
    cases["no_recording"] = error.value
    voice_consents.withdraw(company, row.id, "changed my mind", actor=USER)
    with pytest.raises(AppError) as error:
        voice_consents.require_valid(company, row.id, desk.enquiry.id)
    cases["withdrawn"] = error.value
    assert set(cases) == set(voice_consents.words()["refusals"])
    for key, error in cases.items():
        assert str(error) == voice_consents.words()["refusals"][key]
    assert sorted(_refusals(company)) == sorted(cases)


@needs_ffmpeg
def test_a_consent_of_one_client_is_never_valid_for_another_clients_order(desk):
    row = desk.record()
    voice_consents.check(desk.studio.company_id, row.id, actor=USER)
    other = desk.studio.enquiry(client="Other Client")
    with pytest.raises(AppError) as refused:
        voice_consents.require_valid(desk.studio.company_id, row.id, other.id)
    assert refused.value.code == "voice_other_client"


@needs_ffmpeg
def test_withdraw_keeps_the_row_and_sets_keep_until_on_the_files(desk):
    row = desk.record()
    voice_consents.check(desk.studio.company_id, row.id, actor=USER)
    voice_consents.withdraw(desk.studio.company_id, row.id, "no more", actor=USER)
    again = db.session.get(VoiceConsent, row.id)
    assert again.state == "withdrawn" and again.withdrawn_why == "no more"
    media = db.session.get(MediaFile, row.recording_file_id)
    assert media.keep_until is not None
    assert voice_consents.valid_for(desk.studio.company_id, desk.contact_id) == []


def test_a_recording_that_is_too_short_is_refused(desk):
    with pytest.raises(AppError) as short:
        desk.record(seconds=1.0)
    assert short.value.code == "recording_too_short"


@needs_ffmpeg
def test_clean_up_never_deletes_a_valid_consents_recording(desk):
    row = desk.record()
    voice_consents.check(desk.studio.company_id, row.id, actor=USER)
    media = db.session.get(MediaFile, row.recording_file_id)
    media.created_at = datetime.now(UTC) - timedelta(days=90)
    db.session.commit()
    for _ in range(2):
        store.clean_up(datetime.now(UTC) + timedelta(days=30))
    still = db.session.get(MediaFile, row.recording_file_id)
    assert still is not None and store.path_of(still).exists()
    assert "warned_on" not in still.attributes


def test_consented_sample_is_made_only_by_the_guard():
    """No other code makes a sample of this kind: the voice engine can never be handed a path."""
    root = Path(__file__).resolve().parents[2] / "app"
    makers = [
        str(path.relative_to(root))
        for path in root.rglob("*.py")
        if "ConsentedSample(" in path.read_text(encoding="utf-8") and path.name not in ("voice.py",)
    ]
    assert makers == [str(Path("packs/video/voice_consents.py"))]


@needs_ffmpeg
def test_staff_cannot_check_or_withdraw(desk, app, owner_client):
    row = desk.record()
    company = desk.studio.company_id
    base = f"/api/v1/companies/{company}/video/contacts/{desk.contact_id}/voice-consents"
    client = owner_client
    make_staff(app, company)
    _switch(client, "staff@example.com")
    head = csrf_headers(client)
    assert client.get(base).status_code == 200
    assert client.post(f"{base}/{row.id}/check", headers=head).status_code == 403
    assert (
        client.post(f"{base}/{row.id}/withdraw", json={"why": "x"}, headers=head).status_code == 403
    )
    _switch(client)
    done = client.post(f"{base}/{row.id}/check", headers=csrf_headers(client))
    assert done.status_code == 200 and done.get_json()["consents"][0]["state"] == "valid"


def test_a_consent_of_another_company_is_not_found(desk, app, owner_client):
    client = owner_client
    make_user(app, "stranger@example.com")
    _switch(client, "stranger@example.com")
    base = (
        f"/api/v1/companies/{desk.studio.company_id}/video/contacts/{desk.contact_id}"
        "/voice-consents"
    )
    assert client.get(base).status_code == 404


@needs_ffmpeg
def test_a_copy_at_a_service_is_removed_again_after_a_failure(desk, monkeypatch):
    from app.engine.tools.media import voice

    row = desk.record()
    company = desk.studio.company_id
    row.attributes = {**row.attributes, "elevenlabs_voice_id": "V1"}
    db.session.commit()
    voice_consents.check(company, row.id, actor=USER)
    voice_consents.withdraw(company, row.id, "no more", actor=USER)
    assert db.session.get(VoiceConsent, row.id).attributes["copy_to_remove"] == "V1"
    monkeypatch.setattr(voice, "remove_elevenlabs_copy", lambda voice_id: False)
    assert voice_consents.remove_copies(company) == 0
    assert "copy_remove_failed_on" in db.session.get(VoiceConsent, row.id).attributes
    monkeypatch.setattr(voice, "remove_elevenlabs_copy", lambda voice_id: True)
    assert voice_consents.remove_copies(company) == 1
    assert "copy_to_remove" not in db.session.get(VoiceConsent, row.id).attributes


@needs_ffmpeg
def test_the_sample_is_made_once_from_the_recording_and_kept_with_the_consent(desk):
    import wave

    import numpy as np

    rng = np.random.default_rng(3)
    rate = 16000
    samples = np.zeros(int(16 * rate))
    at = int(0.3 * rate)
    while at < len(samples) - rate:
        burst = int(rng.uniform(0.4, 1.2) * rate)
        samples[at : at + burst] = rng.normal(0, 0.15, burst)
        at += burst + int(rng.uniform(0.15, 0.4) * rate)
    path = desk.tmp / "say.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes((samples * 32767).astype("<i2").tobytes())
    made = uploads.add_local(
        desk.studio.company_id,
        path,
        owner_type=voice_consents.OWNER_TYPE,
        owner_id=desk.contact_id,
        role="voice",
        actor=USER,
    )
    row = voice_consents.recorded(
        desk.studio.company_id, desk.contact_id, made.id, "Asha", "en", actor=USER
    )
    voice_consents.check(desk.studio.company_id, row.id, actor=USER)
    first = voice_consents.ensure_sample(desk.studio.company_id, row.id)
    assert first.sample_file_id is not None
    again = voice_consents.ensure_sample(desk.studio.company_id, row.id)
    assert again.sample_file_id == first.sample_file_id
    sample = voice_consents.require_valid(desk.studio.company_id, row.id, desk.enquiry.id)
    assert sample.path.name.endswith(".wav") and sample.path.exists()
