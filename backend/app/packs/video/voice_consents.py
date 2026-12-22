"""A speaker's consent to a copy of their voice (sprint 43, D188, D241 to D243).

A consent is a row with a state, never deleted. It becomes valid only when the owner has listened
to the recording and pressed (D81). ``require_valid`` is the one guard: it makes the only kind of
sample a voice engine accepts, and it audits every refusal."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any

from flask import current_app
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.media import store
from app.engine.tools.media.voice import ConsentedSample
from app.extensions import db
from app.models.contact import Contact
from app.models.history import AuditEntry
from app.models.media import MediaFile
from app.packs.client_work.models import Enquiry
from app.packs.video.models import VoiceConsent
from app.services.company.companies import get_company

OWNER_TYPE = "voice_consent"


@cache
def words() -> dict[str, Any]:
    return json.loads(catalog_file("video", "voice_consent.json").read_text(encoding="utf-8"))


def _now() -> datetime:
    return datetime.now(UTC)


def _contact(company_id: uuid.UUID, contact_id: uuid.UUID) -> Contact:
    found = db.session.scalar(scoped(Contact, company_id).where(Contact.id == contact_id))
    if found is None:
        raise NotFoundError("We could not find this client.", code="contact_not_found")
    return found


def get(company_id: uuid.UUID, consent_id: uuid.UUID) -> VoiceConsent:
    found = db.session.scalar(scoped(VoiceConsent, company_id).where(VoiceConsent.id == consent_id))
    if found is None:
        raise NotFoundError("We could not find this consent.", code="consent_not_found")
    return found


def consents_of(company_id: uuid.UUID, contact_id: uuid.UUID) -> list[VoiceConsent]:
    query = scoped(VoiceConsent, company_id).where(VoiceConsent.contact_id == contact_id)
    return list(db.session.scalars(query.order_by(VoiceConsent.seq)))


def valid_for(company_id: uuid.UUID, contact_id: uuid.UUID) -> list[VoiceConsent]:
    return [each for each in consents_of(company_id, contact_id) if each.state == "valid"]


def sentence(company_id: uuid.UUID, contact_id: uuid.UUID, speaker: str, language: str) -> str:
    """The sentence the speaker reads, with the names filled in."""
    table = words()["text"]
    if language not in table:
        raise AppError("This language is not offered.", code="bad_language", status=422)
    return table[language].format(
        speaker=speaker.strip(),
        studio=get_company(company_id).name,
        client=_contact(company_id, contact_id).name,
    )


def start(
    company_id: uuid.UUID, contact_id: uuid.UUID, speaker_name: str, language: str
) -> dict[str, Any]:
    """What the page shows before the recording: the sentence, and where the file goes."""
    if not speaker_name.strip():
        raise AppError("Please write the speaker's name.", code="no_speaker", status=422)
    return {
        "text": sentence(company_id, contact_id, speaker_name, language),
        "text_version": words()["version"],
        "owner_type": OWNER_TYPE,
        "owner_id": contact_id,
        "least_seconds": words()["recording_least_seconds"],
        "most_seconds": words()["recording_most_seconds"],
    }


def recorded(
    company_id: uuid.UUID,
    contact_id: uuid.UUID,
    file_id: uuid.UUID,
    speaker_name: str,
    language: str,
    *,
    actor: Actor,
) -> VoiceConsent:
    """The recording arrived (an upload of ``owner_type="voice_consent"``). It waits for the
    owner's press; nothing is valid yet."""
    text = sentence(company_id, contact_id, speaker_name, language)
    with transaction():
        media = store.get_media(company_id, file_id)
        if media.owner_type != OWNER_TYPE or media.owner_id != contact_id:
            raise AppError(
                "This file is not a recording for this client.", code="bad_file", status=422
            )
        least = words()["recording_least_seconds"]
        if media.kind not in ("audio", "video") or (media.duration or 0) < least:
            raise AppError(
                words()["short"]["recorded_too_short"].format(seconds=least),
                code="recording_too_short",
                status=422,
            )
        row = VoiceConsent(
            company_id=company_id,
            contact_id=contact_id,
            speaker_name=speaker_name.strip()[:80],
            language=language,
            text_version=words()["version"],
            text=text,
            scope="client_videos",
            state="recorded",
            recording_file_id=media.id,
            data_origin="entered",
        )
        db.session.add(row)
        db.session.flush()
        audit(
            company_id,
            "video.consent_recorded",
            actor=actor,
            target_type="voice_consent",
            target_id=row.id,
            details={"contact_id": str(contact_id), "speaker": row.speaker_name},
        )
        emit_event(company_id, "video.consent_recorded", {"consent_id": str(row.id)})
        return row


