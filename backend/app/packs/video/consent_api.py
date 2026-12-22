"""API of the voice consents (S43-02). The owner listens and presses; staff may record."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from flask import Blueprint, g, request, send_file
from flask import Response as FlaskResponse
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import pack_required
from app.engine.tools.media import store
from app.packs.video import voice_consents
from app.packs.video.models import VoiceConsent

bp = Blueprint("video_consents", __name__)
BASE = "/companies/<uuid:company_id>/video/contacts/<uuid:contact_id>/voice-consents"
TAGS = ["Video"]
KEY = "video"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StartIn(_In):
    speaker_name: str = Field(min_length=1, max_length=80)
    language: str = Field(max_length=2)


class StartOut(BaseModel):
    text: str
    text_version: int
    owner_type: str
    owner_id: uuid.UUID
    least_seconds: float
    most_seconds: float


class RecordedIn(StartIn):
    file_id: uuid.UUID


class WithdrawIn(_In):
    why: str = Field(default="", max_length=500)


class ConsentOut(BaseModel):
    id: uuid.UUID
    speaker_name: str
    language: str
    text: str
    state: str
    words_heard: float | None
    created_at: datetime
    checked_at: datetime | None
    withdrawn_at: datetime | None
    withdrawn_why: str | None
    has_recording: bool


class ConsentsOut(BaseModel):
    consents: list[ConsentOut]
    page: dict[str, Any]


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _out(row: VoiceConsent) -> ConsentOut:
    return ConsentOut(
        id=row.id,
        speaker_name=row.speaker_name,
        language=row.language,
        text=row.text,
        state=row.state,
        words_heard=row.words_heard,
        created_at=row.created_at,
        checked_at=row.checked_at,
        withdrawn_at=row.withdrawn_at,
        withdrawn_why=row.withdrawn_why,
        has_recording=row.recording_file_id is not None,
    )


def _list(contact_id: uuid.UUID) -> ConsentsOut:
    rows = voice_consents.consents_of(g.company_id, contact_id)
    return ConsentsOut(consents=[_out(each) for each in rows], page=voice_consents.words()["page"])


@bp.get(BASE)
@auth_required()
@company_access(role="staff")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=ConsentsOut, **_ERRORS), tags=TAGS)
def list_consents(company_id, contact_id):
    return _list(contact_id)


@bp.post(f"{BASE}/start")
@auth_required()
@company_access(role="staff")
@pack_required(KEY)
@spec.validate(json=StartIn, resp=Response(HTTP_200=StartOut, **_ERRORS), tags=TAGS)
def start_consent(company_id, contact_id):
    """The sentence to read, and where the recording goes (an upload of this owner type)."""
    body: StartIn = request.context.json
    return StartOut(
        **voice_consents.start(g.company_id, contact_id, body.speaker_name, body.language)
    )


@bp.post(f"{BASE}/recorded")
@auth_required()
@company_access(role="staff")
@pack_required(KEY)
@spec.validate(json=RecordedIn, resp=Response(HTTP_200=ConsentsOut, **_ERRORS), tags=TAGS)
def recorded(company_id, contact_id):
    body: RecordedIn = request.context.json
    voice_consents.recorded(
        g.company_id,
        contact_id,
        body.file_id,
        body.speaker_name,
        body.language,
        actor=_actor(),
    )
    return _list(contact_id)


@bp.post(f"{BASE}/<uuid:consent_id>/check")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=ConsentsOut, **_ERRORS), tags=TAGS)
def check(company_id, contact_id, consent_id):
    """The owner listened and presses "I heard it" (D81)."""
    voice_consents.check(g.company_id, consent_id, actor=_actor())
    return _list(contact_id)


@bp.post(f"{BASE}/<uuid:consent_id>/withdraw")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=WithdrawIn, resp=Response(HTTP_200=ConsentsOut, **_ERRORS), tags=TAGS)
def withdraw(company_id, contact_id, consent_id):
    body: WithdrawIn = request.context.json
    voice_consents.withdraw(g.company_id, consent_id, body.why, actor=_actor())
    return _list(contact_id)


@bp.get(f"{BASE}/<uuid:consent_id>/recording")
@auth_required()
@company_access(role="staff")
@pack_required(KEY)
def recording(company_id, contact_id, consent_id) -> FlaskResponse:
    """The recording, to play (owner and staff)."""
    row = voice_consents.get(g.company_id, consent_id)
    media = store.get_media(g.company_id, row.recording_file_id)
    return send_file(store.path_of(media), conditional=True)