def check(company_id: uuid.UUID, consent_id: uuid.UUID, *, actor: Actor) -> VoiceConsent:
    """The owner listened to the recording and pressed "I heard it" (D81, D241). Owner only."""
    with transaction():
        row = get(company_id, consent_id)
        if row.state != "recorded":
            raise AppError("This consent was already checked.", code="already_checked", status=409)
        row.state, row.checked_at = "valid", _now()
        row.attributes = {**row.attributes, "checked_by": actor.id}
        audit(
            company_id,
            "video.consent_valid",
            actor=actor,
            target_type="voice_consent",
            target_id=row.id,
            details={"speaker": row.speaker_name},
        )
        emit_event(company_id, "video.consent_valid", {"consent_id": str(row.id)})
        return row


def withdraw(
    company_id: uuid.UUID, consent_id: uuid.UUID, why: str, *, actor: Actor
) -> VoiceConsent:
    """The speaker takes the consent back. The row stays as the proof; no new voice is made; the
    files wait the usual days and then go (D241). Owner only."""
    with transaction():
        row = get(company_id, consent_id)
        if row.state == "withdrawn":
            return row
        row.state, row.withdrawn_at = "withdrawn", _now()
        row.attributes = {**row.attributes, "withdrawn_by": actor.id}
        row.withdrawn_why = why.strip()[:500] or None
        until = _now() + timedelta(days=int(current_app.config["MEDIA_KEEP_DAYS"]))
        for file_id in (row.recording_file_id, row.sample_file_id):
            if file_id is not None:
                media = db.session.get(MediaFile, file_id)
                if media is not None:
                    media.keep_until = until
        voice_id = row.attributes.get("elevenlabs_voice_id")
        if voice_id:
            # A copy made at a service is removed there. A failure is written down and tried again
            # by the daily tick; it is never hidden.
            row.attributes = {**row.attributes, "copy_to_remove": voice_id}
        audit(
            company_id,
            "video.consent_withdrawn",
            actor=actor,
            target_type="voice_consent",
            target_id=row.id,
            details={"speaker": row.speaker_name, "why": row.withdrawn_why},
        )
        emit_event(company_id, "video.consent_withdrawn", {"consent_id": str(row.id)})
        return row


# --- The guard --------------------------------------------------------------------------------


def _refuse(company_id: uuid.UUID, enquiry_id: uuid.UUID, consent_id: Any, key: str) -> AppError:
    """Write the refusal in the audit apart from the caller's transaction (a job that fails
    rolls its own work back, and the refusal must stay), and give back the error to raise."""
    with Session(db.engine) as apart:
        apart.add(
            AuditEntry(
                company_id=company_id,
                actor_kind="system",
                actor_id=None,
                action="video.voice_refused",
                target_type="enquiry",
                target_id=str(enquiry_id),
                details={"reason": key, "consent_id": str(consent_id) if consent_id else None},
                data_origin="system",
            )
        )
        apart.commit()
    return AppError(words()["refusals"][key], code=f"voice_{key}", status=409)


def require_valid(
    company_id: uuid.UUID,
    consent_id: uuid.UUID | None,
    enquiry_id: uuid.UUID,
    *,
    wants_copy: bool = True,
) -> ConsentedSample:
    """The one guard (D243). Gives the only kind of sample a voice engine accepts, or refuses with
    a sentence and an audit row."""
    if not wants_copy:
        raise _refuse(company_id, enquiry_id, consent_id, "not_a_copy")
    if consent_id is None:
        raise _refuse(company_id, enquiry_id, consent_id, "no_consent")
    row = db.session.scalar(scoped(VoiceConsent, company_id).where(VoiceConsent.id == consent_id))
    if row is None:
        raise _refuse(company_id, enquiry_id, consent_id, "no_consent")
    if row.state == "withdrawn":
        raise _refuse(company_id, enquiry_id, consent_id, "withdrawn")
    if row.state != "valid":
        raise _refuse(company_id, enquiry_id, consent_id, "not_checked")
    order = db.session.scalar(scoped(Enquiry, company_id).where(Enquiry.id == enquiry_id))
    if order is None or order.contact_id != row.contact_id:
        raise _refuse(company_id, enquiry_id, consent_id, "other_client")
    file_id = row.sample_file_id or row.recording_file_id
    media = db.session.get(MediaFile, file_id) if file_id else None
    path = store.path_of(media) if media is not None else None
    if path is None or not path.exists():
        raise _refuse(company_id, enquiry_id, consent_id, "no_recording")
    return ConsentedSample(
        path=path,
        speaker=row.speaker_name,
        consent_id=str(row.id),
        voice_id=row.attributes.get("elevenlabs_voice_id"),
    )


def _still_needed(media: MediaFile) -> bool:
    """A consent's recording is kept while the consent is not withdrawn."""
    row = db.session.scalar(
        select(VoiceConsent).where(
            VoiceConsent.company_id == media.company_id,
            VoiceConsent.state != "withdrawn",
            (VoiceConsent.recording_file_id == media.id)
            | (VoiceConsent.sample_file_id == media.id),
        )
    )
    return row is not None or media.owner_id is not None and _waiting(media)


def _waiting(media: MediaFile) -> bool:
    """A recording that arrived and no consent row has it yet, for a day at most."""
    return media.created_at >= _now() - timedelta(days=1)


store.register_keeper(OWNER_TYPE, _still_needed)


def remove_copies(company_id: uuid.UUID, today: Any = None, *, now: datetime | None = None) -> int:
    """Daily: a copy made at a service for a withdrawn consent is removed there. A failure stays
    written on the consent and is tried again the next day; it is never hidden (D241)."""
    from app.engine.tools.media import voice

    gone = 0
    rows = db.session.scalars(
        scoped(VoiceConsent, company_id).where(VoiceConsent.state == "withdrawn")
    )
    for row in list(rows):
        voice_id = row.attributes.get("copy_to_remove")
        if not voice_id:
            continue
        try:
            done = voice.remove_elevenlabs_copy(voice_id)
        except Exception:  # a network failure is tried again tomorrow
            done = False
        with transaction():
            if done:
                row.attributes = {
                    key: value for key, value in row.attributes.items() if key != "copy_to_remove"
                }
                audit(
                    company_id,
                    "video.consent_copy_removed",
                    actor=Actor.system(),
                    target_type="voice_consent",
                    target_id=row.id,
                )
                gone += 1
            else:
                row.attributes = {**row.attributes, "copy_remove_failed_on": _now().isoformat()}
    return gone


def ensure_sample(company_id: uuid.UUID, consent_id: uuid.UUID) -> VoiceConsent:
    """The sample for the copy: the cleanest 10 to 20 s of the recording, made once, by code. It
    is made when a voice is first needed, on the machine that makes the voice (D250)."""
    from app.engine.tools.media import render, voice

    row = get(company_id, consent_id)
    if row.sample_file_id is not None or row.recording_file_id is None:
        return row
    media = store.get_media(company_id, row.recording_file_id)
    source = store.path_of(media)
    levels, peaks = voice.levels_and_peaks(source)
    pick = voice.pick_sample(levels, peaks)
    target = store.derived_dir(media) / "sample.wav"
    target.parent.mkdir(parents=True, exist_ok=True)
    voice.cut_sample(source, pick, target)
    with transaction():
        made = render.keep_made(
            company_id,
            target,
            owner_type=OWNER_TYPE,
            owner_id=row.contact_id,
            name="sample.wav",
            role="voice",
            actor=Actor.system(),
            kind="audio",
        )
        row.sample_file_id = made.id
        if pick.note:
            row.attributes = {**row.attributes, "sample_note": pick.note}
    return row
